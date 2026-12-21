"""Create two identity freezes only; never import or execute critic/reference code."""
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
PREP = ("runtime_identity.py", "prepare_freeze.py", "PREPARATION_PROTOCOL.md")
EXECUTION = ("collect.py", "outer_common.py", "EXECUTION_PROTOCOL.md")
PUBLICATION = "d61c6bb6a834cc6c222c7ac8c47755e3b01dcc48"
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
SCIENCE = {
    "exact_math.py": (1314, "0b91a1f275492fad777aa62339c46b14333858b4e4662e69e138981a009834cf"),
    "node_ledger.py": (10805, "4bd431f79395eb92af583a46fb5586252f89025ec893b860907ccceb7fc1f0cf"),
    "other_cases.py": (7404, "e475dea979023b2195fd0681f9e3d7cad58a605aefac8e16fe1dd28d68549d3c"),
    "check_critic.py": (11995, "3d9d7ba728d46102fa9e173403a42c99ba70504c3cc0c8bdf6281be6f334e845"),
    "INPUT_BINDINGS.json": (1579, "c382064872f6efae0d8d2177bff81a59f8803707d70178335ce5aca1f992adc2"),
    "EXECUTION_PROTOCOL.md": (4074, "0e6e1faf0a00e9d643c70d074c3f070877ea60e418de49633b56381214d7ac1e"),
}
COUNTS = {"cases_started": 62, "cases_completed": 62, "named_checks": 366,
          "node_records": 126, "direction_records": 48, "counterexample_records": 4,
          "update_records": 31, "reference_started": 18, "reference_completed": 18}
LIMITS = {"child_wait_seconds": 180, "leader_reap_seconds": 5, "adopted_drain_seconds": 5,
          "supervisor_seconds": 300, "memory_max_bytes": 536870912,
          "cpu_quota_percent": 100, "nice": 10}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    path = Path(os.path.abspath(path))
    need(path == path.resolve(), "canonical identity path: " + str(path))
    need(path.is_file() and not path.is_symlink(), "ordinary file: " + str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def directory(path, names):
    need(path.is_dir() and path == path.resolve(), "canonical source directory")
    need({p.name for p in path.iterdir()} == set(names), "exact source directory: " + str(path))
    return {name: identity(path / name) for name in sorted(names)}


def manifest(path, expected_sha, names):
    need(identity(path)["sha256"] == expected_sha, "candidate manifest identity")
    result = json.loads(path.read_text())
    need(set(result["files"]) == set(names), "candidate exact names")
    return result["files"]


def main():
    parser = argparse.ArgumentParser()
    for key in ("science", "execution", "owner", "cache", "output", "preparation-manifest", "execution-manifest"):
        parser.add_argument("--" + key, required=True, type=Path)
    for key in ("preparation-manifest-sha256", "execution-manifest-sha256", "preparation-publication"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    need(output == output.resolve(), "canonical new output")
    output.mkdir(parents=True, exist_ok=False)
    started, failures, before, after = time.monotonic(), [], None, None
    generated, rt_before, rt_after = {}, None, None
    try:
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1
             and sys.dont_write_bytecode and not sys.flags.optimize, "isolated no-site bytecode-off assertions")
        need(Path(__file__).absolute() == HERE / "prepare_freeze.py", "actual fixed entry")
        need(len(args.preparation_publication) == 40
             and all(c in "0123456789abcdef" for c in args.preparation_publication), "publication format")
        prep_expected = manifest(args.preparation_manifest, args.preparation_manifest_sha256, PREP)
        exec_expected = manifest(args.execution_manifest, args.execution_manifest_sha256, EXECUTION)
        prep_actual = directory(HERE, PREP)
        need(prep_actual == prep_expected, "approved preparation bytes")
        science, execution, owner = args.science.absolute(), args.execution.absolute(), args.owner.absolute()
        fixed = science.parent
        need(science.name == "recursive_critic_qualification_20261221"
             and execution == fixed / "execution" and owner == fixed / "ownership" / "ownership.py",
             "fixed sibling layout")
        need(fixed not in output.parents and output not in fixed.parents and output != fixed,
             "new output outside protected fixed tree")
        need(directory(owner.parent, ("ownership.py",))["ownership.py"] == OWNER, "unchanged owner")
        source_ids = directory(science, SCIENCE)
        need(source_ids == {n: {"bytes": v[0], "sha256": v[1]} for n, v in SCIENCE.items()}, "published six sources")
        need(directory(execution, EXECUTION) == exec_expected, "approved outer bytes")
        bindings = json.loads((science / "INPUT_BINDINGS.json").read_text())
        input_ids = {name: identity(science / name) for name in bindings["files"]}
        need(input_ids == bindings["files"] and len(input_ids) == 7, "seven fixed inputs")
        by_parent = {}
        for name in input_ids:
            path = (science / name).resolve()
            need(path.is_relative_to(fixed), "bound input inside fixed tree")
            by_parent.setdefault(path.parent, []).append(path.name)
        for path, names in by_parent.items():
            directory(path, names)
        asts = {}
        for prefix, root, names in (("science", science, SCIENCE), ("execution", execution, EXECUTION),
                                     ("preparation", HERE, PREP)):
            for name in names:
                if name.endswith(".py"):
                    asts[prefix + "/" + name] = ast.parse((root / name).read_text(), filename=name)
        assigned = {n.targets[0].id: ast.literal_eval(n.value)
                    for n in asts["science/check_critic.py"].body
                    if isinstance(n, ast.Assign) and len(n.targets) == 1
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "SOURCES"}
        need(set(assigned["SOURCES"]) == set(SCIENCE), "AST source inventory")
        plan_path = science / bindings["plan"]
        plan = json.loads(plan_path.read_text())
        need(plan["totals"]["cases"] == 62 and plan["totals"]["named_math_assertions"] == 366
             and {k: v["cases"] for k, v in plan["groups"].items()} == {"T": 18, "H": 9, "N": 4, "U": 31},
             "unchanged finite plan")
        tracked = {"prep/" + n: HERE / n for n in PREP}
        tracked.update({"science/" + n: science / n for n in SCIENCE})
        tracked.update({"execution/" + n: execution / n for n in EXECUTION})
        tracked.update({"input/" + n: science / n for n in input_ids})
        tracked.update({"owner": owner, "prep_manifest": args.preparation_manifest,
                        "execution_manifest": args.execution_manifest})
        before = {n: identity(p) for n, p in tracked.items()}
        spec = importlib.util.spec_from_file_location("critic_runtime_metadata", HERE / "runtime_identity.py")
        metadata = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = metadata
        spec.loader.exec_module(metadata)  # Only the reviewed stdlib metadata helper.
        rt_before = metadata.snapshot(args.cache)
        freeze = {"schema": "hepta.ndu.recursive-critic-qualification.freeze.v1",
                  "source_publication": PUBLICATION, "preparation_publication": args.preparation_publication,
                  "sources": source_ids, "runtime": rt_before, "input_bindings": input_ids,
                  "plan_identity": identity(plan_path), "expected_counts": COUNTS,
                  "expected_update_tally": plan["groups"]["U"]["analytical_expected"]}
        put(output / "SCIENCE_SOURCE_FREEZE.json", freeze)
        science_freeze = identity(output / "SCIENCE_SOURCE_FREEZE.json")
        outer = {"schema": "hepta.ndu.recursive-critic-execution.freeze.v1", "sources": exec_expected,
                 "science_freeze": science_freeze, "science_source_publication": PUBLICATION,
                 "owner": OWNER, "limits": LIMITS,
                 "preparation_manifest": identity(args.preparation_manifest),
                 "execution_candidate_manifest": identity(args.execution_manifest)}
        put(output / "EXECUTION_SOURCE_FREEZE.json", outer)
        execution_freeze = identity(output / "EXECUTION_SOURCE_FREEZE.json")
        locations = {"fixed_root": str(fixed), "science": str(science), "execution": str(execution),
                     "owner": str(owner), "pycache_prefix": str(args.cache.absolute()),
                     "invoked_python": sys.executable, "resolved_python": rt_before["executable"]["path"],
                     "science_freeze": science_freeze, "execution_freeze": execution_freeze,
                     "future_output": str(fixed.parent / "qualification_v1"), "limits": LIMITS,
                     "science_executed": False,
                     "next_gate": "Root reviews, publishes and reads back both freezes; separate staging/execution authorization."}
        put(output / "LOCATIONS.json", locations)
        after = {n: identity(p) for n, p in tracked.items()}
        rt_after = metadata.snapshot(args.cache)
        need(before == after and rt_before == rt_after, "complete preparation before/after identity")
        for name in ("SCIENCE_SOURCE_FREEZE.json", "EXECUTION_SOURCE_FREEZE.json", "LOCATIONS.json"):
            generated[name] = identity(output / name)
    except BaseException as exc:
        failures.append({"type": type(exc).__name__, "detail": str(exc)})
    result = {"schema": "hepta.ndu.recursive-critic-preparation.v1", "passed": not failures,
              "intended_exit_code": 0 if not failures else 1, "failures": failures,
              "source_publication": PUBLICATION, "before": before, "after": after,
              "runtime_equal": rt_before is not None and rt_before == rt_after, "generated": generated,
              "elapsed_seconds": time.monotonic() - started,
              "science_imports": 0, "reference_calls": 0, "cases_generated": 0,
              "child_processes": 0, "model_calls": 0,
              "scope": "Byte/AST/runtime metadata only. An intended exit is not the upstream process receipt."}
    put(output / "RESULT.json", result)
    put(output / "MANIFEST.json", {"files": {p.name: identity(p) for p in sorted(output.iterdir())}})
    print(json.dumps({"passed": not failures, "generated": generated}, sort_keys=True), flush=True)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
