"""Fixed protocol for conditional increments with the same paired gradient and data."""
import argparse
import json
import os
from pathlib import Path
from av_data import digest
from conditional_roll import tasks, Conditional
from resource_opt import require
from roll_bank import pinned
from roll_fit import sources
from temporal_fit import run


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, nargs=2)
    args = parser.parse_args()
    lock = json.loads(Path("roll-freeze.json").read_bytes())
    ready = json.loads(Path("conditional-derivative.json").read_bytes())
    require(pinned() == ready["pinned"] == lock["pinned"] and lock["sources"] == sources()
            and all(digest(k) == v for k, v in ready["sources"].items()), "readout")
    bindings = dict(pinned=pinned(), sources={**sources(), **{k: digest(k) for k in (
        "conditional-derivative.json", "conditional_roll.py", "conditional_fit.py", "temporal_fit.py",
        "roll-freeze.json", "INNOVATION.md")}})
    run(Path(os.environ["AV_CACHE"]), "conditional", args.worker, dict(tasks()),
        Conditional, bindings, lambda spec: 4931)
