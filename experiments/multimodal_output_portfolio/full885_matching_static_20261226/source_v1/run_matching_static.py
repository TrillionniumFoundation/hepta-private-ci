"""Bounded new static evaluation using original full885 code and retained weights."""
import argparse
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time
import traceback
import zipfile

ENTERED = time.monotonic()
CAPTURED_JOB = os.environ.get("HEPTA_RUNTIME_JOB_ID")
def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def write(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as f:
        view = memoryview(raw)
        while view:
            n = f.write(view)
            if not n:
                raise OSError("Nonprogressing complete write")
            view = view[n:]
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError("Complete output readback differs")
def fsha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()
def read_bound(path, expected, limit=1 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected original regular single-link input")
    data = path.read_bytes()
    if len(data) > limit or sha(data) != expected:
        raise ValueError("Original input hash/size differs: " + str(path))
    return data
def inventory(root):
    rows = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Unexpected output symlink")
        if p.is_file():
            rows[p.relative_to(root).as_posix()] = {"bytes": p.stat().st_size, "sha256": fsha(p)}
    return rows
def row_bytes(a, c):
    return a[c].tobytes(order="C")
def word(x):
    return {"float_hex": float(x).hex(), "ieee754_le_hex": struct.pack("<d", float(x)).hex(),
            "display": float(x)}

def run(args, root):
    here = Path(__file__).resolve().parent
    pub_raw = args.publication.read_bytes()
    pub = json.loads(pub_raw)
    if pub["commit"] != args.commit or len(args.commit) != 40:
        raise ValueError("Publication commit mismatch")
    for name, item in pub["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe publication member")
        raw = read_bound(here / name, item["sha256"])
        if len(raw) != item["bytes"]:
            raise ValueError("Published source byte length differs")
    if fsha(here / "SOURCE_MANIFEST.json") != pub["source_manifest_sha256"]:
        raise ValueError("Published manifest differs")
    plan = json.loads((here / "PROTOCOL.json").read_bytes())
    src = Path(plan["frozen_source_root"])
    old_source_raw = read_bound(src / "SOURCE_MANIFEST.json", plan["original_source_manifest"])
    old_members = json.loads(old_source_raw)["files"]
    for name, item in old_members.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe original source member")
        raw = read_bound(src / name, item["sha256"])
        if len(raw) != item["bytes"]:
            raise ValueError("Frozen source length differs")
    env_raw = read_bound(plan["environment_lock"], plan["environment_sha256"])
    lock = json.loads(env_raw)
    actual = {"python_version": sys.version, "implementation": platform.python_implementation(),
              "numpy": importlib.metadata.version("numpy"),
              "python_executable": sys.executable,
              "python_executable_sha256": fsha(sys.executable)}
    if any(actual[k] != lock[k] for k in actual):
        raise ValueError("Original numerical environment changed")
    variables = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
    if any(os.environ.get(k) != "1" for k in variables):
        raise ValueError("One numerical thread required")
    r = plan["resources"]
    resource.setrlimit(resource.RLIMIT_CPU, tuple(r["rlimit_cpu"]))
    resource.setrlimit(resource.RLIMIT_AS, (r["rlimit_as_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (r["rlimit_fsize_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity:
        raise ValueError("No available CPU")
    os.sched_setaffinity(0, {affinity[0]})
    if os.getpriority(os.PRIO_PROCESS, 0) != 15:
        raise ValueError("Expected normal nice15 runtime")
    write(root / "ADMISSION.json", encode({"published_commit": args.commit,
        "protocol": plan, "environment": actual, "runtime_job_id": CAPTURED_JOB,
        "affinity": sorted(os.sched_getaffinity(0)),
        "limits": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                   "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                   "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))}}))
    write(root / "PUBLICATION.original.json", pub_raw)
    write(root / "ORIGINAL_SOURCE_MANIFEST.json", old_source_raw)
    sys.path.insert(0, str(src))
    import numpy as np
    from fg_dependencies import load
    from fg_inputs import restore_inputs
    from fg_parameters import SHAPES, identity, snapshot
    from fg_retention import Store
    from fg_engine import Engine
    from fg_return_reader import read_capture

    reference, external = load(src / "closure")
    cohort = Path(plan["cohort_root"])
    cohort_raw = read_bound(cohort / "INDEX.json", plan["cohort_index_sha256"])
    parameters, observed, mean, signal, provider = restore_inputs(cohort, reference)
    ro = Path(plan["readonly_root"])
    weights_raw = read_bound(ro / "FINAL_WEIGHTS/MANIFEST.json", plan["weights_manifest_sha256"])
    wm = json.loads(weights_raw)
    final = {}
    for name, shape in SHAPES.items():
        item = wm["files"][name]
        if item["path"] != "FINAL_WEIGHTS/" + name + ".npy":
            raise ValueError("Unexpected original NPY member")
        raw = read_bound(ro / item["path"], item["sha256"], 65536)
        a = np.load(io.BytesIO(raw), allow_pickle=False)
        if a.dtype.str != "<f8" or a.shape != shape or len(raw) != item["bytes"]:
            raise ValueError("Wrong retained full885 weight block")
        final[name] = a
        write(root / "INPUT_FINAL_WEIGHTS" / (name + ".npy"), raw)
    if (identity(parameters) != plan["baseline_parameter_id"]
            or identity(final) != plan["final_parameter_id"]
            or wm["parameter_id"] != plan["final_parameter_id"]):
        raise ValueError("Wrong initial/final parameter identity")
    policies = {}
    for label in ("initial", "final"):
        raw = read_bound(ro / "policy_inputs" / (label + ".json"), plan[label + "_policy_sha256"])
        policies[label] = json.loads(raw)
        if len(policies[label]["contexts"]) != 2:
            raise ValueError("Original two-context readback required")
        write(root / "ORIGINAL_POLICY" / (label + ".json"), raw)
    training_raw = read_bound(plan["training_result_path"], plan["training_result_sha256"])
    original = json.loads(training_raw)
    if original["passed"] is not True or original["final_parameter_id"] != identity(final):
        raise ValueError("Original complete training identity differs")
    write(root / "ORIGINAL_TRAINING_RESULT.json", training_raw)
    write(root / "ORIGINAL_WEIGHT_MANIFEST.json", weights_raw)
    write(root / "ORIGINAL_COHORT_INDEX.json", cohort_raw)

    class ObservedStore(Store):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.completed = {}
        def capture(self, name, value, *, completed_call=None):
            super().capture(name, value, completed_call=completed_call)
            self.completed[name] = value

    store = ObservedStore(root / "returns", seconds=r["store_work_seconds"],
                          raw_cap=r["raw_cap_bytes"])
    engine = Engine(reference, external, store, parameters, observed, mean, signal, provider)
    final_ce = engine.static_ce(final)
    engine.check()
    store.capture("ALL_NEW_NAMED_CALLS", engine.calls)
    comparisons = []
    for label, start in (("initial", 0), ("final", 6)):
        policy = policies[label]
        expected_id = plan["baseline_parameter_id"] if label == "initial" else plan["final_parameter_id"]
        if policy["parameter_id"] != expected_id:
            raise ValueError("Original saved policy parameter identity differs")
        state = store.completed[f"call{start + 1:05d}_static_initial"]
        readout = store.completed[f"call{start + 2:05d}_static_readout"]
        head = store.completed[f"call{start + 3:05d}_static_head"]
        terminal = store.completed[f"call{start + 5:05d}_static_terminal"]
        flat = state.flat()
        for c, context in enumerate(policy["contexts"]):
            roots = [n for n in context["nodes"] if n["history"] == []]
            if len(roots) != 1 or context["context"] != c:
                raise ValueError("Expected one original root in each context")
            old = roots[0]
            pairs = {"state400": (row_bytes(flat, c), old["state400_words_le_hex"]),
                     "readout8": (row_bytes(readout, c), old["readout_original"]["words_le_hex"]),
                     "head42": (row_bytes(head, c), old["head_output_original"]["words_le_hex"]),
                     "gross_terminal_ce": (row_bytes(terminal.value, c), old["gross_terminal_ce_original"]["words_le_hex"]),
                     "terminal_log_moment": (row_bytes(terminal.log_moment, c), old["terminal_log_moment_original"]["words_le_hex"]),
                     "component_log_moment": (row_bytes(terminal.component_log_moment, c), old["component_log_moment_original"]["words_le_hex"])}
            comparisons.append({"snapshot": label, "context": c,
                "equal_bytes": {k: raw.hex() == expected for k, (raw, expected) in pairs.items()},
                "returned_sha256": {k: sha(raw) for k, (raw, _) in pairs.items()},
                "gross_terminal_ce": word(terminal.value[c])})
    # Exact source returns above are all captured before any numerical acceptance.
    comparison = {"root_comparisons": comparisons,
        "baseline_reported_word": word(engine.baseline_ce),
        "final_static_reported_word": word(final_ce),
        "baseline_original_word_equal": float(original["baseline_ce"]).hex() == engine.baseline_ce.hex(),
        "new_static_improvement": word(final_ce - engine.baseline_ce)}
    store.capture("ROOT_COMPARISON_BEFORE_ASSERT", comparison)
    write(root / "ROOT_COMPARISON_BEFORE_ASSERT.json", encode(comparison))
    if (not comparison["baseline_original_word_equal"]
            or any(not all(x["equal_bytes"].values()) for x in comparisons)):
        raise AssertionError("Actual same-generator static differs from original retained root")
    if [x["name"] for x in engine.calls] != plan["expected_named_calls"] * 2:
        raise AssertionError("Exactly two complete original static evaluations required")
    totals = {}
    for call in engine.calls:
        if call["status"] != "returned_and_retained":
            raise AssertionError("Every original named call must be retained")
        for name, counts in call["counts"]["counts"].items():
            total = totals.setdefault(name, {k: 0 for k in counts})
            for k, v in counts.items():
                total[k] += v
    for name, counts in totals.items():
        expected = 2 if name in ("encoder_prepare", "initial_state", "terminal_score") else 0
        if counts != {"attempted": expected, "completed": expected,
                      "attempted_examples": expected * 2, "completed_examples": expected * 2}:
            raise AssertionError("Actual new original operator count differs: " + name)

    new_row = {"index": 3, "kind": "final_same_generator_static_emit3",
        "parameter_id": identity(final), "ce": final_ce, "ndu": final_ce,
        "eligible": final_ce >= engine.baseline_ce}
    menu = [dict(x) for x in original["menu"]] + [new_row]
    store.capture("EXPANDED_MENU_BEFORE_SELECTION", menu)
    selected = max((x for x in menu if x["eligible"]), key=lambda x: (x["ndu"], -x["index"]))
    decision = {"selected": selected, "menu": menu, "old_selection_unchanged": original["selection"],
        "rule": plan["new_menu_rule"], "final_static_strict_improvement":
            final_ce > engine.baseline_ce and final_ce >= engine.baseline_ce + plan["minimum_improvement_margin"],
        "dynamic_metrics_source": "Original retained full885 training results; zero new dynamic forwards",
        "generator_improvement_is_query_value": False}
    store.capture("NEW_SELECTION_RETURNED", decision)
    write(root / "NEW_SELECTION_RETURNED.json", encode(decision))
    names = list(store.completed)
    readbacks = []
    for name in names:
        decoded = read_capture(store.root, name)
        readbacks.append({"name": name, "manifest": decoded["manifest"],
                          "array_contents": len(decoded["array_bytes"])})
    write(root / "TYPED_READBACKS.json", encode(readbacks))
    engine.check()
    # Bind all consumed original words and source again after the new evaluation.
    for name, item in old_members.items():
        read_bound(src / name, item["sha256"])
    binding = json.loads((src / "UPSTREAM_BINDING.json").read_bytes())
    for item in binding["closure_members"]:
        read_bound(src / "closure" / item["closure_path"], item["sha256"])
    read_bound(plan["environment_lock"], plan["environment_sha256"])
    for name, item in pub["files"].items():
        read_bound(here / name, item["sha256"])
    read_bound(cohort / "INDEX.json", plan["cohort_index_sha256"])
    ci = json.loads(cohort_raw)
    for item in ci["files"].values():
        read_bound(cohort / item["path"], item["sha256"], 65536)
    for item in wm["files"].values():
        read_bound(ro / item["path"], item["sha256"], 65536)
    for label in ("initial", "final"):
        read_bound(ro / "policy_inputs" / (label + ".json"), plan[label + "_policy_sha256"])
    if os.environ.get("HEPTA_RUNTIME_JOB_ID") != CAPTURED_JOB:
        raise ValueError("Normal runtime identity changed")
    result = {"schema": "hepta.full885.matching-static.actual.v1", "passed": True,
        "source_commit": args.commit, "runtime_job_id": CAPTURED_JOB,
        "initial_parameter_id": identity(parameters), "final_parameter_id": identity(final),
        "new_static_forwards": 2, "contexts": 2, "actual_named_calls": len(engine.calls),
        "actual_original_operator_counts": totals, "actual_complete_typed_readbacks": len(readbacks),
        "root_comparisons": comparisons, "baseline_ce": engine.baseline_ce,
        "final_same_generator_static_ce": final_ce, "new_selection": decision,
        "new_dynamic_trees": 0, "new_C0": 0, "new_reverse": 0, "parameter_updates": 0,
        "natural_bank_reads": 0, "old_originals_unchanged": True,
        "underlying_real_IEEE_enclosure_claim": False, "new_static_training_control": False,
        "generalization_claim": False, "score_scope": plan["score_scope"],
        "candidate_did_not_improve_is_not_execution_failure": True,
        "all_evaluations_and_returns_counted": True, "stop_reason": "fixed_two_static_evaluations_complete"}
    write(root / "RESULT.json", encode(result))
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publication", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    os.umask(0o077)
    result, failure, errors = None, None, []
    try:
        result = run(args, root)
    except BaseException as e:
        failure = {"type": type(e).__name__, "message": str(e), "traceback": traceback.format_exc()}
        try:
            write(root / "FAILURE.json", encode(failure))
        except BaseException as nested:
            errors.append({"stage": "failure_record", "error": repr(nested)})
    archive = None
    try:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        write(root / "PROCESS.json", encode({"status": "PASSED" if result is not None and failure is None and not errors else "FAILED",
            "error": failure, "errors": errors, "runtime_job_id": CAPTURED_JOB,
            "wall_before_archive_seconds": time.monotonic() - ENTERED,
            "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime}))
        members = inventory(root)
        write(root / "FILE_MANIFEST.json", encode({"files": members}))
        zpath = root.with_name(root.name + ".original.zip")
        with zipfile.ZipFile(zpath, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name in sorted(members):
                z.write(root / name, name)
            z.write(root / "FILE_MANIFEST.json", "FILE_MANIFEST.json")
        if zpath.stat().st_size > 67108864:
            raise ValueError("Fixed archive bound exceeded")
        with zipfile.ZipFile(zpath) as z:
            if z.testzip() is not None or set(z.namelist()) != set(members) | {"FILE_MANIFEST.json"}:
                raise ValueError("Complete archive CRC/member set differs")
            for name, item in members.items():
                raw = z.read(name)
                if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
                    raise ValueError("Complete archive member differs")
        archive = {"path": str(zpath), "bytes": zpath.stat().st_size, "sha256": fsha(zpath),
                   "all_member_sha256_and_crc_verified": True, "payload_members": len(members)}
    except BaseException as e:
        errors.append({"stage": "finalization", "type": type(e).__name__, "message": str(e),
                       "traceback": traceback.format_exc()})
    passed = result is not None and failure is None and not errors and archive is not None
    receipt = {"passed": passed, "archive": archive, "errors": errors, "runtime_job_id": CAPTURED_JOB,
               "wall_total_seconds": time.monotonic() - ENTERED, "actual_normal_h_exit_required": True}
    try:
        write(root.with_name(root.name + ".RECEIPT.json"), encode(receipt))
    except BaseException as e:
        passed = False
        receipt["receipt_write_error"] = repr(e)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if passed else 1
if __name__ == "__main__":
    raise SystemExit(main())
