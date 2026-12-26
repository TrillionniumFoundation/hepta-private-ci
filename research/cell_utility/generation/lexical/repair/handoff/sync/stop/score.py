"""Rebuild both processes before unchanged, no-update evaluation."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from ......data import require
from .... import fit
from ....context import adapt
from ...score import extra_panel, evaluate
from .train import HERE, prepare


def study(repo):
    report, times, models = prepare(repo)
    require(report == json.loads((HERE/"lock.json").read_text()), "training and communication lock")
    start = wall()
    old, _ = fit.sources(repo)
    panels, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    times["target_input_ns"] = wall()-start
    previous = json.loads((HERE.parent/"results.json").read_text())
    require(overlap == previous["overlap"], "same panel exposure")
    output = {}
    for name, group in panels.items():
        start = wall()
        panel = evaluate([adapt.Scenario(lib, recipe) for recipe in group], models)
        times[name+"_ns"] = wall()-start
        reference = previous["panels"][name]
        require(panel["controls"] == reference["controls"], "unchanged reference")
        for key, row in panel["models"].items():
            if key.startswith("old"):
                require(reference["models"][key[3:]+"D"] == row == panel["models"][key[3:]],
                        "same score before and after certificate")
        output[name] = panel
    qualified = [k for k, row in report["runs"].items()
                 if row["passed"]["low"] == 82 and row["drift"]["high"] == 0
                 and row["requests"]["high"] == row["requests"]["low"] == 733
                 and all(p["models"][k]["passed"]["low"] == p["n"]
                         and p["audit"]["changed_states"] == 0 for p in output.values())]
    return dict(panels=output, overlap=overlap, qualified=qualified), times


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
