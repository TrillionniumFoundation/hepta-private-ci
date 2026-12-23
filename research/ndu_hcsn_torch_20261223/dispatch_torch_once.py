"""Single bounded plan/execute transition for the root-authorized Torch request.

Preserve native responses and the installed ownership guard. No automatic retry,
runtime takeover, release, collection, source change or scientific analysis.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

PAYLOAD_SHA = "498d02449ea38b8e1b4c8ff87fefb7119cfdccffc5f8263570065b255072dec7"
PAYLOAD_BYTES = 101853
REQUEST = "hcsn-torch-qualification-54bd-498d0244-v2"
PROFILE = "public-ml-600s-work1g-art32m-v1"
CONTRACT = dict(schema="hepta-colab-resource-v2", name=PROFILE,
    sha256="ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc",
    limits=dict(max_artifact_bytes=33554432, max_output_bytes=8388608,
                max_wall_seconds=600, max_work_file_bytes=1073741824))
ARTIFACTS = sorted(("torch_qualification_results.zip", "execution_status.json",
                    "runner_stdout.txt", "runner_stderr.txt"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular non-symlink source")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    temporary = path.with_suffix(path.suffix+".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def invoke(cli, argv, root, name, timeout):
    save(root/(name+"_argv.private.json"), dict(executable=str(cli), args=argv))
    started = time.perf_counter()
    with (root/(name+".stdout.original.json")).open("xb") as out:
        with (root/(name+".stderr.original.txt")).open("xb") as err:
            result = subprocess.run([str(cli), *argv], stdout=out, stderr=err,
                                    timeout=timeout, check=False)
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    raw = (root/(name+".stdout.original.json")).read_bytes()
    require(len(raw) <= 1024**2, "Bounded native control response")
    return result.returncode, json.loads(raw), time.perf_counter()-started


def check_plan(plan, account):
    require(plan.get("ok") is True, "Plan is not accepted")
    value = plan["result"]
    require(value["request_id"] == REQUEST and value["state"] == "PLANNED"
            and value["provider"] == "colab" and value["account"] == account,
            "Exact planned request/account/provider")
    intent = value["intent"]
    require(intent["source_sha256"] == PAYLOAD_SHA and intent["timeout"] == 600
            and intent["accelerator"] == "cpu" and intent["artifacts"] == ARTIFACTS
            and intent["colab_resource_profile"] == PROFILE
            and intent["colab_resource_contract"] == CONTRACT,
            "Exact source, four outputs and installed profile contract")
    candidates = value["evaluation"]["candidates"]
    require(len(candidates) == 1, "Explicit single account readiness")
    c = candidates[0]
    require(c["account"] == account and c["authenticated"] is True
            and c["ready"] is True and c["active_runtime_count"] == 0
            and c["profile_binding_ready"] is True
            and not c["blockers"] and not c["allocation_blockers"],
            "Fresh idle authenticated account required")
    require(identity(Path(value["source"])) == dict(bytes=PAYLOAD_BYTES, sha256=PAYLOAD_SHA),
            "Exact router snapshot bytes")
    return value


def run(args):
    require(args.source.is_absolute() and args.cli.is_absolute()
            and args.output.is_absolute(), "Explicit absolute owned paths")
    require(not args.output.exists(), "New controller output directory")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    path = args.output/"CONTROLLER_RECEIPT.private.json"
    receipt = dict(schema="hepta.ndu.torch-once-dispatch-controller.v1",
        created_utc=now(), request_id=REQUEST, phase="source_validation",
        payload=dict(bytes=PAYLOAD_BYTES, sha256=PAYLOAD_SHA),
        source_public_commit="cdef575543c1cf43e2350836e6092f7094de58e7",
        freeze_sha256="88f79521dc87c75af2bbec39640432de91b635cb49b939320d75a5a18a8ffc5e",
        plan_invocations=0, execute_invocations=0, automatic_retry=False,
        ownership_override=False, collect_or_release_attempted=False)
    save(path, receipt)
    try:
        require(identity(args.source) == receipt["payload"], "Exact staged published payload")
        argv = ["plan", "--request-id", REQUEST, "--provider", "colab",
            "--account", args.account, "--accelerator", "cpu", "--timeout", "600",
            "--source", str(args.source), "--colab-resource-profile", PROFILE, "--json"]
        for name in ARTIFACTS:
            argv += ["--artifact", name]
        receipt.update(phase="plan_requested", plan_invocations=1)
        save(path, receipt)
        code, plan, seconds = invoke(args.cli, argv, args.output, "plan", 180)
        receipt.update(plan_exit_code=code, plan_wall_seconds=seconds)
        if code != 0 or plan.get("ok") is not True:
            receipt.update(phase="plan_not_accepted_no_execute", native_plan_error=plan.get("error"))
        else:
            value = check_plan(plan, args.account)
            receipt.update(phase="plan_verified_execution_requested", execute_invocations=1,
                provider_request_id=value["provider_request_id"], plan_verified_utc=now())
            save(path, receipt)
            code, result, seconds = invoke(args.cli,
                ["execute", "--request-id", REQUEST], args.output, "execute", 1200)
            receipt.update(phase="execute_returned", execute_exit_code=code,
                           execute_wall_seconds=seconds, native_execute_ok=result.get("ok"))
            native = result.get("result", {})
            receipt.update(native_state=native.get("state"), native_outcome=native.get("outcome"),
                adapter_job_id=native.get("adapter_job_id"),
                scientific_submit_attempts=native.get("receipts", {}).get("run", {}).get("submit_attempts"))
            if native.get("outcome", {}).get("provider_terminal_state") == "not_dispatched":
                receipt["scientific_submit_attempts"] = 0
    except Exception as error:
        receipt.update(phase="control_error_preserve_same_request_no_retry",
            error_type=type(error).__name__, error=str(error),
            unknown_remote_state_requires_same_request_inspection=True)
    receipt["ended_utc"] = now()
    save(path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "cli", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--account", required=True)
    result = run(parser.parse_args())
    print(json.dumps({key: result.get(key) for key in
        ("schema", "request_id", "phase", "plan_invocations", "execute_invocations",
         "provider_request_id", "native_state", "native_outcome", "adapter_job_id",
         "scientific_submit_attempts", "error_type")}, sort_keys=True))
    return 0 if result.get("native_state") == "REMOTE_TERMINAL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
