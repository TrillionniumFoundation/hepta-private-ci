"""Verify retained receipts and identities. No Torch, model, or solver execution."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
checks = []


def read(name):
    return (ROOT / name).read_bytes()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def obj(name):
    return json.loads(read(name))


def payload(name):
    outer = obj(name)
    if outer.get("isError"):
        raise RuntimeError(name + ": MCP reported an error")
    return outer.get("structuredContent") or json.loads(next(x["text"] for x in outer["content"] if x["type"] == "text"))


def check(value, description):
    checks.append(dict(condition=description, passed=bool(value)))
    if not value:
        raise RuntimeError(description)


def main():
    manifest, contract, lock, request = (obj(name) for name in ("INPUT_MANIFEST.json", "CONTRACT.json", "LOCK.json", "evaluation_request.json"))
    check(sha(read("evaluation_request.json")) == manifest["request_file_sha256"], "exact frozen request file")
    check(request["stdin"].encode() == read("stdin_payload.json"), "stdin bytes agree with request")
    check(sha(read("stdin_payload.json")) == manifest["stdin_sha256"], "stdin hash agrees with manifest")
    check(request["args"] == ["-I", "-B", "-c", read("bootstrap.py").decode()], "exact isolated Python argv and bootstrap")
    check(sha(read("bootstrap.py")) == manifest["bootstrap_sha256"], "bootstrap digest")
    check(sha(read("LOCK.json")) == manifest["lock_sha256"], "frozen lock digest")
    check(sha(read("CONTRACT.json")) == manifest["contract_sha256"], "predeclared contract digest")
    for name, identity in lock["files"].items():
        data = read(name)
        check(len(data) == identity["bytes"] and sha(data) == identity["sha256"], "frozen input: " + name)
        check(obj("stdin_payload.json")["files"][name].encode() == data, "submitted input bytes: " + name)
    original = read("vendor/protected_ridge.py")
    check(hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest() == contract["source"]["git_blob_sha1"], "exact official Git blob")
    check(sha(original) == contract["source"]["sha256"] and len(original) == 812, "unmodified 812-byte official source")
    start = payload("evidence/process_start_1.json")
    job = start["job"]
    check(job["id"] == "1a282baf7f1-774e-aa8" and job["host"] == "pocket4", "authoritative original H job and host")
    check(job["request_digest"] == "a42361f65e5fe0e6a8d77ee17013d39f909a62286b110c5d0c485215abe1ae7b", "original H internal request digest")
    for field in ("executable", "args", "cwd", "idempotency_key"):
        check(job[field] == request[field], "H launched exact request field: " + field)
    check(job["launch_state"] == "launched" and not start["reused"], "one initial launch")
    status = payload("evidence/process_status_1.json")
    check(status["job_id"] == job["id"] and status["state"] == "succeeded" and status["exit_code"] == 0, "original job succeeded exit zero")
    check(status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"], "authoritative durable complete terminal publication")
    check(not status["timed_out"] and not status["automatic_retry"], "no timeout or automatic execution retry")
    logs = payload("evidence/process_read_1.json")
    check(logs["job_id"] == job["id"], "original job log identity")
    for stream in ("stdout", "stderr"):
        data = read("recovered/process." + stream)
        log = logs[stream]
        check(data == bytes.fromhex(log["bytes_hex"]) == log["text"].encode(), "exact raw " + stream + " including escape sequences")
        check(log["offset"] == 0 and log["eof"] and log["next_offset"] == len(data) == log["size"], "complete " + stream + " extent")
        check(status["log_bytes"][stream]["stored"] == len(data), "terminal " + stream + " extent agrees")
    stdout = json.loads(read("recovered/process.stdout"))
    check(stdout["result"]["sha256"] == sha(read("recovered/RESULT.json")) and stdout["result"]["bytes"] == len(read("recovered/RESULT.json")), "stdout seals full result bytes")
    recovered = payload("evidence/read_result_files.json")
    for entry in recovered["files"]:
        name = entry["path"].rsplit("/", 1)[1]
        data = read("recovered/" + name)
        check(entry["eof"] and data == entry["text"].encode() and len(data) == entry["size"] and sha(data) == entry["sha256"], "version-bound complete remote file: " + name)
    check(read("LOCK.json") == read("recovered/LOCK.json"), "actual remote lock matches pre-execution lock")
    started = obj("recovered/STARTED.json")
    check(started["idempotency_key"] == request["idempotency_key"] and started["stdin_sha256"] == manifest["stdin_sha256"] and started["lock_sha256"] == manifest["lock_sha256"], "exclusive STARTED record binds frozen request")
    result = obj("recovered/RESULT.json")
    check(result["lock_sha256"] == manifest["lock_sha256"] and result["contract_sha256"] == manifest["contract_sha256"], "actual result binds frozen inputs")
    check(result["status"] == "PASS" and len(result["checks"]) == 89 and all(item["passed"] for item in result["checks"]), "89 recorded execution conditions passed")
    check(result["official_call_count"] == result["official_call_attempts"] == stdout["official_calls"] == contract["number_of_official_calls"] == 8, "exact eight calls and no incomplete extra call")
    check([x["case_id"] for x in result["results"]] == [x["id"] for x in contract["cases"]], "all and only predeclared cases, in frozen order")
    check(len(set(x["group"] for x in result["results"])) == result["number_of_groups"] == 6, "exact six predeclared groups")
    check(result["runtime"]["torch"] == contract["expected_torch_version"] and result["runtime"]["intraop_threads"] == result["runtime"]["interop_threads"] == 1, "actual Torch build and CPU thread count")
    check(result["cost"]["backward_calls"] == result["cost"]["optimizer_steps"] == result["cost"]["model_forwards"] == result["cost"]["api_generation_calls"] == 0, "matrix-primitive scope (recorded counts; source also retained)")
    report = {"schema": "msp-retained-result-verification-v1", "status": "PASS", "scope": "Receipt/hash/static identity verification only; no Torch or numerical solver rerun",
              "job_id": job["id"], "request_digest": job["request_digest"], "result_sha256": sha(read("recovered/RESULT.json")),
              "check_count": len(checks), "checks": checks}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
