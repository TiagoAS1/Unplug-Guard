"""Cross-platform single-instance lock using a loopback TCP socket."""

from __future__ import annotations

import os
import socket

DEFAULT_LOCK_PORT = 47651


def resolve_lock_port() -> int:
    """Resolve the lock port from UNPLUG_GUARD_LOCK_PORT or fall back to DEFAULT_LOCK_PORT."""
    raw_port = os.environ.get("UNPLUG_GUARD_LOCK_PORT", "")
    try:
        parsed_port = int(raw_port.strip()) if raw_port.strip() else DEFAULT_LOCK_PORT
        return parsed_port if 1 <= parsed_port <= 65535 else DEFAULT_LOCK_PORT
    except (TypeError, ValueError):
        return DEFAULT_LOCK_PORT


class SingleInstanceLock:
    """Cross-platform single-instance guard using a loopback TCP socket."""

    def __init__(self, port: int = DEFAULT_LOCK_PORT) -> None:
        self._port = port
        self._socket: socket.socket | None = None

    @property
    def port(self) -> int:
        return self._port

    def acquire(self) -> bool:
        """Bind a loopback socket to enforce single-instance execution."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        try:
            sock.bind(("127.0.0.1", self._port))
            sock.listen(1)
        except OSError:
            sock.close()
            return False

        self._socket = sock
        return True

    def release(self) -> None:
        """Release the loopback socket lock cleanly."""
        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None
