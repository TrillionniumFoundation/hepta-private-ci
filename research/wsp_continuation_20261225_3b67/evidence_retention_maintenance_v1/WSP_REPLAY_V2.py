"""Versioned WSP4VLA replay with retained timeout bytes; no original run repeated."""
from collections import defaultdict
import csv
from hashlib import sha256, sha1
from importlib.metadata import version
import json
import importlib.util
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parent.parent / "literature_source/wsp4vla_d3696207/upstream"


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def limit_child():
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))


def main():
    wall, cpu = time.monotonic(), time.process_time()
    sys.dont_write_bytecode = True
    protocol_raw = (HERE / "WSP_REPLAY_PROFILE.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == protocol["source"]
    assert protocol["retention_profile"] == "hepta.wsp-record-replay-child-retention.v1"
    for name in ("wsp_retention_io.py", "retained_process.py"):
        assert pin((HERE / name).read_bytes()) == protocol["retention_sources"][name]
    for name in ("wsp_retention_io", "retained_process"):
        spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    retained_process = sys.modules["retained_process"]
    assert sys.version == protocol["python"]
    assert version("numpy") == protocol["numpy"]
    inputs = {}
    for entry in protocol["inputs"]:
        p = UPSTREAM / entry["path"]
        assert p.is_file() and not p.is_symlink()
        data = p.read_bytes()
        assert pin(data) == {k: entry[k] for k in ("bytes", "sha256")}
        assert sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == entry["git_blob"]
        inputs[entry["path"]] = data
    env = dict(os.environ)
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    child_start = time.monotonic()
    process = retained_process.run_retained(
        [sys.executable, "-I", "results/reproduce.py", "--check"],
        cwd=UPSTREAM, env=env, timeout=70, output=HERE, preexec_fn=limit_child)
    child_wall = time.monotonic() - child_start
    assert process.returncode == 0, "Original --check failed; retain logs and stop"

    rows = list(csv.DictReader(inputs["results/transfer.csv"].decode().splitlines()))
    assert len(rows) == 592
    grouped = defaultdict(lambda: defaultdict(dict))
    methods = ("original", "protected", "unprotected", "pixel")
    full_keys = set()
    for row in rows:
        identity = (row["model"], row["condition"], row["task"], row["start"], row["seed"], row["input"])
        assert identity not in full_keys
        full_keys.add(identity)
        outcomes = {m: int(row[m]) for m in methods}
        assert all(v in (0, 1) for v in outcomes.values())
        grouped[row["model"], row["condition"]][row["input"]][(row["task"], row["start"], row["seed"])] = outcomes
    assert len(grouped) == 8
    settings = []
    for (model, condition), groups in sorted(grouped.items()):
        assert set(groups) == {"clean", condition}
        clean, perturbed = groups["clean"], groups[condition]
        assert clean.keys() == perturbed.keys()
        keys = sorted(clean)
        n = len(keys)
        assert n == (52 if model == "smol-metaworld" else 32)
        panel = {"model": model, "condition": condition, "paired_starts": n, "methods": {}}
        for m in methods:
            clean_success = sum(clean[k][m] for k in keys)
            perturbed_success = sum(perturbed[k][m] for k in keys)
            clean_lost = sum(clean[k]["original"] * (1 - clean[k][m]) for k in keys)
            clean_gained = sum((1 - clean[k]["original"]) * clean[k][m] for k in keys)
            clean_kept = sum(clean[k]["original"] * clean[k][m] for k in keys)
            perturbed_lost = sum(perturbed[k]["original"] * (1 - perturbed[k][m]) for k in keys)
            perturbed_gained = sum((1 - perturbed[k]["original"]) * perturbed[k][m] for k in keys)
            recovered = sum(clean[k]["original"] * (1 - perturbed[k]["original"]) * perturbed[k][m] for k in keys)
            both = sum(clean[k][m] * perturbed[k][m] for k in keys)
            original_clean = sum(clean[k]["original"] for k in keys)
            original_perturbed = sum(perturbed[k]["original"] for k in keys)
            assert clean_success - original_clean == clean_gained - clean_lost
            assert perturbed_success - original_perturbed == perturbed_gained - perturbed_lost
            assert clean_kept + clean_lost == original_clean
            assert both <= min(clean_success, perturbed_success)
            panel["methods"][m] = {"clean_success": clean_success, "perturbed_success": perturbed_success,
                                  "clean_kept": clean_kept, "clean_lost": clean_lost, "clean_gained": clean_gained,
                                  "perturbed_lost": perturbed_lost, "perturbed_gained": perturbed_gained,
                                  "recovered": recovered, "success_on_both": both}
        settings.append(panel)
    improved = [x for x in settings if x["methods"]["protected"]["perturbed_success"] > x["methods"]["original"]["perturbed_success"]]
    net_clean_regressions = [x for x in improved if x["methods"]["protected"]["clean_success"] < x["methods"]["original"]["clean_success"]]
    any_lost = [x for x in improved if x["methods"]["protected"]["clean_lost"] > 0]
    # Freeze all observed results, including failures and offsetting gains/losses.
    assert len(improved) == 7 and len(net_clean_regressions) == 3
    for entry in protocol["inputs"]:
        assert pin((UPSTREAM / entry["path"]).read_bytes()) == {k: entry[k] for k in ("bytes", "sha256")}
    output = {"schema": "hepta.wsp4vla-published-record-replay.retention-v2", "status": "passed",
              "retention_profile": protocol["retention_profile"],
              "protocol": pin(protocol_raw), "source": protocol["source"],
              "upstream_commit": protocol["upstream_commit"], "upstream_inputs": protocol["inputs"],
              "original_reproduce_check": {"exit_code": process.returncode, "wall_seconds": child_wall,
                                           "stdout": pin(process.stdout), "stderr": pin(process.stderr)},
              "paired_audit": {"records": 592, "paired_starts": sum(x["paired_starts"] for x in settings),
                               "settings": settings, "protected_improved_settings": len(improved),
                               "net_clean_regressions_among_improved": len(net_clean_regressions),
                               "any_individual_clean_loss_among_improved": len(any_lost)},
              "counts": {"new_model_forward": 0, "backward": 0, "new_robot_trials": 0,
                         "new_agent_session": 0, "new_weight_edit": 0, "original_script_runs": 1},
              "scope": protocol["scope"], "upstream_files_unchanged": True,
              "wall_seconds": time.monotonic() - wall, "coordinator_CPU_seconds": time.process_time() - cpu,
              "child_CPU_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime}
    with (HERE / "RESULT.json").open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": "passed", "result": pin((HERE / "RESULT.json").read_bytes()),
                      "wall_seconds": output["wall_seconds"], "child_CPU_seconds": output["child_CPU_seconds"],
                      "improved_settings": len(improved), "net_clean_regressions": len(net_clean_regressions),
                      "individual_clean_losses_among_improved": len(any_lost)}))


if __name__ == "__main__":
    main()
