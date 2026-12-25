import hashlib, json, os, stat, sys, time, urllib.request, urllib.error
from pathlib import Path
URL = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/7b4b549708523cd0d60554e239687486637194cb/research/ndu_completion_20261219/joint_control_digits_20261220/evidence/hepta-ndu-joint-20261220.tar.xz"
SIZE = 9199020
SHA = "fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b"
OUT = Path("/home/qian-qi/.cache/ndu-digits-original-git-recovery-ai395-282018167c22-v1/archive_run_v1")
NAME = "hepta-ndu-joint-20261220.tar.xz"
START = time.monotonic()
result = dict(schema="ndu.original-digits-git-recovery.v1", complete=False,
    repository="TrillionniumFoundation/hepta-private-ci",
    commit="7b4b549708523cd0d60554e239687486637194cb",
    blob="646782f27e5b627cf71be4746ec16cc53ea8e7ab",
    expected_bytes=SIZE, expected_sha256=SHA, GET_attempts=0,
    response_bytes_returned=0, bytes_written=0, EOF=False, readback_bytes=0,
    status=None, first_error=None, cleanup_errors=[], retries=0,
    decoded_archives=0, model_calls=0, noise_draws=0)
response = stream = None
owned = False
def need(ok, message):
    if not ok:
        raise ValueError(message)
def deadline():
    need(time.monotonic()-START <= 90, "original_archive_90_second_deadline")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_refused")
try:
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "isolated_stdlib_only")
    OUT.mkdir(mode=0o700, parents=True, exist_ok=False)
    owned = True
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(URL, headers={"User-Agent":"Hepta-original-artifact-recovery/1",
        "Accept-Encoding":"identity"}, method="GET")
    deadline()
    result["GET_attempts"] = 1
    try:
        response = opener.open(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
        result["status"] = error.code
        raise
    result["status"] = response.status
    need(response.status == 200 and response.geturl() == URL, "exact_source_HTTP_200")
    length = response.headers.get("Content-Length")
    result["content_length"] = length
    need(length is None or length == str(SIZE), "declared_original_extent")
    partial = OUT / (NAME + ".partial")
    fd = os.open(partial, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC, 0o600)
    stream = os.fdopen(fd, "wb")
    digest = hashlib.sha256()
    while True:
        deadline()
        block = response.read(min(65536, SIZE+1-result["response_bytes_returned"]))
        result["response_bytes_returned"] += len(block)
        deadline()
        need(result["response_bytes_returned"] <= SIZE, "original_byte_cap")
        if not block:
            result["EOF"] = True
            break
        need(stream.write(block) == len(block), "complete_write")
        digest.update(block)
        result["bytes_written"] += len(block)
    stream.flush()
    os.fsync(stream.fileno())
    need(result["bytes_written"] == SIZE and digest.hexdigest() == SHA, "whole_original_archive_identity")
    stream.close()
    stream = None
    response.close()
    response = None
    with open(partial, "rb") as check:
        before = os.fstat(check.fileno())
        readback = check.read(SIZE+1)
        after = os.fstat(check.fileno())
    result["readback_bytes"] = len(readback)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and all(getattr(before,k)==getattr(after,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
         and len(readback) == SIZE and hashlib.sha256(readback).hexdigest() == SHA,
         "whole_readback_and_stable_single_link")
    deadline()
    os.link(partial, OUT/NAME, follow_symlinks=False)
    partial.unlink()
    result.update(complete=True, path=str(OUT/NAME), actual_sha256=SHA)
except BaseException as error:
    result["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
finally:
    for label, handle in (("output",stream),("response",response)):
        if handle is not None:
            try:
                handle.close()
            except BaseException as error:
                result["cleanup_errors"].append(dict(stage=label,type=type(error).__name__,message=str(error)[:400]))
    if result["cleanup_errors"]:
        result["complete"] = False
    result["elapsed_seconds"] = time.monotonic()-START
    if owned:
        raw = (json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
        need(len(raw)<8192,"bounded_receipt")
        fd = os.open(OUT/"FETCH_RESULT.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        with os.fdopen(fd,"wb") as receipt:
            need(receipt.write(raw)==len(raw),"receipt_write")
            receipt.flush()
            os.fsync(receipt.fileno())
    print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
raise SystemExit(0 if result["complete"] else 1)
