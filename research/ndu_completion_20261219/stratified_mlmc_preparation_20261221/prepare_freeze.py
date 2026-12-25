"""Identity preparation only. Do not import the saved-law or allocation code."""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
PREPARATION = ("prepare_freeze.py", "runtime_identity.py", "PREPARATION_PROTOCOL_ZH.md")
EXECUTION = ("run_once.py", "outer_common.py", "EXECUTION_PROTOCOL_ZH.md")
SCIENCE = {
    "compare_stratified.py": {"bytes": 23757, "sha256": "b85ac07cc5692bfdb42b5829ae13f645b059c9781378d2828ed691bc4c8c7c07"},
    "PROTOCOL_ZH.md": {"bytes": 9619, "sha256": "109c7f9a84b3a02e604cb673339f7a08a3b79c444247b8b7ad928b443c1566db"},
    "INPUT_BINDINGS.json": {"bytes": 8010, "sha256": "5bfdf487e1c12c03213147598788e7caf75ae1ab0b46a275c7514b05c0bd3d31"},
}
ROOTS = ("original_run", "original_execution", "original_source", "cost_run", "cost_source", "receipts")
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
LIMITS = {"inner_deadline_seconds": 600, "child_wait_seconds": 660, "leader_reap_seconds": 5,
          "adopted_drain_seconds": 5, "supervisor_seconds": 1200,
          "required_free_bytes": 268435456, "state_json_bytes_limit": 134217728,
          "maximum_transitions": 8000000}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(os.path.abspath(path))
    need(path == path.resolve() and path.is_file() and not path.is_symlink(), "Canonical ordinary file: " + str(path))
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def directory(path, names):
    need(path == path.resolve() and path.is_dir(), "Canonical directory")
    need({p.name for p in path.iterdir()} == set(names), "Exact source inventory")
    return {n: identity(path / n) for n in sorted(names)}


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def candidate(path, sha, names, key="files"):
    need(identity(path)["sha256"] == sha, "Fixed candidate manifest")
    data = json.loads(path.read_bytes())[key]
    need(set(data) == set(names), "Candidate exact member names")
    return {n: {k: data[n][k] for k in ("bytes", "sha256")} for n in names}


def main():
    parser = argparse.ArgumentParser()
    for key in (*ROOTS, "science", "execution", "owner", "cache", "output",
                "science_candidate", "preparation_candidate", "execution_candidate"):
        parser.add_argument("--" + key.replace("_", "-"), required=True, type=Path)
    for key in ("science_candidate_sha256", "preparation_candidate_sha256",
                "execution_candidate_sha256", "preparation_publication"):
        parser.add_argument("--" + key.replace("_", "-"), required=True)
    args = parser.parse_args()
    output, science, execution, cache = (getattr(args, n).absolute() for n in ("output", "science", "execution", "cache"))
    roots = {n: getattr(args, n).absolute() for n in ROOTS}
    protected = (HERE, science, execution, args.owner.absolute().parent, *roots.values())
    need(output == output.resolve() and cache == cache.resolve(), "Canonical owned output/cache")
    need(all(output != p and p not in output.parents and output not in p.parents for p in protected), "New output outside retained roots")
    need(cache.is_dir() and not any(cache.iterdir()) and cache != output, "Existing new empty owned cache")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize
         and sys.pycache_prefix is not None and Path(sys.pycache_prefix).resolve() == cache, "I/S/B and declared empty cache prefix")
    output.mkdir(mode=0o700)
    started, errors, before, after, rt_before, rt_after = time.monotonic(), [], None, None, None, None
    generated = {}
    try:
        need(len(args.preparation_publication) == 40 and all(c in "0123456789abcdef" for c in args.preparation_publication),
             "Upstream publication metadata; actual Git readback remains external")
        expected_prep = candidate(args.preparation_candidate, args.preparation_candidate_sha256, PREPARATION)
        expected_exec = candidate(args.execution_candidate, args.execution_candidate_sha256, EXECUTION)
        expected_science = candidate(args.science_candidate, args.science_candidate_sha256, SCIENCE, "sources")
        need(directory(HERE, PREPARATION) == expected_prep, "Approved preparation bytes before helper import")
        need(directory(science, SCIENCE) == expected_science == SCIENCE, "Unchanged three scientific sources")
        need(directory(execution, EXECUTION) == expected_exec, "Approved outer sources")
        need(identity(args.owner) == OWNER, "Fixed existing Owner; no import in preparation")
        bindings = json.loads((science / "INPUT_BINDINGS.json").read_bytes())
        need(bindings["schema"] == "hepta.mlmc-stratified.inputs.v1" and set(bindings["roots"]) == set(ROOTS), "Input binding schema")
        need(bindings["plan"]["rows"] == 75 and bindings["plan"]["dp_states_including_bases"] == 76035
             and bindings["plan"]["budgets"] == [64, 128, 256, 512, 1024], "Unchanged scientific plan")
        tracked = {"preparation/" + n: HERE / n for n in PREPARATION}
        tracked.update({"science/" + n: science / n for n in SCIENCE})
        tracked.update({"execution/" + n: execution / n for n in EXECUTION})
        for key, root in roots.items():
            need(root == root.resolve() and root.is_dir(), "Canonical retained input root")
            for name, fixed in bindings["roots"][key].items():
                need(not Path(name).is_absolute() and ".." not in Path(name).parts, "Relative bound input")
                path = root / name
                need(identity(path) == fixed, "Input identity: " + key + "/" + name)
                tracked["input/" + key + "/" + name] = path
        need(sum(len(v) for v in bindings["roots"].values()) == 38, "Thirty-eight fixed input files")
        tracked.update({"owner": args.owner.absolute(), "science_candidate": args.science_candidate,
                        "preparation_candidate": args.preparation_candidate, "execution_candidate": args.execution_candidate})
        before = {n: identity(p) for n, p in tracked.items()}
        for root, names in ((HERE, PREPARATION), (science, SCIENCE), (execution, EXECUTION)):
            for name in names:
                if name.endswith(".py"):
                    ast.parse((root / name).read_bytes(), filename=name)
        spec = importlib.util.spec_from_file_location("stratified_runtime_metadata", HERE / "runtime_identity.py")
        metadata = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = metadata
        spec.loader.exec_module(metadata)  # Reviewed standard-library metadata only.
        rt_before = metadata.snapshot(cache)
        prior_runtime = json.loads((roots["original_source"] / "SOURCE_FREEZE.json").read_bytes())["runtime"]
        need(rt_before["executable"]["path"] == prior_runtime["python"]["resolved"], "Same original Python executable")
        selected = prior_runtime["stdlib_files"] | bindings["additional_stdlib_files"]
        need(len(prior_runtime["stdlib_files"]) == 60 and len(selected) == 65, "Scientific declared stdlib subset")
        for name, fixed in selected.items():
            need(rt_before["files"][str(Path(prior_runtime["stdlib_root"]) / name)] == fixed, "Original/scientific stdlib subset")
        source_freeze = {"schema": "hepta.mlmc-stratified.freeze.v1", "sources": SCIENCE,
                         "runtime": rt_before, "root_paths": {n: str(p) for n, p in roots.items()},
                         "inputs": bindings["roots"], "plan": bindings["plan"],
                         "preparation_publication": args.preparation_publication,
                         "source_candidate": identity(args.science_candidate)}
        put(output / "SCIENCE_SOURCE_FREEZE.json", source_freeze)
        outer_freeze = {"schema": "hepta.mlmc-stratified.execution.freeze.v1", "sources": expected_exec,
                        "science_freeze": identity(output / "SCIENCE_SOURCE_FREEZE.json"),
                        "owner": {"path": str(args.owner.absolute()), **OWNER}, "limits": LIMITS,
                        "preparation_candidate": identity(args.preparation_candidate),
                        "execution_candidate": identity(args.execution_candidate)}
        put(output / "EXECUTION_SOURCE_FREEZE.json", outer_freeze)
        put(output / "LOCATIONS.json", {"science": str(science), "execution": str(execution),
            "owner": str(args.owner.absolute()), "input_roots": {n: str(p) for n, p in roots.items()},
            "preparation_output": str(output), "pycache_prefix": str(cache),
            "resolved_python": rt_before["executable"]["path"],
            "science_freeze": identity(output / "SCIENCE_SOURCE_FREEZE.json"),
            "execution_freeze": identity(output / "EXECUTION_SOURCE_FREEZE.json"),
            "proposed_formal_output": str(output.parent / "run_v1"),
            "actual_formal_output": None, "scientific_execution": False,
            "path_scope": "Actual supplied paths; retained workspace inputs stay read-only. Future output must pass its actual space gate."})
        after = {n: identity(p) for n, p in tracked.items()}
        rt_after = metadata.snapshot(cache)
        need(before == after and rt_before == rt_after, "Metadata preparation identities before/after")
        generated = {n: identity(output / n) for n in ("SCIENCE_SOURCE_FREEZE.json", "EXECUTION_SOURCE_FREEZE.json", "LOCATIONS.json")}
    except BaseException as exc:
        errors.append({"type": type(exc).__name__, "detail": str(exc)})
    result = {"schema": "hepta.mlmc-stratified.preparation.v1", "passed": not errors, "errors": errors,
              "intended_exit_code": 0 if not errors else 1, "actual_exit_receipt_external": True,
              "before": before, "after": after, "runtime_equal": rt_before is not None and rt_before == rt_after,
              "generated": generated, "wall_seconds": time.monotonic() - started,
              "scientific_imports": 0, "saved_law_aggregation": False, "dp_executed": False,
              "new_atoms": 0, "child_processes": 0, "model_calls": 0}
    put(output / "RESULT.json", result)
    put(output / "MANIFEST.json", {"files": {p.name: identity(p) for p in sorted(output.iterdir())}})
    print(json.dumps({"passed": not errors, "generated": generated}, sort_keys=True), flush=True)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
