"""Run from research/cell_utility with python3 -B -m host.example."""
from contextlib import closing
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import time

from host import Controller, LEARN, SHADOW


def example():
    with TemporaryDirectory() as tmp, closing(
            Controller(Path(tmp) / "demo.db", "airline", create=True)) as local:
        source = token_hex(32)
        until = int(time.time()) + 60
        # Synthetic fixture only. A real controller must first obtain separate permissions.
        learn = local.grant(source, LEARN, until=until, approved=True)
        shadow = local.grant(source, SHADOW, until=until, approved=True)
        first = local.start(source, token_hex(32), 0, learn=learn)
        first.push(dict(kind="user", seq=0, cues=["flight", "status"]))
        first.push(dict(kind="assistant", seq=1, action="get_flight_status", parallel=False))
        outcome = first.finish(success=True)
        version = local.version(source, shadow)
        second = local.start(source, token_hex(32), 0, shadow=shadow, expected=version)
        suggestion = second.push(dict(kind="user", seq=0, cues=["flight", "status"]))
        second.cancel()
        return outcome, suggestion.label, local.withdraw(source)


if __name__ == "__main__":
    print(example())
