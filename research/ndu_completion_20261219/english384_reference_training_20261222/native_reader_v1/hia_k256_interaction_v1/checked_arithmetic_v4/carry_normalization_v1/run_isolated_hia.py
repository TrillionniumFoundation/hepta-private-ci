"""Isolated fixed-source entry; target machine code is never executed."""
import argparse, hashlib, importlib, importlib.util, json, os, sys, time, warnings
from pathlib import Path

ROOT = Path("/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4")
OLD = ROOT / "source_v1"
SRC = ROOT / "source_carry_v1"
PARENT_FREEZE_PIN = (9472, "e167bb90f787efe88a9d762aab406f63c6357a704651191d7646e1735ef5d9ce")
PY = Path("/home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python")
SITE = PY.parent.parent / "lib/python3.12/site-packages"
LIB = SITE / "z3/lib/libz3.so"
PINS = {
    str(PY): (8020928, "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"),
    str(PY.parent.parent / "pyvenv.cfg"): (195, "15b2f58eef91ff5e364548385ab8d7c7e0e756e7a3ca02eab477ca9f8e7c1105"),
    str(LIB): (22597712, "56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3"),
}
ORIGINALS = {
    "ORIGINAL_CORE.json": (12706, "030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3"),
    "ORIGINAL_OBJECT.o": (2040, "051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13"),
    "ORIGINAL_FINAL.elf": (13712, "907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc"),
}


def need(value, message):
    if not value:
        raise RuntimeError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pairs(items):
    d = {}
    for k, v in items:
        need(k not in d, "duplicate JSON key")
        d[k] = v
    return d


def whole(path, wanted):
    path = Path(path)
    need(path.resolve(strict=True) == path and path.is_file() and not path.is_symlink(), "regular real path")
    a = path.stat()
    need(a.st_size == wanted[0], "input size")
    raw = path.read_bytes()
    b = path.stat()
    keys = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(a, k) == getattr(b, k) for k in keys), "input changed during read")
    need((len(raw), pin(raw)["sha256"]) == wanted, "whole input SHA")
    return raw, {"path": str(path), **pin(raw),
                 "metadata": [str(getattr(a, k)) for k in keys]}


def output(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= 4 << 20, "result cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        need(f.write(raw) == len(raw), "short output")
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, "output full readback")
    return {"path": str(path), **pin(raw)}


def source_path(name):
    return SRC / name


def snapshot(files):
    return {name: whole(source_path(name), (v["bytes"], v["sha256"]))[1]
            for name, v in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("lemma", "artifact"), required=True)
    parser.add_argument("--source-freeze-sha", required=True)
    args = parser.parse_args()
    need(sys.version_info[:3] == (3, 12, 3) and Path(sys.executable) == PY, "fixed interpreter")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode, "-I -S -B required")
    need(Path(__file__).resolve(strict=True) == SRC / "run_isolated_hia.py", "private bootstrap")
    out = ROOT / ("carry_lemma_run_v1" if args.mode == "lemma" else "artifact_carry_run_v1")
    need(not out.exists() and not out.is_symlink() and
         sys.pycache_prefix == str(out / "pycache"), "new run and fresh pycache prefix")
    need(not any(k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST") for k in os.environ),
         "native helper selectors must be absent, not removed by this bootstrap")
    need(not any(k == "hepta" or k.startswith("hepta.") for k in sys.modules), "fresh package namespace")
    raw = (SRC / "SOURCE_FREEZE.json").read_bytes()
    need(len(raw) <= 65536 and pin(raw)["sha256"] == args.source_freeze_sha, "freeze SHA")
    freeze = json.loads(raw, object_pairs_hook=pairs)
    need(freeze["schema"] == "hepta.hia.isolated-v4.carry-source-freeze.v1"
         and freeze["parent_source_root"] == str(OLD)
         and freeze["source_root"] == str(SRC)
         and freeze["parent_source_freeze"] == {"bytes": PARENT_FREEZE_PIN[0], "sha256": PARENT_FREEZE_PIN[1]}
         and len(freeze["files"]) == 57, "57 fixed Python files and exact source roots")
    parent_raw, parent_before = whole(OLD / "SOURCE_FREEZE.json", PARENT_FREEZE_PIN)
    parent = json.loads(parent_raw, object_pairs_hook=pairs)
    changed = {"run_isolated_hia.py", "hepta/hia_safe_core.py", "CARRY_NORMALIZATION_LEMMA_TEST.py"}
    need(parent["schema"] == "hepta.hia.isolated-v4.source-freeze.v1"
         and len(parent["files"]) == 56
         and [x for x in freeze["files"] if x["path"] not in changed] ==
             [x for x in parent["files"] if x["path"] not in changed],
         "54 inherited source members unchanged")
    files = {x["path"]: x for x in freeze["files"]}
    need(len(files) == 57 and all(x in {"run_isolated_hia.py", "CHECKED_ARITHMETIC_V4_TARGETED_TESTS.py",
         "CARRY_NORMALIZATION_LEMMA_TEST.py"} or
         (x.startswith("hepta/") and x.count("/") == 1 and x.endswith(".py")) for x in files),
         "source names")
    before = snapshot(files)
    os.mkdir(out, 0o700)
    report = {"schema": "hepta.hia.isolated-v4.carry-bootstrap-result.v1", "mode": args.mode,
              "parent_freeze_before": parent_before, "parent_freeze_after": None,
              "final_refinement_strategy": "terminal-cross-product.v1",
              "source_before": before, "source_after": None, "runtime_before": {},
              "runtime_after": {}, "originals_before": {}, "originals_after": {},
              "solver_before": None, "solver_after": None, "first_error": None,
              "late_errors": [], "target_ELF_executed": False, "compiler_or_emitter_called": False,
              "native_Z3_called": False, "encoding_check_reperformed": False,
              "required_claims_waived": False}
    started = time.monotonic()
    sc = z3 = None
    try:
        report["runtime_before"] = {name: whole(name, value)[1] for name, value in PINS.items()}
        sys.path[:0] = [str(SRC), str(SITE)]
        sc = importlib.import_module("hepta.hia_safe_core")
        z3 = importlib.import_module("z3")
        report["solver_before"] = sc._solver_identity(z3)
        report["native_Z3_called"] = True
        need(report["solver_before"]["version"] == "4.15.4" and
             report["solver_before"]["library_sha256"] == PINS[str(LIB)][1], "actual Z3 identity")
        libraries = [v for v in z3.z3core.Z3_get_version.__defaults__[0].f._objects.values()
                     if hasattr(v, "_name")]
        need(len(libraries) == 1 and Path(libraries[0]._name).resolve(strict=True) == LIB, "loaded Z3 path")
        if args.mode == "lemma":
            spec = importlib.util.spec_from_file_location("_fixed_carry",
                       SRC / "CARRY_NORMALIZATION_LEMMA_TEST.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            sys.argv = [str(SRC / "CARRY_NORMALIZATION_LEMMA_TEST.py"),
                        "--result", str(out / "LEMMA_RESULT.json")]
            rc = module.main()
            value = json.loads((out / "LEMMA_RESULT.json").read_bytes(), object_pairs_hook=pairs)
            need(rc == 0 and value["complete"] is True and
                 value["actual_solver_query_count"] == 4 and value["actual_check_count"] == 21 and
                 [x["name"] for x in value["queries"]] == list(module.QUERY_NAMES) and
                 [x["result"] for x in value["queries"]] == list(module.EXPECTED) and
                 all(c["passed"] is True for c in value["checks"]), "four fixed carry queries")
        else:
            data = {}
            for name, wanted in ORIGINALS.items():
                data[name], report["originals_before"][name] = whole(ROOT / "transport_v1" / name, wanted)
            try:
                value = sc.validate_safe_core_artifact(
                    data["ORIGINAL_CORE.json"], data["ORIGINAL_OBJECT.o"], data["ORIGINAL_FINAL.elf"],
                    foreign_buffer_exports=(), timeout_ms=60000, query_directory=out / "queries",
                    profile_version=4, artifact_layout=None, scalar_instruction_profile=None,
                    final_refinement_strategy="terminal-cross-product.v1")
            except sc.SafeCoreRejected as exc:
                output(out / "ARTIFACT_RESULT.json",
                       {"error": str(exc), "validation": exc.validation, "counterexample": exc.counterexample})
                raise
            output(out / "ARTIFACT_RESULT.json", value)
            need(value["ok"] is True and value["complete"] is True and value["status"] == "smt_validated"
                 and value["core_sha256"] == "c5b74afd73dc375f3e502e786ca9dd0680eb89f222e10cb71eb69ccffa0f1539"
                 and len(value["obligations"]) == 5
                 and all(x["result"] == x["expected"] for x in value["obligations"])
                 and value["checker"]["producer_reemission_used"] is False, "original five obligations")
            final = value["obligations"][4]
            subnames = ["partition_domain_coverage", "partition_core_paths_disjoint",
                        "partition_machine_paths_disjoint"] + [
                        "terminal_pair_%02d_%02d" % (i, j) for i in range(6) for j in range(29)]
            need(value["model_counts"]["core_terminal_paths"] == 6
                 and value["model_counts"]["machine_terminal_paths"] == 29
                 and final["name"] == "core_to_final_image_return_abort_and_caller_bytes"
                 and final["strategy"] == "terminal-cross-product.v1"
                 and final["complete"] is True and final["completed_subqueries"] == 177
                 and final["partition"]["cross_product_cells"] == 174
                 and final["partition"]["cells_pruned"] == 0
                 and [x["name"] for x in final["subobligations"]] == subnames
                 and all(x["result"] == x["expected"] == "unsat" for x in final["subobligations"]),
                 "entire original terminal cross-product proved")
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        report["source_after"] = snapshot(files)
        need(report["source_after"] == before and (SRC / "SOURCE_FREEZE.json").read_bytes() == raw,
             "source/freeze before-after")
        parent_again, report["parent_freeze_after"] = whole(OLD / "SOURCE_FREEZE.json", PARENT_FREEZE_PIN)
        need(parent_again == parent_raw and report["parent_freeze_after"] == parent_before,
             "parent freeze before-after")
        report["runtime_after"] = {name: whole(name, value)[1] for name, value in PINS.items()}
        need(report["runtime_after"] == report["runtime_before"], "runtime before-after")
        if sc is not None and z3 is not None:
            report["solver_after"] = sc._solver_identity(z3)
            need(report["solver_after"] == report["solver_before"], "solver before-after")
        for name, old in report["originals_before"].items():
            report["originals_after"][name] = whole(old["path"], (old["bytes"], old["sha256"]))[1]
        need(report["originals_before"] == report["originals_after"], "original inputs before-after")
        allowed = {str(SRC / name) for name in files}
        report["imported_hepta"] = {}
        for name, module in tuple(sys.modules.items()):
            if name == "hepta" or name.startswith("hepta."):
                origin = getattr(module, "__file__", None)
                need(origin in allowed, "foreign Hepta import")
                report["imported_hepta"][name] = origin
        need(not (out / "pycache").exists(), "no bytecode writes")
    except BaseException as exc:
        report["late_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    report["passed"] = report["first_error"] is None and not report["late_errors"]
    report["elapsed_before_final_outputs"] = time.monotonic() - started
    result_pin = manifest_pin = None
    try:
        result_pin = output(out / "BOOTSTRAP_RESULT.json", report)
        members = []
        for path in sorted(out.rglob("*")):
            need(not path.is_symlink(), "output symlink")
            if path.is_file():
                need(path.stat().st_size <= 16 << 20, "per-output cap")
                body = path.read_bytes()
                members.append({"path": str(path.relative_to(out)), **pin(body)})
        need(len(members) <= 364 and sum(x["bytes"] for x in members) <= 92 << 20, "output bound")
        if report["passed"]:
            actual = {x["path"]: x for x in members}
            if args.mode == "lemma":
                expected = {"LEMMA_RESULT.json", "BOOTSTRAP_RESULT.json"}
                for row in value["queries"]:
                    query = "lemma_queries/" + row["query_file"]
                    expected.update((query, query + ".result.json"))
                    need({k: actual[query][k] for k in ("bytes", "sha256")} == row["query_pin"]
                         and actual[query + ".result.json"]["bytes"] <= 4096
                         and json.loads((out / (query + ".result.json")).read_bytes(), object_pairs_hook=pairs) == row,
                         "complete carry query and diagnostic retained")
                need(len(members) == 10 and set(actual) == expected
                     and sum(x["bytes"] for x in members) <= 8 << 20, "all four carry queries, no subset")
            else:
                rows = value["obligations"][:4] + value["obligations"][4]["subobligations"]
                expected = {"ARTIFACT_RESULT.json", "BOOTSTRAP_RESULT.json"}
                for row in rows:
                    query = "queries/" + row["query_file"]
                    expected.update((query, query + ".result.json"))
                    need(actual[query]["sha256"] == row["query_sha256"]
                         and actual[query + ".result.json"]["bytes"] <= 1024
                         and json.loads((out / (query + ".result.json")).read_bytes(), object_pairs_hook=pairs) == row,
                         "complete query and diagnostic retained")
                need(len(rows) == 181 and len(members) == 364 and set(actual) == expected,
                     "all 181 queries and diagnostics, no subset acceptance")
        manifest_pin = output(out / "OUTPUT_MANIFEST.json", {"files": members})
    except BaseException as exc:
        report["late_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    passed = report["passed"] and not report["late_errors"]
    print(json.dumps({"passed": passed, "result": result_pin, "manifest": manifest_pin,
                      "first_error": report["first_error"], "late_errors": report["late_errors"]}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
