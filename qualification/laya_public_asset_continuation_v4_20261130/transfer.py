"""Single explicit continuation of already retained public HF bytes; no scientific work."""
import concurrent.futures
import hashlib
import http.client
import json
import os
from pathlib import Path
import resource
import signal
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

os.umask(0o077)
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (120, 125))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 30, 1 << 30))
profile_path, profile_sha, output_path, request_path = sys.argv[1:]
pr = Path(profile_path).read_bytes()
if len(pr) > 256 << 10 or hashlib.sha256(pr).hexdigest() != profile_sha:
    raise ValueError("COMPLETE_PROFILE_IDENTITY")
P = json.loads(pr)
if P["status"] != "FROZEN_FOR_ONE_TRANSFER":
    raise ValueError("UNFROZEN_TRANSFER")
if P["limits"] != dict(wall=3600, cpu=120, connections=2, range_bytes=2097152,
                       read_bytes=65536, socket_seconds=120,
                       cooperative_range_wall=180, automatic_retries=0):
    raise ValueError("FIXED_TRANSFER_LIMITS")
source_raw = Path(__file__).read_bytes()
if dict(bytes=len(source_raw), sha256=hashlib.sha256(source_raw).hexdigest()) != P["source"]:
    raise ValueError("COMPLETE_SOURCE_IDENTITY")
if set(P["assets"]) != {"model"} or len(P["ranges"]) != 28:
    raise ValueError("ONE_FIXED_MODEL_GAP")
R = Path(output_path)
R.mkdir(mode=0o700, exist_ok=False)

def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

syncdir(R.parent)

def jr(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    syncdir(path.parent)

request = Path(request_path).read_bytes()
q = json.loads(request)
if q["idempotency_key"] != P["request_id"] or q["host"] != "rog":
    raise ValueError("ORIGINAL_FORMAL_IDENTITY")
if q["args"] != ["-B", str(Path(__file__)), profile_path, profile_sha, output_path, request_path]:
    raise ValueError("ORIGINAL_FORMAL_ARGUMENTS")
save(R / "REQUEST.json", request)
save(R / "SOURCE.py", source_raw)
save(R / "PROFILE.json", pr)

def pinfile(path, expected):
    path = Path(path)
    before = path.lstat()
    if path.is_symlink() or not path.is_file() or before.st_nlink != 1:
        raise ValueError("REGULAR_ORIGINAL_INPUT")
    h = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while True:
            data = stream.read(65536)
            if not data:
                break
            count += len(data)
            if count > expected["bytes"]:
                raise ValueError("WHOLE_INPUT_CAP")
            h.update(data)
    after = path.lstat()
    signature = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if signature(before) != signature(after) or count != expected["bytes"] or h.hexdigest() != expected["sha256"]:
        raise ValueError("ORIGINAL_PREFIX_WHOLE_SHA")
    return dict(bytes=count, sha256=h.hexdigest())

def bounded(text, maximum):
    data = text.encode("utf-8", errors="backslashreplace")
    return dict(text=data[:maximum].decode("utf-8", errors="replace"),
                original_bytes=len(data), complete=len(data) <= maximum)

def exception_record(error):
    reason = getattr(error, "reason", None)
    return dict(type=type(error).__name__, errno=getattr(error, "errno", None),
                http_status=getattr(error, "code", None),
                reason_type=None if reason is None else type(reason).__name__,
                reason_errno=None if reason is None else getattr(reason, "errno", None),
                message=bounded(str(error), 4096),
                reason=None if reason is None else bounded(repr(reason), 4096),
                traceback=bounded(traceback.format_exc(), 16384),
                privacy="Original bounded error text stays in the private transfer receipt; never printed publicly.")

hard_fd = os.open(R / "HARD_LIMIT_PREFIX.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
def hard(*_args):
    try:
        os.write(hard_fd, jr(dict(status="HARD_TRANSFER_LIMIT", wall=time.monotonic()-START,
                                 cpu=time.process_time(), science_calls=0)))
        os.fsync(hard_fd)
    finally:
        os._exit(124)

signal.signal(signal.SIGALRM, hard)
signal.signal(signal.SIGXCPU, hard)
signal.setitimer(signal.ITIMER_REAL, 3600)
lock = threading.RLock()
stop = threading.Event()
ledger = (R / "PROGRESS.jsonl").open("xb", buffering=0)

def event(value):
    raw = jr(value)
    with lock:
        if ledger.tell() + len(raw) > 4 << 20:
            raise ValueError("BOUNDED_TRANSFER_LEDGER")
        ledger.write(raw)
        os.fsync(ledger.fileno())

def allow(url):
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if (parsed.scheme != "https" or parsed.username or parsed.password
            or parsed.port not in (None, 443)
            or not (host == "huggingface.co" or host.endswith(".huggingface.co")
                    or host == "hf.co" or host.endswith(".hf.co"))):
        raise ValueError("ORIGINAL_HF_ROUTE_REQUIRED")
    return host

class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        self.hosts = []

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        self.hosts.append(allow(newurl))
        if len(self.hosts) > 5:
            raise ValueError("HF_REDIRECT_CAP")
        return super().redirect_request(request, fp, code, msg, headers, newurl)

def transfer(job):
    result = dict(name=job["name"], asset=job["asset"], start=job["start"], end=job["end"],
                  bytes_received=0, status="NOT_ATTEMPTED")
    with lock:
        if stop.is_set():
            return result
        event(dict(event="DISPATCH", range=job))
        result["status"] = "DISPATCHED"
    started = time.monotonic()
    cpu = time.thread_time()
    h = hashlib.sha256()
    asset = P["assets"]["model"]
    try:
        allow(asset["url"])
        redirect = Redirect()
        request = urllib.request.Request(asset["url"], headers={
            "Range": "bytes=%d-%d" % (job["start"], job["end"]),
            "Accept-Encoding": "identity",
            "User-Agent": "HeptaResearch-WholeAssetTransfer/4.0"})
        with urllib.request.build_opener(redirect).open(request, timeout=120) as response:
            result.update(http_status=response.status, content_range=response.headers.get("Content-Range"),
                          redirect_hosts=redirect.hosts)
            length = response.headers.get("Content-Length")
            result["http_content_length"] = int(length) if length and length.isdigit() else None
            expected = "bytes %d-%d/%d" % (job["start"], job["end"], asset["bytes"])
            if (response.status != 206 or result["content_range"] != expected
                    or result["http_content_length"] != job["bytes"]
                    or response.headers.get("Content-Encoding", "identity") not in ("identity", "")):
                raise ValueError("EXACT_206_RANGE_NO_200_APPEND")
            event(dict(event="HTTP_RANGE_ADMITTED", name=job["name"], status=206,
                       content_range=expected, content_length=result["http_content_length"]))
            with (R / (job["name"] + ".partial")).open("xb") as output:
                next_sync = 1 << 20
                try:
                    while result["bytes_received"] < job["bytes"]:
                        if stop.is_set():
                            result["peer_stop_observed"] = True
                            raise RuntimeError("PEER_RANGE_FAILED")
                        if time.monotonic() - started > 180:
                            raise TimeoutError("COOPERATIVE_RANGE_WALL")
                        wanted = min(65536, job["bytes"]-result["bytes_received"])
                        incomplete = None
                        try:
                            data = response.read(wanted)
                        except http.client.IncompleteRead as error:
                            data = error.partial
                            incomplete = error
                        if len(data) > wanted:
                            raise ValueError("BOUNDED_READ_RETURN")
                        if data:
                            output.write(data)
                            h.update(data)
                            result["bytes_received"] += len(data)
                        if incomplete is not None:
                            raise incomplete
                        if not data:
                            raise EOFError("RANGE_BODY_INCOMPLETE")
                        if result["bytes_received"] >= next_sync:
                            output.flush()
                            os.fsync(output.fileno())
                            event(dict(event="PREFIX", name=job["name"],
                                       bytes=result["bytes_received"], sha256=h.hexdigest()))
                            next_sync += 1 << 20
                    if response.read(1):
                        raise ValueError("RANGE_BODY_OVERSIZE")
                finally:
                    output.flush()
                    os.fsync(output.fileno())
        if result["bytes_received"] != job["bytes"]:
            raise ValueError("RANGE_LENGTH")
        result["sha256"] = h.hexdigest()
        os.link(R / (job["name"] + ".partial"), R / job["name"])
        os.unlink(R / (job["name"] + ".partial"))
        syncdir(R)
        result["status"] = "COMPLETE_RANGE_AWAITING_AUTHOR_WHOLE_SHA"
    except BaseException as error:
        stop.set()
        result["status"] = "FAILED_OR_INCOMPLETE"
        result["error"] = exception_record(error)
        result["observed_prefix_sha256"] = h.hexdigest()
        if isinstance(error, urllib.error.HTTPError):
            result["retry_after"] = error.headers.get("Retry-After")
            try:
                error.close()
            except Exception as close_error:
                result["close_error"] = exception_record(close_error)
    finally:
        result["thread_cpu_prefix_seconds"] = time.thread_time()-cpu
        result["wall_prefix_seconds"] = time.monotonic()-started
        event(dict(event="TERMINAL", record=result))
    return result

result = dict(schema="hepta-laya-original-transfer-result.v4", status="INCOMPLETE",
              request_id=P["request_id"], ranges=[], whole_assets={}, science_calls=0,
              provider_mutations=0, automatic_retries=0)
try:
    pinfile(P["prior_result_path"], P["prior_result"])
    previous_end = 0
    for part in P["known_prefixes"]:
        if part["asset"] != "model" or part["offset"] != previous_end:
            raise ValueError("ORIGINAL_SEGMENTS_CONTIGUOUS_AND_DISJOINT")
        pinfile(part["path"], part)
        previous_end += part["bytes"]
    if previous_end != 586748734:
        raise ValueError("EXACT_RETAINED_ORIGINAL_PREFIX")
    names = set()
    for job in P["ranges"]:
        if (job["asset"] != "model" or Path(job["name"]).name != job["name"]
                or job["name"] in names or job["start"] != previous_end
                or job["bytes"] != job["end"]-job["start"]+1
                or not 0 < job["bytes"] <= 2097152):
            raise ValueError("PREDECLARED_MISSING_RANGE_PARTITION")
        names.add(job["name"])
        previous_end = job["end"]+1
    if previous_end != P["assets"]["model"]["bytes"] or P["remaining_transfer_bytes"] != 57086780:
        raise ValueError("WHOLE_ORIGINAL_MODEL_COVERAGE")
    pinfile(P["completed_tokenizer"]["path"], P["completed_tokenizer"])
    free = os.statvfs(R)
    needed = P["assets"]["model"]["bytes"]+P["remaining_transfer_bytes"]+(64 << 20)
    if free.f_bavail*free.f_frsize < needed:
        raise ValueError("COMPLETE_ASSEMBLY_DISK_RESERVATION")
    event(dict(event="ALL_267_RETAINED_SEGMENTS_VERIFIED", remaining=P["remaining_transfer_bytes"],
               minimum_aggregate_Bps=P["ideal_minimum_aggregate_bytes_per_second"],
               tokenizer_network_requests=0, disk_required_bytes=needed))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        result["ranges"] = list(pool.map(transfer, P["ranges"]))
    if all(x["status"] == "COMPLETE_RANGE_AWAITING_AUTHOR_WHOLE_SHA" for x in result["ranges"]):
        asset = P["assets"]["model"]
        parts = list(P["known_prefixes"])
        parts += [dict(offset=x["start"], path=str(R/x["name"]), bytes=x["bytes_received"],
                       sha256=x["sha256"]) for x in result["ranges"]]
        parts.sort(key=lambda x: x["offset"])
        cursor = 0
        whole = hashlib.sha256()
        final = R/"model.safetensors"
        partial = R/"model.safetensors.partial"
        with partial.open("xb") as output:
            for part in parts:
                if part["offset"] != cursor:
                    raise ValueError("EXACT_FINAL_SEGMENT_COVERAGE")
                pinfile(part["path"], part)
                with Path(part["path"]).open("rb") as stream:
                    while True:
                        data = stream.read(65536)
                        if not data:
                            break
                        cursor += len(data)
                        if cursor > asset["bytes"]:
                            raise ValueError("WHOLE_ASSEMBLY_CAP")
                        output.write(data)
                        whole.update(data)
                pinfile(part["path"], part)
            output.flush()
            os.fsync(output.fileno())
        if cursor != asset["bytes"] or whole.hexdigest() != asset["sha256"]:
            raise ValueError("AUTHOR_WHOLE_SHA")
        os.link(partial, final)
        os.unlink(partial)
        syncdir(R)
        result["whole_assets"]["model"] = pinfile(final, asset)
        result["whole_assets"]["tokenizer_previously_completed"] = {
            "bytes": P["completed_tokenizer"]["bytes"], "sha256": P["completed_tokenizer"]["sha256"]}
        event(dict(event="WHOLE_AUTHOR_VERIFIED", asset="model", identity=result["whole_assets"]["model"]))
        result["status"] = "COMPLETE_WHOLE_ORIGINALS"
except BaseException as error:
    stop.set()
    result["error"] = exception_record(error)
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
    ledger.close()
    os.close(hard_fd)
result["cpu_prefix_seconds"] = time.process_time()
result["wall_prefix_seconds"] = time.monotonic()-START
result["unmeasured_tail"] = "Final result fsync, console and interpreter exit; transfer is not scientific computation."
raw = jr(result)
save(R/"RESULT.json", raw)
print(json.dumps(dict(status=result["status"], result=dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()),
                      whole_assets=result["whole_assets"], cpu=result["cpu_prefix_seconds"],
                      wall=result["wall_prefix_seconds"], science_calls=0)), flush=True)
raise SystemExit(0 if result["status"] == "COMPLETE_WHOLE_ORIGINALS" else 1)
