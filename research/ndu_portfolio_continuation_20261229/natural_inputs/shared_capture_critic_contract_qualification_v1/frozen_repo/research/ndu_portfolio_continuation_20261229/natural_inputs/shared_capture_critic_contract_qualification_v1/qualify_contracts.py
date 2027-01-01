"""One bounded metadata qualification; execution requires separate approval."""
import argparse
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

PACKAGE = "shared_capture_critic_contract_qualification_v1"
NATURAL = Path("research/ndu_portfolio_continuation_20261229/natural_inputs")
CORE_SHA = "95ad727b84bc586c01f09a036755ddae8ab3e62a325a417aa2d0bdac3e44dcd2"
FORBIDDEN = ("torch", "numpy", "scipy", "ctypes", "subprocess")
CAP = 1_048_576


def configure():
    if sys.flags.isolated != 1 or sys.flags.no_site != 1 or not sys.dont_write_bytecode:
        raise ValueError("fresh isolated Python -I -S -B required")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError("available CPU affinity")
    os.sched_setaffinity(0, {allowed[0]})
    cap = 128*1024*1024
    _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if hard != resource.RLIM_INFINITY and hard < cap:
        raise ValueError("incompatible address-space hard limit")
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAP, CAP))
    def expired(_signum, _frame):
        raise TimeoutError("fixed ten-second qualification deadline")
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 10.0)
    actual = dict(affinity=sorted(os.sched_getaffinity(0)),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        file_size=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        scientific_deadline_seconds=10, whole_tree_cgroup_observed_by_this_entry=False,
        pid=os.getpid(), python=sys.version, clock_started=time.monotonic())
    if len(actual["affinity"]) != 1 or actual["address_space"] != [cap, cap]:
        raise ValueError("actual qualification limits")
    return actual


def bootstrap(path, expected_sha, expected_bytes=None):
    import hashlib
    import re
    if type(expected_sha) is not str or re.fullmatch(r"[0-9a-f]{64}", expected_sha) is None:
        raise ValueError("exact input SHA256")
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > CAP:
        raise ValueError("bounded regular metadata/source file")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("input SHA256 mismatch")
    if expected_bytes is not None and len(raw) != expected_bytes:
        raise ValueError("input byte count mismatch")
    return raw


def source_before(repo, freeze, core):
    if (freeze.get("schema") != "hepta.critic-metadata-qualification-source.v1"
            or freeze.get("inherited_core_freeze_sha256") != CORE_SHA
            or len(freeze["sources"]) != 21 or len(core["files"]) != 13):
        raise ValueError("fixed 13 inherited plus 8 new sources")
    rows = freeze["sources"]
    relative = [r["canonical_path"] for r in rows]
    if len(set(relative)) != len(relative):
        raise ValueError("unique canonical source paths")
    by_path = {r["canonical_path"]: r for r in rows}
    for inherited in core["files"]:
        row = by_path[inherited["relative_path"]]
        if (row["bytes"], row["sha256"]) != (inherited["bytes"], inherited["sha256"]):
            raise ValueError("inherited core must remain byte exact")
    result = []
    for row in rows:
        relative = Path(row["canonical_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("repo-relative source path")
        path = repo/relative
        if not path.resolve().is_relative_to(repo):
            raise ValueError("source escapes supplied repo")
        bootstrap(path, row["sha256"], row["bytes"])
        result.append(dict(path=str(path.resolve()), bytes=row["bytes"], sha256=row["sha256"]))
    return result


def imported_origins(source_rows):
    allowed = {row["path"] for row in source_rows}
    result = {}
    for name, module in tuple(sys.modules.items()):
        if name.startswith("shared_capture_"):
            path = getattr(module, "__file__", None)
            if path is None or str(Path(path).resolve()) not in allowed:
                raise ValueError("loaded module is outside the frozen source namespace")
            result[name] = str(Path(path).resolve())
    if any(name.split(".")[0] in FORBIDDEN for name in sys.modules):
        raise ValueError("neural/native/process module imported by metadata qualification")
    return result


def save_preflight_failure(output, report):
    raw = (json.dumps(report, sort_keys=True, indent=2, ensure_ascii=True,
                      allow_nan=False)+"\n").encode("ascii")
    if len(raw) > CAP:
        raise ValueError("bounded preflight failure report")
    with (output/"QUALIFICATION.json").open("wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short preflight report write")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "source-freeze", "freeze-sha256", "core-freeze",
                 "bank", "input-locations", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    repo = Path(args.repo).resolve()
    report = dict(schema="hepta.critic-metadata-qualification.v1", passed=False,
        expected_positive=8, expected_negative=44, authority="DENY_ALL",
        status="preflight", active_case=None, case_results=[], retention_errors=[],
        execution_scope="metadata function qualification; no real owner admission, fitting or model work",
        model_calls=0, native_calls=0, numerical_roots=0, training_updates=0)
    io = None
    primary = None
    source_rows, inputs_before, resources = [], [], {}
    started = time.monotonic()
    try:
        resources = configure()
        freeze_raw = bootstrap(args.source_freeze, args.freeze_sha256)
        core_raw = bootstrap(args.core_freeze, CORE_SHA, 8439)
        freeze, core = json.loads(freeze_raw), json.loads(core_raw)
        source_rows = source_before(repo, freeze, core)
        entry = repo/NATURAL/PACKAGE/"qualify_contracts.py"
        if Path(__file__).resolve() != entry.resolve():
            raise ValueError("entry must be the frozen canonical source")
        sys.path.insert(0, str(repo/NATURAL))
        io = importlib.import_module(PACKAGE+".qualification_io")
        io.save_json(output, "RESOURCES.json", resources)
        bank_raw = io.read_pinned(args.bank, io.BANK_SHA, 35193)
        locations_raw = io.read_pinned(args.input_locations, io.LOCATIONS_SHA, 14784)
        inputs_before = [io.identity(path) for path in
            (args.source_freeze, args.core_freeze, args.bank, args.input_locations)]
        io.save_json(output, "IDENTITIES.json", dict(sources_before=source_rows,
            inputs_before=inputs_before, sources_after=None, inputs_after=None))
        fixtures = importlib.import_module(PACKAGE+".qualification_fixtures")
        evidence = importlib.import_module(PACKAGE+".qualification_evidence")
        positives = importlib.import_module(PACKAGE+".qualification_positive")
        negatives = importlib.import_module(PACKAGE+".qualification_negative")
        report["loaded_modules_before"] = imported_origins(source_rows)
        old = fixtures.original_fixture(bank_raw, json.loads(locations_raw))
        report["original_fixture"] = fixtures.serial(old)
        report["bank_input_scope"] = "original 21-row calibration metadata; no tensor or future raw input is opened"
        report["synthetic_scope"] = "new generations, weights, training receipts and owner anchors are METADATA_FIXTURE"
        report["external_receipt_truth_verified"] = False
        def observe():
            return dict(fixture_sha256=fixtures.sha(fixtures.canonical(fixtures.serial(old))),
                original_bank_sha256=fixtures.sha(old.raw),
                unexpected_modules=sorted(name for name in sys.modules
                    if name.split(".")[0] in FORBIDDEN))
        journal = evidence.Journal(output, report, observe)
        report["status"] = "running_fixed_52"
        io.save_json(output, "QUALIFICATION.json", report)
        positives.run_positive(journal, old)
        negatives.run_negative(journal, old)
        expected_ids = ["P%02d" % i for i in range(1, 9)] + ["N%02d" % i for i in range(1, 45)]
        report["fixed_ids_in_order"] = [r["id"] for r in journal.rows] == expected_ids
        report["positive_count"] = sum(r["kind"] == "positive" for r in journal.rows)
        report["negative_count"] = sum(r["kind"] == "negative" for r in journal.rows)
        report["all_cases_passed"] = all(r["passed"] for r in journal.rows)
        report["passed"] = (report["fixed_ids_in_order"] and report["positive_count"] == 8
            and report["negative_count"] == 44 and report["all_cases_passed"])
        report["loaded_modules_after"] = imported_origins(source_rows)
        report["status"] = "complete" if report["passed"] else "failed_cases"
    except BaseException as error:
        primary = error
        report["passed"] = False
        report["status"] = "failed"
        report["primary_failure"] = dict(type=type(error).__name__, message=str(error),
            traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report["entry_elapsed_seconds"] = time.monotonic()-started
        def retain(label, function):
            try:
                function()
            except BaseException as error:
                report["passed"] = False
                report["retention_errors"].append(dict(label=label, type=type(error).__name__,
                    message=str(error), traceback="".join(traceback.format_exception(
                        type(error), error, error.__traceback__))))
        if io is not None:
            def identities_after():
                after_sources = [io.identity(row["path"]) for row in source_rows]
                after_inputs = [io.identity(row["path"]) for row in inputs_before]
                report["sources_unchanged"] = bool(source_rows) and source_rows == after_sources
                report["inputs_unchanged"] = bool(inputs_before) and inputs_before == after_inputs
                report["passed"] = (report["passed"] and report["sources_unchanged"]
                                    and report["inputs_unchanged"])
                io.save_json(output, "IDENTITIES.json", dict(sources_before=source_rows,
                    sources_after=after_sources, inputs_before=inputs_before, inputs_after=after_inputs))
            retain("identity reread", identities_after)
            resources["entry_elapsed_seconds"] = report["entry_elapsed_seconds"]
            resources["timing_scope"] = "source checks and all cases; final identity/output writes excluded"
            retain("resource readout", lambda: io.save_json(output, "RESOURCES.json", resources))
            retain("final qualification", lambda: io.save_json(output, "QUALIFICATION.json", report))
        else:
            report["resource_readback"] = resources
            retain("preflight failure", lambda: save_preflight_failure(output, report))
        print(json.dumps(dict(passed=report["passed"], status=report["status"],
            primary_failure=report.get("primary_failure"),
            retention_errors=report["retention_errors"]), ensure_ascii=True), file=sys.stderr)
    return 0 if report["passed"] and primary is None and not report["retention_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
