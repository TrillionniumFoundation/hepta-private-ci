"""Rebuild the locked runs first, then replay two previously disclosed panels unchanged."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .....data import require
from ... import fit
from ...context import adapt
from ..score import extra_panel, evaluate
from .train import HERE, prepare


def study(repo):
    report, times, models = prepare(repo)
    require(report == json.loads((HERE/"lock.json").read_text()), "normal service and traffic lock")
    start = wall()
    old, _ = fit.sources(repo)
    panels, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    times["target_input_ns"] = wall()-start
    result = {}
    previous = json.loads((HERE.parent/"results.json").read_text())
    require(previous["overlap"] == overlap, "matching panel history")
    for name, group in panels.items():
        start = wall()
        panel = evaluate([adapt.Scenario(lib, r) for r in group], models)
        times[name+"_ns"] = wall()-start
        require(panel["controls"] == previous["panels"][name]["controls"], "same controls")
        for key, row in panel["models"].items():
            require(row == panel["models"][key[:-1]+"F"], "same scoring for both encodings")
            if key.startswith("P"):
                require(previous["panels"][name]["models"][key[1:-1]] == row, "fixed replay")
        result[name] = panel
    qualified = [k for k, run in report["runs"].items()
                 if run["passed"]["low"] == 82 and run["drift"]["high"] == 0
                 and run["requests"]["high"] == run["requests"]["low"] == 733
                 and all(item["models"][k]["passed"]["low"] == item["n"]
                         and item["audit"]["changed_states"] == 0 for item in result.values())]
    return dict(panels=result, overlap=overlap, qualified=qualified), times


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(report)
