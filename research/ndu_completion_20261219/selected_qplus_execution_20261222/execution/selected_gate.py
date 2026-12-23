"""Frozen source, retained upstream results and selected runtime identities; no numerical imports."""
import ast
import json
from pathlib import Path
import sys

from bootstrap import frozen, inventory, load, need
from legacy_gate import identity, runtime_check
from eval_evidence import actual_job, read_pinned
import runtime_extra

SEEDS = (7103, 8207, 9301)
SCIENCE = ("cost_trace", "q_sampler", "selected_path", "model_inputs", "path_attempt", "saved_compare", "selected_io", "run_selected")
REFERENCES = ("model", "positive_midpoint")


def literal_plan(root):
    values = [node.value for node in ast.parse((root / "source/run_selected.py").read_text()).body
              if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in node.targets)]
    need(len(values) == 1, "one_plan_literal")
    return ast.literal_eval(values[0])


def upstream(root, bindings):
    rows, actual, provenance = {}, {}, bindings["provenance"]
    old = read_pinned(provenance["legacy_freeze"])
    for seed in SEEDS:
        need(set(bindings["models"][str(seed)]) == {"actor", "generator", "checkpoint"}, "three_model_inputs")
        for role, pin in bindings["models"][str(seed)].items():
            path = Path(pin["path"])
            name = "STEP600.npz" if role == "checkpoint" else role + ".npz"
            need(path == Path(provenance["legacy_freeze"]["path"]).parent / "inputs" / str(seed) / name,
                 "original_model_location")
            got = identity(path)
            need(got == {k: pin[k] for k in ("bytes", "sha256")} == old["files"][f"inputs/{seed}/{name}"], "original_model_bytes")
            rows[str(path)] = got
    manifests = {key: read_pinned(provenance[key + "_manifest"]) for key in ("data", "export")}
    need(all(m["complete"] is True for m in manifests.values()), "original_complete_manifests")
    for role, name in (("public_inputs", "inputs.npz"), ("targets", "targets.npz")):
        pin = bindings[role]
        path = Path(provenance["data_manifest"]["path"]).parent / name
        got = identity(path)
        need(pin["path"] == str(path) and got == {k: pin[k] for k in ("bytes", "sha256")}
             == manifests["data"]["members"][name], "prepared_data_member")
        rows[str(path)] = got
    for seed in SEEDS:
        name, pin = f"{seed}/BATCH_00000.npz", bindings["saved_batches"][str(seed)]
        path = Path(provenance["export_manifest"]["path"]).parent / name
        got = identity(path)
        need(pin["path"] == str(path) and got == {k: pin[k] for k in ("bytes", "sha256")}
             == manifests["export"]["members"][name], "original_saved_batch")
        rows[str(path)] = got
    original_request = read_pinned(provenance["original_score_request"])
    for key in ("data", "export"):
        need(original_request[key]["actual"] == bindings["actual_jobs"][key], "retained_upstream_job_contract")
        actual[key] = actual_job(bindings["actual_jobs"][key])
    q = {key: read_pinned(pin) for key, pin in provenance["qualification"].items()}
    component = identity(root / "source/references/positive_midpoint.py")
    need(component == q["freeze"]["files"]["references/positive_midpoint.py"]
         and q["result"]["passed"] is True and q["result"]["failures"] == []
         and (q["result"]["cases"], q["result"]["checks"], q["result"]["records"]) == (315, 4548, 4863)
         and q["result"]["actual_work"] == q["result"]["plan"]["work"]
         and q["result"]["plan"] == q["freeze"]["plan"]
         and q["result"]["identity_before"] == q["result"]["identity_after"]
         and q["result"]["identity_before"]["files"]["references/positive_midpoint.py"] == component,
         "qualified_qplus_component")
    qr = q["actual"]
    need(qr["schema"] == "hepta.positive-support-midpoint.actual-exit.v1"
         and qr["source_publication"] == "bbdfc9f7ef086c02c5c8c3ac2a090397e0539082"
         and qr["job_id"] == "1a2a2b3d9ae-d253-12aca" and qr["state"] == "succeeded"
         and qr["exit_code"] == 0 and qr["timed_out"] is False
         and all(qr[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and qr["stdout"]["eof"] is True and qr["stdout"]["bytes"] == 64
         and len(qr["stdout"]["text"].encode()) == 64 and qr["stderr"] == {"bytes": 0, "eof": True}
         and json.loads(qr["stdout"]["text"]) == dict(passed=True, cases=315, checks=4548, records=4863), "qplus_saved_actual_exit")
    pids = {key: {k: value[k] for k in ("bytes", "sha256")} for key, value in provenance.items() if key != "qualification"}
    pids["qualification"] = {key: {k: pin[k] for k in ("bytes", "sha256")} for key, pin in provenance["qualification"].items()}
    return dict(input_files=rows, actual_jobs=actual, provenance=pids, qplus_actual_projection=qr)


def check_modules(root, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if not complete and name not in sys.modules:
                continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve(strict=True) == directory / (name + ".py"),
                 "scientific_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == literal_plan(root), "frozen_plan")
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "source/INPUT_BINDINGS.json").read_bytes())
    need(bindings["schema"] == "hepta.selected-qplus-path.inputs.v1" and set(bindings["models"]) == set(map(str, SEEDS))
         and set(bindings["saved_batches"]) == set(map(str, SEEDS)), "fixed_input_contract")
    previous = upstream(root, bindings)
    return dict(source=source, runtime=runtime, extra=extra, previous=previous), bindings, f
