"""One read-only recovery and posthoc inspection of the original teacher ZIP."""
import time
START = time.monotonic()
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import stat
import sys
import types
import urllib.error
import urllib.parse
import urllib.request

BASE = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review"
PREFIX = BASE + "/actions_readonly_20261217"
SELF = PREFIX + "/read_original_teacher_artifact.py"
MANIFEST = PREFIX + "/RUN_TEACHER_ARTIFACT_REVIEW_20261217.json"
PROTOCOL = PREFIX + "/PROTOCOL_ZH.md"
WORKFLOW = ".github/workflows/ndu-teacher-artifact-review.yml"
PHASE = PREFIX + "/frozen_phase.py"
READER = BASE + "/verify_policy_round_artifact.py"
IO = BASE + "/policy_artifact_io.py"
NUMERIC = BASE + "/policy_artifact_numeric.py"
READER_PROTOCOL = BASE + "/POSTHOC_REVIEW_PROTOCOL_ZH.md"
PHASE_BLOB = "b6e6ffa8e1fad77d9f23b217582d38409198567e"
READER_PINS = {
    "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/verify_policy_round_artifact.py": {
        "bytes": 28543,
        "sha256": "dc3bb454880a887ea43d7bf49d2bfa8a5a072a2c91d81e485cbe7d97bed7051e",
        "git_blob": "9879f77dcbedb3422856765d330df47115811159"
    },
    "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/policy_artifact_io.py": {
        "bytes": 11491,
        "sha256": "f747ecf4230c4dee11a8ee91df3c2db8f0b5e3b838d1f5eac908ddd0f7819148",
        "git_blob": "7fb18ef98bdff95cc589e908c136f1c52496a390"
    },
    "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/policy_artifact_numeric.py": {
        "bytes": 9554,
        "sha256": "ef17abb39de7edc75e5c9a488382f453a0f944e01f93840651ce74ad7dd838fa",
        "git_blob": "6d777e159841b9b33575dcd06ec3bb1a7b3db480"
    },
    "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/POSTHOC_REVIEW_PROTOCOL_ZH.md": {
        "bytes": 6571,
        "sha256": "750008023e9185048f8e2a88f15e25adbd83da61a1b9bc62f73fb897302d5734",
        "git_blob": "0cc7f042cb7976e923fe5b3adf057329bef46863"
    }
}
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
EXPECTED = {"artifact_id": 17166970556, "run_id": 50148127313, "job_id": 154638181071,
            "run_attempt": 1, "artifact_name": "ndu-policy-only-teacher-50148127313-1",
            "archive_bytes": 950629,
            "archive_sha256": "4364a898bd901874fcf77c94ce4043328ed8a84369b6cd4bfcc8ea497faf7059",
            "source_commit": "75efa615069a17bffe373022acec822e7348e7e3"}
API = "https://api.github.com/repos/" + REPOSITORY + "/actions/"
MIB = 1024**2
WALL, FINAL_RESERVE, OUTPUT_CAP = 180.0, 5.0, 16*MIB
SOURCE_CAP, JSON_CAP, LOG_CAP = MIB, 2*MIB, 256*1024


class Rejected(Exception):
    pass


def need(value, code):
    if not value:
        raise Rejected(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def real(word):
        value = float(word)
        need(math.isfinite(value), "NONFINITE_JSON")
        return value
    def constant(word):
        raise Rejected("NONSTANDARD_JSON_CONSTANT")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=real, parse_constant=constant)


def check_time(deadline):
    need(time.monotonic() <= deadline, "WHOLE_PHASE_DEADLINE")


def read(path, cap=SOURCE_CAP):
    need(path.resolve(strict=True) == path and not path.is_symlink(), "CANONICAL_FILE")
    info = path.stat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= cap, "FILE_DOMAIN")
    raw = path.read_bytes()
    need(len(raw) == info.st_size, "FILE_SIZE_CHANGED")
    return raw


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def publish(path, value, replacement=False):
    raw = (json.dumps(value, indent=2, allow_nan=False)+"\n").encode()
    need(len(raw) <= JSON_CAP, "JSON_CAP")
    if not replacement:
        save(path, raw)
    else:
        need(value.get("passed") is False, "FAILURE_ONLY_RECEIPT_REPLACEMENT")
        temporary = path.with_name(path.name+".failure.tmp")
        save(temporary, raw)
        os.replace(str(temporary), str(path))
    return identity(raw)


def safe_error(error):
    return {"type": type(error).__name__,
            "code": str(error) if isinstance(error, Rejected) else "EXTERNAL_OR_IO_EXCEPTION",
            "http_status": error.code if isinstance(error, urllib.error.HTTPError) else None,
            "errno": getattr(error, "errno", None)}


def limits():
    need(sys.platform.startswith("linux") and platform.python_version() == "3.12.16"
         and sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.dont_write_bytecode,
         "FROZEN_INTERPRETER")
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "NO_ALLOWED_CPU")
    os.sched_setaffinity(0, {min(allowed)})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    need(nice <= 15, "NICE_ALREADY_ABOVE_PROFILE")
    os.nice(15-nice)
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB, 768*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    result = {"affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
              "as": list(resource.getrlimit(resource.RLIMIT_AS)),
              "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
              "core": list(resource.getrlimit(resource.RLIMIT_CORE)), "python": sys.version,
              "isolated": sys.flags.isolated, "optimize": sys.flags.optimize,
              "dont_write_bytecode": sys.dont_write_bytecode,
              "limits_are_per_process_not_cgroup": True}
    need(len(result["affinity"]) == 1 and result["nice"] == 15 and result["as"] == [768*MIB]*2
         and result["cpu"] == [90,91] and result["core"] == [0,0], "LIMITS_NOT_OBSERVED")
    return result


def sources(repository, destination=None):
    raw = read(repository/MANIFEST)
    manifest = decode(raw)
    expected = {SELF, PHASE, PROTOCOL, WORKFLOW, READER, IO, NUMERIC, READER_PROTOCOL}
    need(manifest["schema"] == "hepta.teacher-posthoc-actions.frozen-run.v1"
         and manifest["original_artifact"] == EXPECTED and set(manifest["files"]) == expected
         and manifest["source_count"] == 8, "FROZEN_SOURCE_CLOSURE")
    records, payloads = {}, {}
    for name, pin in manifest["files"].items():
        need(PurePosixPath(name).as_posix() == name and not name.startswith("/")
             and ".." not in PurePosixPath(name).parts, "SOURCE_NAME")
        data = read(repository/name)
        records[name], payloads[name] = identity(data), data
        need(records[name] == pin, "SOURCE_IDENTITY")
        if destination is not None:
            target = destination/name
            target.parent.mkdir(parents=True, exist_ok=True)
            save(target, data)
    need(sum(x["bytes"] for x in records.values()) == manifest["source_payload_bytes"] <= SOURCE_CAP,
         "SOURCE_AGGREGATE")
    need(all(records[path] == pin for path,pin in READER_PINS.items())
         and records[PHASE]["git_blob"] == PHASE_BLOB, "FROZEN_READER_PHASE")
    if destination is not None:
        target = destination/MANIFEST
        target.parent.mkdir(parents=True, exist_ok=True)
        save(target, raw)
    return records, payloads, identity(raw)


def endpoint(url):
    parts = urllib.parse.urlsplit(url)
    need(parts.scheme == "https" and parts.hostname and parts.username is None
         and parts.password is None and parts.port in (None,443) and not parts.fragment, "HTTPS_ENDPOINT")
    return parts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        self.hops = 0
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        endpoint(newurl)
        self.hops += 1
        need(self.hops <= 5, "ARCHIVE_REDIRECT_CAP")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def api(suffix, token, deadline, redirect=False):
    need(suffix in ("artifacts/17166970556", "artifacts/17166970556/zip",
                    "runs/50148127313", "jobs/154638181071"), "FIXED_API_RESOURCE")
    check_time(deadline)
    request = urllib.request.Request(API+suffix, headers={"Authorization": "Bearer "+token,
        "Accept":"application/vnd.github+json", "Accept-Encoding":"identity",
        "X-GitHub-Api-Version":"2026-03-10", "User-Agent":"Hepta-teacher-posthoc/1"})
    opener = urllib.request.build_opener(NoRedirect())
    try:
        reply = opener.open(request, timeout=min(10.0,max(0.001,deadline-time.monotonic())))
    except urllib.error.HTTPError as error:
        try:
            if redirect and error.code == 302:
                location = error.headers.get("Location")
                endpoint(location)
                check_time(deadline)
                return location
        finally:
            error.close()
        raise
    with reply:
        need(not redirect and reply.status == 200
             and reply.headers.get("Content-Encoding","identity") == "identity", "API_RESPONSE")
        raw = reply.read(128*1024+1)
        need(len(raw) <= 128*1024, "API_METADATA_CAP")
    check_time(deadline)
    return raw


def metadata(out, token, deadline):
    values = {}
    for name, suffix in (("artifact","artifacts/17166970556"),
                         ("run","runs/50148127313"), ("job","jobs/154638181071")):
        raw = api(suffix, token, deadline)
        save(out/("api_"+name+".json"), raw)
        values[name] = decode(raw)
    a, r, j = values["artifact"], values["run"], values["job"]
    need(a["id"] == EXPECTED["artifact_id"] and a["name"] == EXPECTED["artifact_name"]
         and a["size_in_bytes"] == EXPECTED["archive_bytes"] and a["expired"] is False
         and a["digest"] == "sha256:"+EXPECTED["archive_sha256"]
         and a["workflow_run"]["id"] == EXPECTED["run_id"]
         and a["workflow_run"]["head_sha"] == EXPECTED["source_commit"], "ARTIFACT_API_IDENTITY")
    need(r["id"] == EXPECTED["run_id"] and r["run_attempt"] == 1 and r["status"] == "completed"
         and r["head_sha"] == EXPECTED["source_commit"] and r["event"] == "push"
         and r["repository"]["full_name"] == REPOSITORY, "ORIGINAL_RUN_API_IDENTITY")
    need(j["id"] == EXPECTED["job_id"] and j["run_id"] == EXPECTED["run_id"]
         and j["run_attempt"] == 1 and j["head_sha"] == EXPECTED["source_commit"]
         and j["status"] == "completed", "ORIGINAL_JOB_API_IDENTITY")
    return {"run_conclusion_reported":r["conclusion"], "job_conclusion_reported":j["conclusion"]}


def download(url, out, deadline):
    endpoint(url)
    redirect = HTTPSRedirect()
    # This fresh opener and Request have no Authorization or account cookie.
    opener = urllib.request.build_opener(redirect)
    request = urllib.request.Request(url, headers={"Accept-Encoding":"identity","User-Agent":"Hepta-teacher-posthoc/1"})
    path, total = out/"original.zip.part", 0
    sha = hashlib.sha256()
    with opener.open(request, timeout=min(10.0,max(0.001,deadline-time.monotonic()))) as reply:
        endpoint(reply.geturl())
        need(reply.status == 200 and reply.headers.get("Content-Encoding","identity") == "identity",
             "ARCHIVE_RESPONSE")
        with path.open("xb") as stream:
            while True:
                check_time(deadline)
                block = reply.read(65536)
                if not block:
                    break
                total += len(block)
                need(total <= EXPECTED["archive_bytes"], "ARCHIVE_EXCEEDS_EXACT_BYTES")
                sha.update(block)
                stream.write(block)
            stream.flush()
            os.fsync(stream.fileno())
    need(total == EXPECTED["archive_bytes"] and sha.hexdigest() == EXPECTED["archive_sha256"],
         "ORIGINAL_ZIP_IDENTITY")
    check_time(deadline)
    target = out/"original.zip"
    need(not target.exists(), "CREATE_ONLY_ARCHIVE")
    path.rename(target)
    return target, {"bytes":total,"sha256":sha.hexdigest(),"redirect_hops_after_api":redirect.hops}


def compile_source(raw, path, label):
    module = types.ModuleType(label)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def worker(repository, out, deadline):
    out.mkdir()
    record = {"schema":"hepta.teacher-posthoc-actions.worker.v1","passed":False,
              "original_artifact":EXPECTED,"archive_identity_verified":False,"reader_invocations":0,
              "scientific_executions":0,"automatic_retries":0,"archived_code_executed":False}
    try:
        check_time(deadline)
        record["observed_limits"] = limits()
        before, payloads, manifest = sources(repository)
        record["source_before"], record["manifest"] = before, manifest
        token = os.environ.pop("GITHUB_TOKEN","")
        need(bool(token) and "\n" not in token and "\r" not in token, "TOKEN_UNAVAILABLE")
        record["metadata"] = metadata(out, token, deadline)
        url = api("artifacts/17166970556/zip", token, deadline, redirect=True)
        token = ""
        archive, record["archive"] = download(url, out, deadline)
        url = ""
        record["archive_identity_verified"] = True
        check_time(deadline)
        reader = compile_source(payloads[READER],repository/READER,"fixed_teacher_posthoc")
        previous = sys.argv
        sys.argv = [str(repository/READER),"--zip",str(archive),"--zip-sha256",EXPECTED["archive_sha256"],
                    "--zip-bytes",str(EXPECTED["archive_bytes"]),"--run-id",str(EXPECTED["run_id"]),
                    "--artifact-id",str(EXPECTED["artifact_id"]),"--output",str(out/"review")]
        record["reader_invocations"] = 1
        try:
            record["reader_returncode"] = reader.main()
        finally:
            sys.argv = previous
        raw = read(out/"review/artifact_review.json",JSON_CAP)
        result = decode(raw)
        record["review_identity"] = identity(raw)
        need(record["reader_returncode"] == 0 and result["review_complete"] is True
             and result["structural_checks_passed"] is True and result["accepted"] is False
             and result["training_rerun"] is False and result["trajectory_replay"] is False
             and result["rng_calls"] == 0 and result["original_module_imports"] == 0,
             "FROZEN_READER_INCOMPLETE")
        final = identity(read(archive, EXPECTED["archive_bytes"]))
        need(final["sha256"] == EXPECTED["archive_sha256"] and final["bytes"] == EXPECTED["archive_bytes"],
             "FINAL_ZIP_IDENTITY")
        record["archive_final"] = final
        after, _, final_manifest = sources(repository)
        need(after == before and final_manifest == manifest, "WORKER_SOURCE_CHANGED")
        record["source_after"], record["passed"] = after, True
    except Exception as error:
        record["error"] = safe_error(error)
    record["elapsed_seconds_since_worker_import"] = time.monotonic()-START
    record["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record["passed"] = record["passed"] and time.monotonic() <= deadline
    publish(out/"worker_receipt.json",record)
    print(json.dumps({"posthoc_worker_passed":record["passed"],"reader_invocations":record["reader_invocations"],
                      "archive_identity_verified":record["archive_identity_verified"]}),flush=True)
    if record["passed"] and time.monotonic() > deadline:
        record.update(passed=False,late_after_publication=True)
        publish(out/"worker_receipt.json",record,replacement=True)
    return 0 if record["passed"] else 1


def report_to_log(out, deadline):
    path = out/"original_read/review/artifact_review.json"
    if not path.is_file():
        print('TEACHER_POSTHOC_REPORT {"available":false}',flush=True)
        return {"available":False}
    raw = read(path,JSON_CAP)
    chunk_bytes = 24*1024
    count = (len(raw)+chunk_bytes-1)//chunk_bytes
    record = {"identity":identity(raw),"encoding":"base64","chunks":count,"raw_bytes_per_chunk":chunk_bytes}
    print("TEACHER_POSTHOC_REPORT_BEGIN "+json.dumps(record),flush=True)
    for index, offset in enumerate(range(0,len(raw),chunk_bytes)):
        check_time(deadline)
        value = {"index":index,"data":base64.b64encode(raw[offset:offset+chunk_bytes]).decode("ascii")}
        print("TEACHER_POSTHOC_REPORT_CHUNK "+json.dumps(value),flush=True)
    print("TEACHER_POSTHOC_REPORT_END "+json.dumps({"sha256":record["identity"]["sha256"],"chunks":count}),flush=True)
    check_time(deadline)
    return dict(record,available=True,truncated=False)


def inventory(out, deadline):
    records, total = {}, 0
    for path in sorted(out.rglob("*")):
        check_time(deadline)
        need(not path.is_symlink(), "OUTPUT_SYMLINK")
        if path.is_dir():
            continue
        raw = read(path,JSON_CAP)
        records[path.relative_to(out).as_posix()] = identity(raw)
        total += len(raw)
        need(total <= OUTPUT_CAP-4*MIB, "OUTPUT_CAP_WITH_FINAL_RESERVE")
    return {"schema":"hepta.teacher-posthoc-actions.inventory.v1","files":records,
            "bytes_excluding_final_inventory_receipt":total,"new_uploaded_zip_verified":False}


def parent(repository, out):
    deadline = START+WALL
    record = {"schema":"hepta.teacher-posthoc-actions.supervisor.v1","passed":False,
              "original_artifact":EXPECTED,"whole_wall_seconds":WALL,"final_reserve_seconds":FINAL_RESERVE,
              "scientific_executions":0,"automatic_retries":0,"maximum_reader_invocations":1}
    owned, environment = False, {}
    try:
        need(repository == repository.resolve(strict=True) and out == out.resolve()
             and out.parent.is_dir() and not out.exists(), "CREATE_ONLY_CANONICAL_OUTPUT")
        out.mkdir()
        owned = True
        record["observed_limits"] = limits()
        need(Path(__file__).resolve() == repository/SELF and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
             and os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and os.environ.get("GITHUB_EVENT_NAME") == "push",
             "SINGLE_PUSH_EXECUTION_IDENTITY")
        need(shutil.disk_usage(out).free >= OUTPUT_CAP, "OBSERVED_FREE_SPACE")
        before, payloads, manifest = sources(repository,out/"source")
        record["source_before"],record["manifest"] = before,manifest
        save(out/"RUN_TEACHER_ARTIFACT_REVIEW_20261217.json",read(repository/MANIFEST))
        publish(out/"execution_identity.json",{"commit":os.environ["GITHUB_SHA"],
            "run_id":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],
            "original_artifact":EXPECTED,"manifest":manifest})
        phase = compile_source(payloads[PHASE],out/"source"/PHASE,"fixed_readonly_phase")
        allowed = ("PATH","HOME","LANG","LC_ALL","SSL_CERT_FILE","SSL_CERT_DIR","GITHUB_TOKEN")
        environment = {name:os.environ[name] for name in allowed if name in os.environ}
        environment.update(PYTHONUNBUFFERED="1",PYTHONDONTWRITEBYTECODE="1",CUDA_VISIBLE_DEVICES="",
                           OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
        os.environ.pop("GITHUB_TOKEN",None)
        worker_deadline = deadline-FINAL_RESERVE
        record["phase"] = phase.run_phase(
            [sys.executable,"-I","-B",str(out/"source"/SELF),"--child","--repository",str(out/"source"),
             "--output",str(out/"original_read"),"--deadline",repr(worker_deadline)],
            environment=environment,logs={key:out/("worker."+key) for key in ("stdout","stderr")},
            deadline=worker_deadline,cap=LOG_CAP)
        environment.pop("GITHUB_TOKEN",None)
        record["report_log"] = report_to_log(out,deadline)
        raw = read(out/"original_read/worker_receipt.json",JSON_CAP)
        child = decode(raw)
        record["worker_receipt"] = identity(raw)
        need(record["phase"]["complete"] is True and child["passed"] is True
             and child["reader_invocations"] == 1 and child["archive_identity_verified"] is True
             and child["original_artifact"] == EXPECTED, "POSTHOC_WORKER_OR_RESOURCE_FAILURE")
        record["passed"] = True
    except Exception as error:
        record["error"] = safe_error(error)
    finally:
        environment.pop("GITHUB_TOKEN",None)
    if owned:
        try:
            after, _, final_manifest = sources(repository)
            staged, _, staged_manifest = sources(out/"source")
            need(after == staged == record["source_before"]
                 and final_manifest == staged_manifest == record["manifest"], "FINAL_SOURCE_IDENTITY")
            record["source_after"] = after
            record["inventory"] = publish(out/"artifact_manifest.json",inventory(out,deadline))
        except Exception as error:
            record.update(passed=False,finalization_error=safe_error(error))
        p,c = resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = p.ru_utime+p.ru_stime+c.ru_utime+c.ru_stime
        record["usage"] = {"parent_cpu_seconds":p.ru_utime+p.ru_stime,"child_cpu_seconds":c.ru_utime+c.ru_stime,
                          "total_observed_cpu_seconds":cpu,"parent_peak_rss_kib":p.ru_maxrss,"child_peak_rss_kib":c.ru_maxrss}
        record["passed"] = record["passed"] and cpu <= 90 and time.monotonic() <= deadline
        record["elapsed_before_receipt_seconds"] = time.monotonic()-START
        publish(out/"receipt.json",record)
        if record["passed"] and time.monotonic() > deadline:
            record.update(passed=False,late_after_receipt=True)
            publish(out/"receipt.json",record,replacement=True)
    print("TEACHER_POSTHOC_SUPERVISOR "+json.dumps(record,ensure_ascii=True),flush=True)
    p,c = resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    if record["passed"] and (time.monotonic() > deadline or p.ru_utime+p.ru_stime+c.ru_utime+c.ru_stime > 90):
        record.update(passed=False,late_or_cpu_after_stdout=True)
        publish(out/"receipt.json",record,replacement=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--deadline",type=float)
    args = parser.parse_args()
    if args.child:
        need(args.deadline is not None and math.isfinite(args.deadline)
             and START < args.deadline <= START+WALL, "SHARED_WORKER_DEADLINE")
        raise SystemExit(worker(args.repository.absolute(),args.output.absolute(),args.deadline))
    raise SystemExit(parent(args.repository.absolute(),args.output.absolute()))
