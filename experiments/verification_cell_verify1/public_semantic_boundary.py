"""One-attempt DEV execution of the pre-frozen public semantic adversaries."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
try:
    import resource
except ImportError:
    resource = None

from .model_protocol import canonical, file_sha
from .public_semantic_verifier import INT_DOMAIN, STRINGS_DOMAIN, verify


PROTOCOL_SHA = "c654975724b9e13bb07236da2aa4ff1210879bc705fa7c72f6746dd9abf485c6"
CHILD = '''import contextlib,io,json,os,sys,time
q=json.load(sys.stdin);stdout=io.StringIO();scope={"__builtins__":{n:__builtins__.__dict__[n] for n in ("min","max","abs","len","print")}};rows=[];attempts=0;returned=0;definition_error=None
with contextlib.redirect_stdout(stdout):
 try:
  exec(compile(q["source"],"candidate.py","exec"),scope)
  for args in q["inputs"]:
   attempts+=1
   try: rows.append({"value":scope["solve"](*args)});returned+=1
   except Exception as e: rows.append({"error":type(e).__name__})
 except Exception as e: definition_error=type(e).__name__
print(json.dumps({"pid":os.getpid(),"python":sys.version,"outputs":rows,"solve_attempts":attempts,"solve_returns":returned,"definition_error":definition_error,"candidate_stdout":stdout.getvalue(),"cpu_ns_before_serialization":time.process_time_ns()},sort_keys=True,ensure_ascii=True,allow_nan=False))
'''


def admitted(domain, arguments):
    if type(arguments) is not list or len(arguments) != 1:
        return False
    value = arguments[0]
    if domain == INT_DOMAIN:
        return type(value) is int
    return domain == STRINGS_DOMAIN and type(value) is list and all(type(item) is str for item in value)


def reference(row, arguments):
    value, p = arguments[0], row["parameters"]
    if row["family"] == "affine":
        number = p["a"]*value+p["b"]
        return p["lo"] if number < p["lo"] else p["hi"] if number > p["hi"] else number
    prefix = p["prefix"]
    return [text[len(prefix):] if text[:len(prefix)] == prefix else text for text in value]


def _write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(canonical(value)+"\n")
        stream.flush()
        import os
        os.fsync(stream.fileno())


def _child_cpu():
    if resource is None:
        return None
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def run(protocol_path, output):
    if file_sha(protocol_path) != PROTOCOL_SHA:
        raise ValueError("exact pre-implementation DEV protocol required")
    protocol = json.loads(Path(protocol_path).read_text())
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    sources = {name: file_sha(Path(__file__).with_name(name)) for name in
               ("public_semantic_verifier.py", "public_semantic_boundary.py", "test_public_semantic_verifier.py", "model_protocol.py")}
    _write(root/"PLAN.json", dict(protocol_sha256=PROTOCOL_SHA, source_sha256=sources,
                                maximum_processes=12, maximum_solve_invocations=58, timeout_seconds=2))
    began, parent_cpu, records = time.perf_counter_ns(), time.process_time_ns(), []
    for index, row in enumerate(protocol["cases"]):
        if index >= 12 or (time.perf_counter_ns()-began)/1e9 > 60:
            raise RuntimeError("frozen DEV execution budget exhausted")
        if not all(admitted(row["domain"], args) for args in row["inputs"]):
            raise ValueError("exact builtin argument domain required before dispatch")
        verdict = verify(row["public"], row["domain"])
        payload = dict(source=row["public"]["source"], inputs=row["inputs"])
        if json.loads(canonical(payload)) != payload:
            raise ValueError("JSON wire changes the declared input values")
        _write(root/f"{index:02d}-ATTEMPT.json", dict(case_id=row["id"], verdict=verdict,
            inputs=row["inputs"], source=row["public"]["source"], started_unix_ns=time.time_ns()))
        started = time.perf_counter_ns()
        cpu_before = _child_cpu()
        record = dict(case_id=row["id"], verdict=verdict, completed=False,
                      actual_child_created=None, actual_solve_invocations=None)
        try:
            process = subprocess.run([sys.executable, "-I", "-S", "-c", CHILD], input=canonical(payload),
                                     capture_output=True, text=True, timeout=2)
            record.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr,
                          actual_child_created=True, child_process_wall_ns=time.perf_counter_ns()-started)
            if process.returncode == 0:
                child = json.loads(process.stdout)
                expected = [dict(value=reference(row, args)) for args in row["inputs"]]
                errors = [actual != wanted for actual, wanted in zip(child["outputs"], expected)]
                record.update(completed=True, child=child, expected=expected, per_input_error=errors,
                              actual_solve_invocations=child["solve_attempts"],
                              value_shape_complete=len(child["outputs"]) == len(expected),
                              expected_verdict=verdict["status"] == row["expected_verdict"],
                              probe_group_any_error={key: any(errors[i] for i in indexes)
                                for key, indexes in row.get("probe_groups", {}).items()} if len(errors) == len(expected) else {})
        except Exception as error:
            record["error"] = dict(type=type(error).__name__, message=str(error))
            if isinstance(error, subprocess.TimeoutExpired):
                record["actual_child_created"] = True
                for name in ("stdout", "stderr"):
                    value = getattr(error, name)
                    record[name] = value.decode(errors="replace") if isinstance(value, bytes) else value
        finally:
            elapsed = time.perf_counter_ns()-started
            record.setdefault("child_process_wall_ns", elapsed)
            record["execution_and_decode_reference_wall_ns"] = elapsed
            cpu_after = _child_cpu()
            record["whole_child_cpu_ns"] = None if cpu_before is None else round((cpu_after-cpu_before)*1e9)
            records.append(record)
            _write(root/f"{index:02d}-RESULT.json", record)
    passed = all(r["completed"] and r.get("value_shape_complete") and r.get("expected_verdict")
                 and (r["verdict"]["status"] != "CONDITIONAL_VALUE_PROOF" or not any(r["per_input_error"])) for r in records)
    result = dict(schema="hepta.public-semantic-dev-result.v1", status="BOUNDARY_PASS" if passed else "BOUNDARY_FAILURE",
        records=records, process_attempts=len(records), actual_child_processes=len(records) if all(r["actual_child_created"] is True for r in records) else None,
        actual_solve_invocations=sum(r["actual_solve_invocations"] for r in records) if all(r["actual_solve_invocations"] is not None for r in records) else None,
        whole_child_cpu_ns=sum(r["whole_child_cpu_ns"] for r in records) if all(r["whole_child_cpu_ns"] is not None for r in records) else None,
        known_child_cpu_ns_before_serialization=sum(r.get("child", {}).get("cpu_ns_before_serialization", 0) for r in records),
        unknown_child_response_count=sum("child" not in r for r in records),
        parent_cpu_ns_before_summary=time.process_time_ns()-parent_cpu, wall_ns_before_summary=time.perf_counter_ns()-began,
        new_model_forwards=0, new_training_or_calibration_fits=0, scientific_independent_confirmation_samples=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
    _write(root/"RESULT.json", result)
    return {key: result[key] for key in ("status", "actual_child_processes", "actual_solve_invocations", "wall_ns_before_summary")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(canonical(run(args.protocol, args.output)))
