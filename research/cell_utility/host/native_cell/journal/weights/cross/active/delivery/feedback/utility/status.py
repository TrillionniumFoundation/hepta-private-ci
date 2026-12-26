"""Host-only private subprocess. Open a new transaction per receipt check."""
from pathlib import Path
import sys

from ..reconcile.station import handle


def serve(folder):
    print("ready", flush=True)
    for line in sys.stdin.buffer:
        if line != b"V\n":
            raise ValueError("one fixed query")
        print(handle(folder, "V"), flush=True)


if __name__ == "__main__":
    serve(Path(sys.argv[1]))
