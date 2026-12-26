"""Run the same packed experiment locally. Pair it with the previous evaluator on this device."""
from pathlib import Path
import json
import os
from importlib.util import module_from_spec, spec_from_file_location
from verify_pooled import read, sha, require


def run():
    source = Path(os.environ["GRID_ROOT"])/"timing_public.py"
    require(sha(source) == read("timing-source.json")["program"])
    spec = spec_from_file_location("study", source)
    model = module_from_spec(spec)
    spec.loader.exec_module(model)
    baseline = {}
    compare = model.compare

    def instrument(net, data):
        before = model.fingerprint(net)
        net.disable = False
        enabled = model.evaluate(net, data, False)
        net.disable = True
        off = model.evaluate(net, data, False)
        net.disable = False
        baseline[net.family] = {"dynamic": enabled, "off": off}
        rows, discrepancy = compare(net, data)
        require(model.fingerprint(net) == before)
        return rows, discrepancy

    model.compare = instrument
    task = model.study_timing("cpu")
    task["prior_evaluator"] = baseline
    task["program"], task["runner"] = sha(source), sha("timing_cpu.py")
    with open("timing-cpu.json", "x") as f:
        print(json.dumps(task, allow_nan=False, sort_keys=True, separators=(",", ":")), file=f)
    print(task["seconds"], task["gap"])


if __name__ == "__main__":
    run()
