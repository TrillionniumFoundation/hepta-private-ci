from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.simulator import encode, digest
from .game import study
from .solve import FEES, RULES
from .verify import require, ORDERS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "verify.py", "solve.py", "game.py", "run.py", "test_core.py",
         "../direct_flight_offer/results.json", "../direct_flight_short/results.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def inputs():
    offer = json.loads((HERE/"../direct_flight_offer/results.json").read_bytes())
    short = json.loads((HERE/"../direct_flight_short/results.json").read_bytes())
    require(digest(offer) == short["baseline"], "identical business realization")
    return offer, short


def run(order):
    import scipy
    source = lock()
    require(order in ("0","1") and source == json.loads((HERE/"source.json").read_bytes()), "source")
    offer, short = inputs()
    output = dict(source=source, scipy=scipy.__version__, basis=ORDERS, fees=FEES, rules=RULES)
    names = ("original","exchanged")
    for name in reversed(names) if order == "1" else names:
        output[name] = study(offer[name]["observed"]["panels"], short[name]["observed"]["panels"])
    return output


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(sys.argv[1])).decode())
