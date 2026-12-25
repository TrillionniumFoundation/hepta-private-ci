"""SOURCE ONLY: saved-plan and official-wheel regression; no model, native or network."""
import argparse
import ast
import base64
import copy
import csv
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import traceback
from types import SimpleNamespace
import zipfile

PLAN = {"bytes": 359176, "sha256": "3eb71d0ee269601508fc9e9435531c8376aaf758afeabcae28675d2b1f6e23ea"}
SETUPTOOLS = {"bytes": 1255678, "sha256": "67122e78221da5cf550ddd04cf8742c8fe12094483749a792d56cd669d6cf58c"}
RECORD = {"bytes": 50977, "sha256": "348acf7de9f44ad8f6215922f7893bff07502847d3b47c5e568131466b2f7d18"}
FORBIDDEN = {"torch", "rapidfuzz", "numpy", "setuptools", "pkg_resources", "_distutils_hack"}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def bytes_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), "ordinary_regression_input")
    return bytes_identity(p.read_bytes())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(raw) <= 4 << 20, "bounded_saved_regression_record")
    with Path(path).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())


def source_gate(source, sha):
    require(identity(source / "SOURCE_FREEZE.json")["sha256"] == sha, "fixed_candidate_freeze")
    table = json.loads((source / "SOURCE_FREEZE.json").read_bytes())
    require(table["schema"] == "hepta.omni.fulltext.freeze.v1" and len(table["sources"]) == 21,
            "complete_r7_science_count")
    require({p.name for p in source.iterdir()} == set(table["sources"]) | {"SOURCE_FREEZE.json"},
            "closed_source_directory")
    for name, row in table["sources"].items():
        require(identity(source / name) == row, "fixed_science_source:" + name)
        if name.endswith(".py"):
            ast.parse((source / name).read_bytes())
    return table


def unpack(wheel, target):
    total, names = 0, set()
    with zipfile.ZipFile(wheel) as z:
        for entry in z.infolist():
            p = PurePosixPath(entry.filename)
            require(entry.filename not in names and not p.is_absolute() and ".." not in p.parts and
                    str(p) == entry.filename and "\\" not in entry.filename and
                    (entry.external_attr >> 16) & 0o170000 != 0o120000 and not entry.is_dir(),
                    "ordinary_unique_wheel_member")
            names.add(entry.filename)
            total += entry.file_size
            require(entry.file_size <= 4 << 20 and total <= 16 << 20, "bounded_private_wheel_extraction")
            path = target / p
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(z.read(entry))


def saved_reader(data):
    # Replay captured observations, including captured exception text, without querying a provider.
    def read(name):
        if name not in data:
            raise importlib.metadata.PackageNotFoundError(name)
        row = copy.deepcopy(data[name])
        if "error" in row:
            e = row["error"]
            require(e["type"] in {"ValueError", "PackageNotFoundError"}, "known_saved_exception_type")
            raise type(e["type"], (Exception,), {})(e["message"])
        return row
    return read


def independent_record(wheel, raw_record):
    # This checker does not use the candidate's parse_record to reconstruct the reference rows.
    rows = {}
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) == 514, "official_514_archive_members")
        for row in csv.reader(io.StringIO(raw_record.decode(), newline="")):
            require(len(row) == 3 and row[0] not in rows, "independent_record_unique")
            if not row[1] and not row[2]:
                require(row[0] == "setuptools-77.0.3.dist-info/RECORD", "only_owner_self_unhashed")
                rows[row[0]] = None
            else:
                require(row[1].startswith("sha256="), "independent_sha256")
                digest = base64.urlsafe_b64decode(row[1][7:] + "=" * (-len(row[1][7:]) % 4))
                expected = {"bytes": int(row[2]), "sha256": digest.hex()}
                require(len(digest) == 32 and bytes_identity(z.read(row[0])) == expected,
                        "independent_complete_wheel_member:" + row[0])
                rows[row[0]] = expected
        require(set(names) == set(rows), "complete_outer_record_member_set")
    return rows


def main():
    p = argparse.ArgumentParser()
    for name in ("source", "output", "parser-wheel", "setuptools-wheel", "saved-plan"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "checker-sha256"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    require(identity(__file__)["sha256"] == args.checker_sha256, "fixed_regression_source")
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
            not sys.flags.optimize, "isolated_no_site_no_pyc_regression")
    source_gate(args.source, args.freeze_sha256)
    require(identity(args.saved_plan) == PLAN and identity(args.setuptools_wheel) == SETUPTOOLS,
            "fixed_original_plan_and_official_wheel")
    require(not args.output.exists(), "new_regression_output")
    args.output.mkdir()
    started, deadline = time.monotonic(), time.monotonic() + 60
    rows, violations = [], []
    result = {"passed": False, "planned_cases": 16, "planned_accept": 5, "planned_reject": 11,
              "model_calls": 0, "GPU_allocations": 0, "network_requests": 0,
              "native_calls": 0, "scope": "saved R6 metadata and fixed official wheel only"}
    def audit(event, values):
        if (event == "import" and str(values[0]).split(".")[0] in FORBIDDEN) or event in {
                "socket.__new__", "socket.connect", "subprocess.Popen", "os.posix_spawn", "os.system"}:
            violations.append({"event": event, "argument": str(values[0])[:256] if values else None})
            raise RuntimeError("forbidden_regression_operation:" + event)
    def record(name, accepted, expected, detail):
        row = {"name": name, "observed_accepted": accepted, "expected_accepted": expected,
               "check_passed": accepted is expected, **detail}
        rows.append(row)
        save(args.output / ("case_%02d.json" % len(rows)), row)
        require(row["check_passed"], "finite_metadata_expectation:" + name)
    def reject(name, operation, error):
        try:
            operation()
        except ValueError as exc:
            require(str(exc) == error, "specific_rejection:" + name)
            record(name, False, False, {"error": str(exc)})
        else:
            record(name, True, False, {})
    try:
        pycache = Path(sys.pycache_prefix) if sys.pycache_prefix else None
        require(pycache == args.output / "pycache" and not pycache.exists(), "new_empty_regression_cache")
        pycache.mkdir()
        target, wh = args.output / "target", args.output / "wheelhouse"
        target.mkdir(); wh.mkdir()
        wheels = json.loads((args.source / "WHEELS.json").read_bytes())
        require(not any(w["name"] == "setuptools" for w in wheels), "provider_setuptools_not_installed_by_task")
        selected = [w for w in wheels if w["name"] == "packaging"] + [{
            "name": "setuptools", "version": "77.0.3", "filename": "setuptools-77.0.3-py3-none-any.whl",
            "size": SETUPTOOLS["bytes"], "sha256": SETUPTOOLS["sha256"]}]
        require(len(selected) == 2 and {w["name"]: w["version"] for w in selected} ==
                {"packaging": "26.4", "setuptools": "77.0.3"}, "exact_two_private_regression_wheels")
        for item in selected:
            original = args.parser_wheel if item["name"] == "packaging" else args.setuptools_wheel
            require(identity(original) == {"bytes": item["size"], "sha256": item["sha256"]},
                    "fixed_complete_regression_wheel")
            copied = wh / item["filename"]
            with copied.open("xb") as f:
                f.write(original.read_bytes())
            unpack(copied, target)
        sys.path.insert(0, str(args.source))
        sys.path.insert(0, str(target))
        sys.addaudithook(audit)
        import dependency_preflight as candidate
        import loaded_closure
        import official_wheels
        wrong = copy.deepcopy(selected)
        next(w for w in wrong if w["name"] == "setuptools")["sha256"] = "0" * 64
        reject("wrong_whole_setuptools_sha_before_parser_import",
               lambda: candidate.verified_parser(target, wh, wrong, deadline),
               "preflight_whole_pinned_private_wheel")
        require("packaging" not in sys.modules, "parser_not_imported_on_wrong_sha")
        parser, proof = candidate.verified_parser(target, wh, selected, deadline)
        record("two_official_private_wheels_with_nested_metadata", True, True, {"proof": proof})
        observed = candidate.observe_distribution("setuptools")
        require(observed["version"] == "77.0.3" and len(observed["requires_dist"]) == 51 and
                len(observed["provides_extra"]) == 9 and observed["metadata"] == {
                    "bytes": 6599, "sha256": "54342aa45b0922c745d1da3ede6f1b02a9a453bb95594b25aa5b44c7eb4ba757"},
                "owning_setuptools_metadata")
        preload_events = []
        preload = candidate.record_setuptools_preload(args.output, deadline, preload_events.append)
        preload_row = json.loads((args.output / "SETUPTOOLS_PRELOAD_OBSERVATION.json").read_bytes())
        require(preload_row["modules"] == {} and preload_row["official_sources_verified"] is False and
                preload_row["modules_removed_or_replaced"] is False, "isolated_empty_startup_observation_only")
        record("owning_top_level_metadata_observation", True, True,
               {"observation": observed, "preload_observation": preload, "events": preload_events})
        old = json.loads(args.saved_plan.read_bytes())
        expected = {r["name"]: r["expected"] for r in old["root_checks"]}
        fixed_parser = (*parser[:3], lambda: dict(old["environment"]))
        replay = candidate.requirements_plan(expected, fixed_parser, saved_reader(old["distributions"]), deadline)
        require(replay == {k: v for k, v in old.items() if k != "parser_identity"},
                "all_original_saved_plan_fields_replayed")
        record("original_r6_metadata_failure_reproduced_offline", replay["passed"], False, {"plan": replay})
        base = json.loads((args.source / "BASE_RUNTIME.json").read_bytes())["base_versions"]
        new_expected = candidate.selected_expected_versions(base, wheels)
        require(new_expected == expected and "setuptools" not in new_expected,
                "original_exact_roots_unchanged_provider_setuptools_is_transitive")
        data = copy.deepcopy(old["distributions"]); data["setuptools"] = observed
        repaired = candidate.requirements_plan(new_expected, fixed_parser, saved_reader(data), deadline)
        require((len(repaired["distributions"]), len(repaired["contexts"]), len(repaired["requirements"]),
                 len(repaired["root_checks"])) == (88, 77, 1270, 26), "predeclared_repaired_plan_counts")
        require(not any(r["active"] for r in repaired["requirements"] if r["parent"] == "setuptools"),
                "no_requested_setuptools_extra_dependency")
        record("saved_plan_with_only_official_setuptools_replacement", repaired["passed"], True,
               {"plan": repaired, "scope": "snapshot replay, not future provider health"})
        for name, change, reason in (
                ("old_setuptools_version", "version", "required_dependency"),
                ("missing_active_transitive", "requirement", "required_dependency")):
            bad = copy.deepcopy(data)
            if change == "version":
                bad["setuptools"]["version"] = "77.0.1"
            else:
                bad["setuptools"]["requires_dist"].append("absent-r7-runtime>=1")
            plan = candidate.requirements_plan(new_expected, fixed_parser, saved_reader(bad), deadline)
            require(any(e["reason"] == reason for e in plan["errors"]), "intended_saved_plan_negative")
            record(name, plan["passed"], False, {"plan": plan, "synthetic_override": change})
        root_md = "setuptools-77.0.3.dist-info/METADATA"
        nested_md = "setuptools/_vendor/packaging-24.2.dist-info/METADATA"
        for name, names, error in (
                ("only_nested_metadata", [nested_md], "one_top_level_distribution_METADATA"),
                ("two_top_level_metadata", [root_md, "other-1.dist-info/METADATA"], "one_top_level_distribution_METADATA"),
                ("wrong_owner_name", ["other-77.0.3.dist-info/METADATA"], "top_level_distribution_name"),
                ("wrong_owner_version", ["setuptools-77.0.1.dist-info/METADATA"], "top_level_distribution_version")):
            reject(name, lambda ns=names: official_wheels.top_level_dist_info(ns, "setuptools", "77.0.3", "METADATA"), error)
        raw = args.setuptools_wheel.read_bytes()
        record_name, raw_record = official_wheels.extract_record(raw[-official_wheels.TAIL:], len(raw))
        require(record_name == "setuptools-77.0.3.dist-info/RECORD" and bytes_identity(raw_record) == RECORD,
                "streamed_record_selects_only_owner")
        reference_rows = independent_record(args.setuptools_wheel, raw_record)
        require(official_wheels.parse_record(raw_record) == reference_rows, "candidate_and_independent_record_agree")
        require(sum(n.endswith(".dist-info/METADATA") for n in reference_rows) == 17 and
                sum(n.endswith(".dist-info/RECORD") for n in reference_rows) == 17, "fixed_nested_record_layout")
        record("streamed_owner_and_all_514_record_members", True, True, {"record": RECORD, "rows": reference_rows})
        dist = importlib.metadata.distribution("setuptools")
        def closure():
            # Real distribution() method, with a preverified cache and no network-capable fetch.
            obj = object.__new__(loaded_closure.LoadedClosure)
            obj.deadline, obj.expected_base = deadline, {}
            obj.known, obj.distributions = {}, {}
            obj.wheels = SimpleNamespace(cache={("setuptools", "77.0.3"): {
                "rows": reference_rows, "receipt": {"origin": "fixed_regression_wheel", **SETUPTOOLS}}})
            obj.distribution(dist, fetch=False)
            return obj
        healthy = closure()
        require(len(healthy.known) == healthy.distributions["setuptools"]["verified_record_files"] == 513,
                "entire_setuptools_record_in_loaded_scope")
        record("real_distribution_method_checks_all_vendor_members", True, True,
               {"distribution": healthy.distributions["setuptools"], "known_members": len(healthy.known)})
        for name, member in (("changed_vendored_code", "setuptools/_vendor/packaging/__init__.py"),
                             ("changed_vendored_metadata", nested_md)):
            path = target / member
            original = path.read_bytes()
            try:
                path.write_bytes(original + b"\n")
                reject(name, closure, "official_distribution_member_bytes:" + str(path))
            finally:
                path.write_bytes(original)
                require(identity(path) == reference_rows[member], "fixture_restored_exactly")
        missing = target / "setuptools/_vendor/packaging-24.2.dist-info/RECORD"
        original = missing.read_bytes()
        try:
            missing.unlink()
            try:
                closure()
            except FileNotFoundError as exc:
                require(exc.filename == str(missing), "specific_missing_vendor_record")
                record("missing_vendored_record", False, False, {"type": type(exc).__name__, "path": str(missing)})
            else:
                record("missing_vendored_record", True, False, {})
        finally:
            with missing.open("xb") as f:
                f.write(original)
            require(identity(missing) == reference_rows[str(missing.relative_to(target))], "missing_fixture_restored")
        require(len(rows) == 16 and sum(r["observed_accepted"] for r in rows) == 5, "all_16_predeclared_cases")
        require(not any(n.split(".")[0] in FORBIDDEN for n in sys.modules) and not violations,
                "no_package_runtime_native_or_network")
        require(not any(pycache.rglob("*")), "no_generated_regression_bytecode")
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        result.update(actual_cases=len(rows), actual_accepted=sum(r["observed_accepted"] for r in rows),
                      actual_rejected=sum(not r["observed_accepted"] for r in rows),
                      elapsed_seconds=time.monotonic() - started, violations=violations,
                      forbidden_modules=[n for n in sys.modules if n.split(".")[0] in FORBIDDEN])
        try:
            source_gate(args.source, args.freeze_sha256)
            require(identity(args.saved_plan) == PLAN and identity(args.setuptools_wheel) == SETUPTOOLS and
                    identity(args.parser_wheel) == {"bytes": 140049,
                    "sha256": "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"},
                    "original_regression_inputs_unchanged")
            require(time.monotonic() < deadline and not violations and not result["forbidden_modules"],
                    "regression_return_scope_and_deadline")
        except BaseException as exc:
            result["passed"] = False; result["final_error"] = repr(exc)
        save(args.output / "RESULT.json", result)
        print(json.dumps({k: result[k] for k in ("passed", "actual_cases", "actual_accepted", "actual_rejected")}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
