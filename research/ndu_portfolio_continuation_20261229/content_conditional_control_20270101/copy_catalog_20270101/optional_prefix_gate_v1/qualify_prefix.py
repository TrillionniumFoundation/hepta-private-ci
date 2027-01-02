"""One bounded finite qualification; immutable originals, create-only outputs, no retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
BLOCKED = {"subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn",
           "os.exec", "sqlite3.connect", "ctypes.dlopen"}
GUARD = dict(forbidden_attempts=0)
class QualificationDeadline(BaseException):
    pass

def timeout(signum, frame):
    raise QualificationDeadline("fixed sixty-second qualification deadline")

def audit(event, args):
    if event in BLOCKED or event.startswith("socket."):
        GUARD["forbidden_attempts"] += 1
        raise RuntimeError("forbidden qualification side effect: "+event)

class NoNumericalImports:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"torch", "numpy", "scipy", "sympy"}:
            GUARD["forbidden_attempts"] += 1
            raise ImportError("external numerical/model backend forbidden")
        return None

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("utf-8")

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def read_regular(path, cap):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular frozen file")
    before = path.stat()
    if not 0 < before.st_size <= cap:
        raise ValueError("file byte cap")
    with path.open("rb") as stream:
        raw = stream.read(cap+1)
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if len(raw) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in fields):
        raise ValueError("file changed during bounded read")
    return raw

def snapshot(root, rows, maximum):
    if type(rows) is not list or not 1 <= len(rows) <= maximum:
        raise ValueError("frozen source row count")
    result, seen = [], set()
    for row in rows:
        name = row["path"] if "path" in row else row["relative_path"]
        rel = PurePosixPath(name)
        if rel.is_absolute() or ".." in rel.parts or name in seen:
            raise ValueError("distinct relative source member")
        seen.add(name)
        path = root/name
        if root not in path.resolve().parents:
            raise ValueError("source member escapes the fixed root")
        raw = read_regular(path, 262144)
        found = identity(raw)
        if found != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("frozen source member identity mismatch: "+name)
        result.append(dict(path=name, **found))
    return result

def write_new(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                     allow_nan=False).encode("utf-8")+b"\n"
    if len(raw) > 4194304:
        raise ValueError("fixed result byte cap")
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def counters():
    out = {}
    for key, module in (("cases", "prefix_cases"), ("cover", "prefix_cover"),
                        ("bounds", "prefix_bounds"), ("identity", "prefix_identity"),
                        ("graph", "prefix_graph")):
        current = sys.modules.get(module)
        out[key] = dict(current.WORK) if current is not None else None
    return out

def main():
    began = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis-root", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    event_path = args.output/"EVENTS.jsonl"
    event_path.touch(exist_ok=False)
    events = 0
    def emit(value):
        nonlocal events
        raw = canonical(dict(sequence=events, **value))+b"\n"
        if len(raw) > 131072 or event_path.stat().st_size+len(raw) > 4194304 or events >= 24:
            raise ValueError("fixed event bounds")
        with event_path.open("ab") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        events += 1
    signal.signal(signal.SIGALRM, timeout); signal.alarm(60)
    result = dict(schema="hepta.copy5-prefix-qualification.v1", status="FAILED",
                  science_reexecution=False, native_invocations=0, neural_calls=0,
                  inverse_solves=0, owner_instances=0, candidate_execution_attempts=1)
    before = after = None
    error = None
    original_rows = new_rows = None
    try:
        freeze_raw = read_regular(HERE/"SOURCE_FREEZE.json", 131072)
        if identity(freeze_raw)["sha256"] != args.freeze_sha256:
            raise ValueError("requested exact new source freeze")
        freeze = json.loads(freeze_raw)
        new_rows = freeze["files"]
        new_before = snapshot(HERE, new_rows, 16)
        basis = json.loads(read_regular(HERE/"BASIS.json", 131072))
        old_raw = read_regular(HERE/"ORIGINAL_SOURCE_FREEZE.json", 65536)
        if identity(old_raw) != basis["original_source_freeze"]:
            raise ValueError("exact original source-freeze bytes")
        original_rows = json.loads(old_raw)["files"]
        if len(original_rows) != 165 or sum(x["bytes"] for x in original_rows) != 1200597:
            raise ValueError("complete original source inventory")
        repo = args.basis_root.resolve()
        old_before = snapshot(repo, original_rows, 165)
        input_raw = read_regular(args.input, 65536)
        if identity(input_raw) != basis["committed_input"]:
            raise ValueError("exact original committed decision input bytes")
        before = dict(new_source=new_before, original_source=old_before,
                      input=identity(input_raw), freeze=identity(freeze_raw))
        write_new(args.output/"IDENTITY_BEFORE.json", before)
        sys.addaudithook(audit)
        sys.meta_path.insert(0, NoNumericalImports())
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(args.output/"unused-bytecode-cache")
        sys.path.insert(0, str(repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"))
        sys.path.insert(0, str(HERE))
        from prefix_cases import run_cases, EXPECTED_WORK
        cases = run_cases(json.loads(input_raw), freeze["runtime_generation"], emit)
        work = counters()
        for group, expected in EXPECTED_WORK.items():
            for field, value in expected.items():
                if work[group][field] != value:
                    raise ValueError("predeclared work differs: "+group+"."+field)
        runtime_bytes = sum(row["bytes"] for row in new_rows if row["path"] in freeze["runtime_files"])
        if work["identity"]["source_bytes_read"] != 13*runtime_bytes:
            raise ValueError("complete actual runtime identity-read bytes")
        if GUARD["forbidden_attempts"] != 0:
            raise ValueError("forbidden operation was attempted")
        result.update(status="PASSED", cases=cases, expected_work=EXPECTED_WORK, work=work,
                      scope="finite optional rational prefix proof and graph encoding only",
                      all_runtime_and_storage_authority="DENY_ALL",
                      actual_native_work_for_singleton=None, actual_full_setup_ndu_value=None,
                      proof_host_cost_is_not_priced_by_original_tariff=True)
    except BaseException as exc:
        error = exc
        result["failure"] = dict(type=type(exc).__name__, message=str(exc))
        result["work"] = counters()
        traceback.print_exc()
        try:
            emit(dict(name="qualification_failure", failure=result["failure"], work=result["work"]))
        except BaseException:
            pass
    finally:
        signal.alarm(0)
        try:
            if original_rows is not None and new_rows is not None:
                after = dict(new_source=snapshot(HERE, new_rows, 16),
                             original_source=snapshot(args.basis_root.resolve(), original_rows, 165),
                             input=identity(read_regular(args.input, 65536)),
                             freeze=identity(read_regular(HERE/"SOURCE_FREEZE.json", 131072)))
                write_new(args.output/"IDENTITY_AFTER.json", after)
            same = before is not None and before == after
            result["identities_unchanged"] = same
            if not same:
                result["status"] = "FAILED"
        except BaseException as exc:
            result["identity_failure"] = dict(type=type(exc).__name__, message=str(exc))
            result["status"] = "FAILED"
        result.update(elapsed_seconds=time.monotonic()-began, events=events,
            guards=dict(GUARD), python=sys.version, input_path_is_not_published=True,
            candidate_imports_ignore_preexisting_source_bytecode=True,
            model_or_native_work_inferred_from_graph_size=False)
        write_new(args.output/"RESULT.json", result)
    print(json.dumps(dict(status=result["status"], events=events,
                          work=result.get("work"), elapsed_seconds=result["elapsed_seconds"]),
                     sort_keys=True, allow_nan=False), flush=True)
    if error is not None or result["status"] != "PASSED":
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
