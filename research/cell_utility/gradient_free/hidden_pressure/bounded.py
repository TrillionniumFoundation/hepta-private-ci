"""Read-only endpoint with an admission fence, one bounded send and no frame reuse on error."""
import fcntl
from pathlib import Path
import socket
import sqlite3
import sys
from time import perf_counter_ns

from ..hidden_hot import wire
from ..hidden_snapshot import reader
from . import guard

TIMEOUT = .150


def answer(channel, gate, folder, event, body, barrier=None):
    start = perf_counter_ns()
    sending = False
    try:
        reader.check(not body and guard.idle(gate))
        with (gate/"writer.lock").open("rb") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
            reader.check(guard.idle(gate))
            result, raw = reader.inspect(folder, reader.witness(gate), event)
            if barrier is not None:
                # Test-only scheduling barrier. Never exposed to a reader client.
                barrier.sendall(b"H")
                reader.check(wire.read(barrier, 1) == b"R")
            result["ms"] = (perf_counter_ns()-start)/1e6
            # A partial send is terminal. A second frame could be mistaken for payload.
            sending = True
            wire.send(channel, result, raw)
            return True
    except (OSError, ValueError, sqlite3.DatabaseError, KeyError, TypeError):
        if sending:
            return False
        try:
            wire.send(channel, dict(status="blocked"))
        except OSError:
            return False
        return True


def run(fd, gate, folder, *barriers):
    if any(name in sys.modules for name in ("numpy", "scipy", "sklearn")):
        raise RuntimeError("unexpected dependency")
    signal = socket.socket(fileno=int(barriers[0])) if barriers else None
    if signal is not None:
        signal.settimeout(90.)
    try:
        with socket.socket(fileno=fd) as channel:
            while True:
                channel.settimeout(None)
                try:
                    event, body, _ = wire.receive(channel)
                except (EOFError, OSError, ValueError):
                    return
                channel.settimeout(TIMEOUT)
                if not answer(channel, gate, folder, event, body, signal):
                    return
                if signal is not None:
                    signal.close()
                    signal = None
    finally:
        if signal is not None:
            signal.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
