"""
Sets screen color temperature via zwlr_gamma_control_v1.

The Wayland socket MUST stay open — sway resets gamma when the client
disconnects.  This module keeps a single persistent connection alive.
"""
from __future__ import annotations

import array
import atexit
import math
import os
import select
import socket
import struct


# ── Public API ────────────────────────────────────────────────────────────── #

def set_temperature(temp_k: int) -> bool:
    """Apply color temperature. True = success, False = not supported."""
    global _client
    if _client is None:
        _client = _GammaClient()
        if not _client.connect():
            _client = None
            return False
        atexit.register(_client.close)
    try:
        return _client.apply(temp_k)
    except Exception:
        _client = None
        return False


# ── Colour math ───────────────────────────────────────────────────────────── #

def _kelvin_to_rgb(temp_k: int) -> tuple[float, float, float]:
    t = max(1000, min(40000, temp_k)) / 100.0
    if t <= 66:
        r = 1.0
        g = (99.4708025861  * math.log(t)      - 161.1195681661) / 255.0
        b = (138.5177312231 * math.log(t - 10) - 305.0447927307) / 255.0 if t > 19 else 0.0
    else:
        r = (329.698727446  * (t - 60) ** -0.1332047592) / 255.0
        g = (288.1221695283 * (t - 60) ** -0.0755148492) / 255.0
        b = 1.0
    return (max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))


# ── Wire helpers ──────────────────────────────────────────────────────────── #

def _uint(v: int) -> bytes:
    return struct.pack("<I", v)

def _str(s: str) -> bytes:
    enc = s.encode() + b"\x00"
    pad = (-len(enc)) % 4
    return _uint(len(enc)) + enc + b"\x00" * pad

def _send(sock: socket.socket, obj: int, op: int,
          payload: bytes = b"", fds: list[int] | None = None) -> None:
    size = 8 + len(payload)
    msg  = struct.pack("<II", obj, (size << 16) | op) + payload
    if fds:
        sock.sendmsg([msg], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                              array.array("i", fds))])
    else:
        sock.sendall(msg)

def _recv_one(sock: socket.socket) -> tuple[int, int, bytes]:
    def exact(n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Wayland socket closed")
            buf += chunk
        return buf
    hdr         = exact(8)
    obj, sz_op  = struct.unpack("<II", hdr)
    size        = (sz_op >> 16) - 8
    return obj, sz_op & 0xFFFF, exact(size) if size else b""


# ── Persistent client ─────────────────────────────────────────────────────── #

class _GammaClient:
    def __init__(self) -> None:
        self._sock:    socket.socket | None = None
        self._manager: int = 0
        self._ctrls:   dict[int, int] = {}   # ctrl_id → gamma_size
        self._nid = 2

    def _alloc(self) -> int:
        i = self._nid; self._nid += 1; return i

    # ── Setup ── #

    def connect(self) -> bool:
        runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        display = os.environ.get("WAYLAND_DISPLAY", "wayland-1")
        path    = os.path.join(runtime, display)
        try:
            self._nid  = 2
            self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._sock.settimeout(5.0)
            self._sock.connect(path)
            return self._setup()
        except Exception:
            self._close_sock()
            return False

    def _setup(self) -> bool:
        assert self._sock is not None

        # --- discover registry globals ---
        registry = self._alloc(); cb1 = self._alloc()
        _send(self._sock, 1, 1, _uint(registry))   # wl_display::get_registry
        _send(self._sock, 1, 0, _uint(cb1))         # wl_display::sync

        output_names: list[int] = []
        manager_name: int | None = None

        while True:
            obj, op, data = _recv_one(self._sock)
            if obj == registry and op == 0:
                off  = 0
                name = struct.unpack_from("<I", data, off)[0]; off += 4
                slen = struct.unpack_from("<I", data, off)[0]; off += 4
                iface = data[off:off + slen - 1].decode("ascii", "replace")
                if iface == "wl_output":
                    output_names.append(name)
                elif iface == "zwlr_gamma_control_manager_v1":
                    manager_name = name
            elif obj == cb1 and op == 0:
                break

        if not output_names or manager_name is None:
            return False

        # --- bind globals ---
        self._manager = self._alloc()
        _send(self._sock, registry, 0,
              _uint(manager_name)
              + _str("zwlr_gamma_control_manager_v1")
              + _uint(1) + _uint(self._manager))

        output_ids: list[int] = []
        for gname in output_names:
            oid = self._alloc()
            _send(self._sock, registry, 0,
                  _uint(gname) + _str("wl_output") + _uint(4) + _uint(oid))
            output_ids.append(oid)

        # --- create gamma controls ---
        ctrl_ids: list[int] = []
        for oid in output_ids:
            ctrl = self._alloc()
            # zwlr_gamma_control_manager_v1::get_gamma_control(new_id, object)
            _send(self._sock, self._manager, 0, _uint(ctrl) + _uint(oid))
            ctrl_ids.append(ctrl)

        # --- collect gamma_size events ---
        cb2 = self._alloc()
        _send(self._sock, 1, 0, _uint(cb2))
        ctrl_set = set(ctrl_ids)
        while True:
            obj, op, data = _recv_one(self._sock)
            if obj in ctrl_set:
                if op == 0:                          # gamma_size(uint)
                    self._ctrls[obj] = struct.unpack_from("<I", data)[0]
                elif op == 1:                        # failed()
                    ctrl_set.discard(obj)
            elif obj == cb2 and op == 0:
                break

        return bool(self._ctrls)

    # ── Apply ── #

    def apply(self, temp_k: int) -> bool:
        assert self._sock is not None
        self._drain()
        r, g, b = _kelvin_to_rgb(temp_k)

        for ctrl, size in self._ctrls.items():
            ramp = array.array("H", [0] * (size * 3))
            for i in range(size):
                v = i / (size - 1) if size > 1 else 1.0
                ramp[i]          = int(v * r * 65535)
                ramp[size + i]   = int(v * g * 65535)
                ramp[2*size + i] = int(v * b * 65535)
            fd = os.memfd_create("gamma_ramp", 0)
            os.write(fd, ramp.tobytes())
            _send(self._sock, ctrl, 0, fds=[fd])
            os.close(fd)

        # Flush with sync so the compositor processes the set_gamma before we return
        cb = self._alloc()
        _send(self._sock, 1, 0, _uint(cb))
        while True:
            obj, op, _ = _recv_one(self._sock)
            if obj == cb and op == 0:
                break

        return True

    # ── Cleanup ── #

    def _drain(self) -> None:
        """Discard pending compositor events without blocking."""
        while select.select([self._sock], [], [], 0)[0]:
            try:
                data = self._sock.recv(65536)   # type: ignore[arg-type]
                if not data:
                    raise ConnectionError
            except OSError:
                break

    def _close_sock(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def close(self) -> None:
        self._close_sock()


_client: _GammaClient | None = None
