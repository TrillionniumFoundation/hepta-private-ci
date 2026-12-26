"""One authorized local read per child process. A private pipe carries synthetic grants."""
from contextlib import closing
import json
import sys

from host import Controller
from host.adapter.receiver import Endpoint
from .owner import Native


def barrier():
    print("ready", flush=True)
    if sys.stdin.buffer.readline(8) != b"go\n":
        raise PermissionError("delivery cancelled")


def main():
    try:
        req = json.loads(sys.stdin.buffer.readline(8192))
        with closing(Controller(req["path"], "airline")) as host:
            owner = Native(Endpoint(host, req["catalog"]), req["worker"])
            scores = owner.consume(*req["grant"], barrier=barrier if req["pause"] else None)
        return {"q24": scores}
    except (ValueError, PermissionError):
        return {"denied": True}


if __name__ == "__main__":
    print(json.dumps(main(), separators=(",", ":")))
