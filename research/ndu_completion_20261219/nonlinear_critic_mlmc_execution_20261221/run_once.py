"""One owned stdlib child; real waits and original streams, no scientific retry."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import sysconfig
import time
import traceback

HERE = Path(__file__).resolve().parent
NAMES = ("THEORY_ZH.md", "PROTOCOL.md", "coupled.py", "direct_reference.py", "qualify.py")
BOOTSTRAP = """import runpy,sys
from pathlib import Path
entry=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(entry.parent))
sys.argv=[str(entry),*sys.argv[2:]]
runpy.run_path(str(entry),run_name='__main__')
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Expected regular file: "+str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read(path):
    return json.loads(Path(path).read_bytes())


def dump(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def capture(args):
    sf, ef = args.source/"SOURCE_FREEZE.json", HERE/"SOURCE_FREEZE.json"
    require(identity(sf)["sha256"] == args.freeze_sha256, "Scientific freeze changed")
    require(identity(ef)["sha256"] == args.execution_freeze_sha256, "Execution freeze changed")
    science, outer = read(sf), read(ef)
    sources = {n: identity(args.source/n) for n in NAMES}
    own = {n: identity(HERE/n) for n in ("run_once.py", "PROTOCOL.md")}
    require(Path(__file__).resolve() == HERE/"run_once.py", "Different actual runner entry")
    require(science["schema"] == "hepta.nonlinear-critic-mlmc.freeze.v1"
            and science["sources"] == sources, "Different scientific sources")
    require(outer["schema"] == "hepta.nonlinear-critic-mlmc.execution-freeze.v1"
            and outer["sources"] == own and outer["scientific_freeze"] == identity(sf)
            and outer["wait_seconds"] == 60 and outer["cleanup_wait_seconds"] == 5,
            "Different execution contract")
    runtime = science["runtime"]
    interpreter = Path(sys.executable).resolve()
    require(str(interpreter) == runtime["python"]["resolved"]
            and identity(interpreter) == {k: runtime["python"][k] for k in ("bytes", "sha256")}
            and sys.version == runtime["python"]["version"]
            and sys.implementation.name == runtime["python"]["implementation"]
            and sys.implementation.cache_tag == runtime["python"]["cache_tag"], "Different Python")
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
            and sys.flags.optimize == 0 and runtime["flags"] == ["-I", "-S", "-B"], "Different flags")
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    require(str(stdlib) == runtime["stdlib_root"] and runtime["nonstdlib_modules"] == [],
            "Different stdlib location or declared external module")
    modules = {name: identity(stdlib/name) for name in runtime["stdlib_files"]}
    require(modules == runtime["stdlib_files"], "Probed stdlib file changed")
    for p in args.source.iterdir():
        require(not p.is_dir() and (p.suffix != ".py" or p.name in NAMES), "Unexpected import candidate")
    require(science["execution_contract"]["scientific_child_wait_seconds"] == 60
            and science["execution_contract"]["cleanup_wait_seconds"] == 5
            and science["execution_contract"]["scientific_subprocesses_created"] == 0,
            "Different scientific execution scope")
    receipt_path = Path(args.publication_receipt)
    require(identity(receipt_path)["sha256"] == args.publication_receipt_sha256, "Fixed actual publication receipt")
    receipt = read(receipt_path)
    require(receipt["schema"] == "hepta.nonlinear-critic-mlmc.publication.v1"
            and receipt["publication"] == args.publication
            and receipt["remote_content_and_git_blobs_verified"] is True
            and receipt["science"] == sources and receipt["execution"] == own
            and receipt["scientific_freeze"] == identity(sf)
            and receipt["execution_freeze"] == identity(ef), "Actual published source identities")
    return {"publication_receipt": identity(receipt_path), "science": sources, "scientific_freeze": identity(sf), "execution": own,
            "execution_freeze": identity(ef), "python": identity(interpreter), "stdlib": modules}


def validate_science(root, args, before):
    manifest = read(root / "MANIFEST.json")
    expected = {"RESULT.json", "cases.jsonl", "atoms.jsonl", "checks.jsonl"}
    require(manifest["output_complete"] is True and set(manifest["files"]) == expected
            and {p.name for p in root.iterdir()} == expected | {"MANIFEST.json"},
            "Exact complete scientific output set")
    require({n: identity(root / n) for n in expected} == manifest["files"], "All scientific output bytes")
    result = read(root / "RESULT.json")
    plan = read(args.source / "SOURCE_FREEZE.json")["plan"]
    require(result["passed"] is True and result["plan"] == plan
            and result["publication"] == args.publication
            and result["source_freeze_sha256"] == args.freeze_sha256
            and result["identity_before"] == result["identity_after"] == before["science"],
            "Actual scientific role and unchanged source closure")
    rows = {}
    for kind in ("cases", "atoms", "checks"):
        with (root / (kind + ".jsonl")).open(encoding="utf-8") as stream:
            rows[kind] = [json.loads(line) for line in stream]
    counts = {kind: len(value) for kind, value in rows.items()}
    require(counts == {"cases": 154, "atoms": 1840, "checks": 835} == result["observed_counts"],
            "Complete predeclared record counts")
    cases = {row["case"]: row for row in rows["cases"]}
    require(len(cases) == 154 and Counter(v["kind"] for v in cases.values())
            == {"level": 75, "cap": 75, "counterexample": 4}, "Distinct planned case families")
    atoms = Counter(row["case"] for row in rows["atoms"])
    require(set(atoms) <= set(cases), "All atoms belong to saved cases")
    for key, case in cases.items():
        expected_atoms = 2 if case.get("level") == 0 else (2 ** (case["level"] - 1) + 1) ** 2 if case["kind"] == "level" else 25 if key.endswith("uncoupled_linear_variance") else 0
        require(atoms[key] == expected_atoms, "Exact per-case weighted atom count")
    seen, per_case = set(), Counter()
    for row in rows["checks"]:
        key = row["case"], row["check"]
        require(key not in seen and key[0] in cases and row["passed"] is True, "Distinct passing saved check")
        seen.add(key); per_case[key[0]] += 1
        if row["relation"] == "eq":
            require(json.dumps(row["actual"], sort_keys=True) == json.dumps(row["expected"], sort_keys=True),
                    "Saved equality preserves scalar/boolean types")
        else:
            require(row["relation"] == "le" and type(row["actual"]) is str and type(row["expected"]) is str,
                    "Only declared exact rational inequality")
            require(Fraction(row["actual"]) <= Fraction(row["expected"]), "Saved rational bound holds")
    for key, case in cases.items():
        wanted = 6 if case["kind"] == "level" else 5 if case["kind"] == "cap" else 4 if key.endswith("uncoupled_linear_variance") else 2
        require(per_case[key] == wanted, "Exact per-case check count")
    require(all(plan[k] == counts[k] for k in counts)
            and result["infinite_distribution_executed"] is False, "Finite qualification scope")
    return {"result": identity(root / "RESULT.json"), "manifest": identity(root / "MANIFEST.json"),
            "saved_counts": counts, "saved_records_reparsed_without_scientific_enumeration": True}


def main():
    parser = argparse.ArgumentParser(__doc__)
    for name in ("source", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("freeze-sha256", "execution-freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    require(args.source.is_absolute() and args.output.is_absolute(), "Absolute paths required")
    require(re.fullmatch("[0-9a-f]{40}", args.publication), "Fixed publication required")
    args.source, args.output = args.source.resolve(), args.output.resolve()
    for protected in (args.source, HERE, Path(args.publication_receipt).resolve()):
        require(not args.output.is_relative_to(protected) and not protected.is_relative_to(args.output),
                "Output overlaps protected sources")
    args.output.mkdir(parents=False, exist_ok=False)
    started = time.monotonic()
    record = {"schema": "hepta.nonlinear-critic-mlmc.execution.v1", "publication": args.publication,
              "started_utc": datetime.now(timezone.utc).isoformat(), "passed": False,
              "actual_processes_started": 0, "actual_child_exit": None, "timed_out": False,
              "automatic_retry": False, "events": [], "failures": []}
    child, stdout, stderr = None, None, None
    old_signals = {}

    def event(name, **values):
        record["events"].append({"event": name, "elapsed": time.monotonic()-started, **values})

    def interrupted(signum, frame):
        raise InterruptedError("Outer received signal "+str(signum))

    try:
        record["identity_before"] = capture(args)
        require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "Default SIGCHLD disposition required")
        command = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP,
                   str(args.source/"qualify.py"), "--output", str(args.output/"qualification"),
                   "--freeze-sha256", args.freeze_sha256, "--publication", args.publication]
        record["command"] = command
        dump(args.output/"START.json", record)
        stdout, stderr = (args.output/"stdout.log").open("xb"), (args.output/"stderr.log").open("xb")
        for sig in (signal.SIGTERM, signal.SIGINT):
            old_signals[sig] = signal.signal(sig, interrupted)
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 cwd=args.source, close_fds=True)
        record["actual_processes_started"] = 1
        event("child_created", pid=child.pid)
        try:
            record["actual_child_exit"] = child.wait(timeout=60)
            event("actual_wait_returned", returncode=record["actual_child_exit"], timeout_seconds=60)
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            event("wait_timeout", timeout_seconds=60)
    except BaseException:
        record["failures"].append(traceback.format_exc())
    finally:
        if child is not None and record["actual_child_exit"] is None:
            if child.returncode is None:
                try:
                    child.kill()
                    event("owned_child_kill_sent", pid=child.pid)
                except BaseException:
                    record["failures"].append(traceback.format_exc())
                    event("owned_child_kill_failed", pid=child.pid)
            try:
                record["actual_child_exit"] = child.wait(timeout=5)
                event("actual_cleanup_wait_returned", returncode=record["actual_child_exit"], timeout_seconds=5)
            except BaseException:
                record["failures"].append(traceback.format_exc())
                event("cleanup_incomplete")
        for sig, previous in old_signals.items():
            signal.signal(sig, previous)
        for stream in (stdout, stderr):
            if stream is not None:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                except BaseException:
                    record["failures"].append(traceback.format_exc())
                finally:
                    try:
                        stream.close()
                    except BaseException:
                        record["failures"].append(traceback.format_exc())
    record["owned_child_wait_complete"] = child is not None and record["actual_child_exit"] is not None
    dump(args.output/"CHILD_WAIT.json", {k: record[k] for k in
         ("actual_processes_started", "actual_child_exit", "timed_out", "owned_child_wait_complete", "events", "failures")})
    try:
        record["identity_after"] = capture(args)
        require(record["identity_before"] == record["identity_after"], "Identity changed")
        require(record["actual_child_exit"] == 0 and not record["timed_out"], "Child failed or timed out")
        record["scientific_output"] = validate_science(args.output/"qualification", args, record["identity_before"])
    except BaseException:
        record["failures"].append(traceback.format_exc())
    record["passed"] = record["owned_child_wait_complete"] and "scientific_output" in record and not record["failures"]
    code = 0 if record["passed"] else 1
    record.update(wrapper_return_code=code, wrapper_actual_exit_requires_external_observation=True,
                  elapsed_seconds=time.monotonic()-started, ended_utc=datetime.now(timezone.utc).isoformat())
    dump(args.output/"RESULT.json", record)
    members = {p.relative_to(args.output).as_posix(): identity(p)
               for p in sorted(args.output.rglob("*")) if p.is_file()}
    dump(args.output/"MANIFEST.json", members)
    descriptor = os.open(args.output, os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(json.dumps({"passed": record["passed"], "actual_child_exit": record["actual_child_exit"],
                      "wrapper_return_code": code, "timed_out": record["timed_out"]}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
