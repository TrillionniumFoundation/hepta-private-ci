"""Retained comparisons against leak, pressure, static and partial linearization."""
import os
from pathlib import Path
import sys
import numpy as np
from av_data import dump
from conditional_roll import Conditional, MODES
from resource_opt import require
from temporal_eval import controls, deliver

PAIRS = [(m, b) for m in MODES for b in ("leak", "roll")]+[
    ("local", "difference"), ("local", "static"), ("local", "tangent")]


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(os.environ["AV_CACHE"])
    require(len(sys.argv) in (1, 2), "optional debit ELF")
    if len(sys.argv) == 1:
        result = controls(root, "conditional", Conditional, PAIRS, ["conditional_eval.py"])
        dump(Path("conditional-results.json"), result)
        for stage, panel in result["panels"].items():
            for a, b in PAIRS:
                print(stage, a, b, *[round(float(np.mean([r["delta"] for k, r in panel["pairs"].items()
                      if k.startswith(f"{a}_{b}_{risk}_")])), 7) for risk in ("fixed", "forward")])
    else:
        result = deliver(root, "conditional", Conditional, Path(sys.argv[1]))
        dump(Path("conditional-live.json"), result)
        print(result["calls"], max(abs(r["delta"]) for s in result["panels"].values()
                                   for r in s.values()))
