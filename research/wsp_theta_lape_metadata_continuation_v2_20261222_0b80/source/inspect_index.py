"""One public LAPE-index metadata event; no tensor, model, or target data imports."""
import base64
import codecs
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

EVENT = "wsp0b80-theta-lape-index-membership-v2"
ROOT = Path("/home/qian-qi") / EVENT
REPO = "weightspacelabs/theta-200M"
REV = "f7e7f518f777035b8cb0dedf835603145c3caedf"
RELATIVE = "preprocessing/lape_index.json"
URL = "https://huggingface.co/" + REPO + "/resolve/" + REV + "/" + RELATIVE
EXPECTED_BYTES = 117610114
EXPECTED_SHA = "b654ac413a57ae8324119bc1677ed066efb83c6dc8bc9f43325d25a91784d535"
QUERIES = (
    ("w1", (48, 85), "name: w1, shape: (48, 85)"),
    ("b1", (48,), "name: b1, shape: (48,)"),
    ("w2", (4, 48), "name: w2, shape: (4, 48)"),
    ("b2", (4,), "name: b2, shape: (4,)"),
)
LIMITS = dict(cpu_soft_seconds=12, cpu_hard_seconds=13, python_wall_seconds=300,
    address_space_bytes=128 << 20, file_bytes=32 << 10, output_bytes=128 << 10,
    nofile=32, block_bytes=65536, pending_string_characters=8192,
    index_entries=2000000, redirect_requests=4, redirect_location_characters=8192,
    socket_timeout_seconds=15)
WHITESPACE = " \t\r\n"


class Rejected(Exception):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def unique(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "CONTROL_DUPLICATE_KEY")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Recorder:
    def __init__(self):
        self.total = 0
        self.files = []

    def write(self, name, raw):
        need(type(raw) is bytes and Path(name).name == name, "OUTPUT_KIND")
        need(len(raw) <= LIMITS["file_bytes"] and len(self.files) < 6, "OUTPUT_FILE_CAP")
        need(self.total + len(raw) <= LIMITS["output_bytes"], "OUTPUT_TOTAL_CAP")
        self.total += len(raw)  # Debit before open/write, including failed writes.
        fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        ref = dict(name=name, bytes=len(raw), sha256=digest(raw))
        self.files.append(ref)
        return ref

    def json(self, name, value):
        return self.write(name, encoded(value))


class IndexArray:
    """Incremental JSON array of strings; same decoded-string/last-row lookup semantics."""
    def __init__(self, ledger):
        self.ledger = ledger
        self.decoder = json.JSONDecoder()
        self.utf8 = codecs.getincrementaldecoder("utf-8")("strict")
        self.buffer = ""
        self.state = "open"
        self.hits = {text: dict(occurrences=0, first_row=None, last_row=None)
                     for _, _, text in QUERIES}

    def feed(self, raw, final=False):
        self.buffer += self.utf8.decode(raw, final=final)
        need(len(self.buffer) <= LIMITS["block_bytes"] + LIMITS["pending_string_characters"],
             "PARSER_BUFFER_CAP")
        self.ledger["max_buffer_characters"] = max(
            self.ledger["max_buffer_characters"], len(self.buffer))
        position = 0
        while True:
            while position < len(self.buffer) and self.buffer[position] in WHITESPACE:
                position += 1
            if position == len(self.buffer):
                break
            char = self.buffer[position]
            if self.state == "open":
                need(char == "[", "INDEX_ARRAY_REQUIRED")
                position += 1
                self.state = "first"
                continue
            if self.state == "done":
                raise Rejected("TRAILING_JSON_DATA")
            if self.state == "separator":
                need(char in ",]", "INDEX_SEPARATOR")
                position += 1
                self.state = "value" if char == "," else "done"
                continue
            if self.state == "first" and char == "]":
                position += 1
                self.state = "done"
                continue
            need(self.state in ("first", "value") and char == '"', "INDEX_STRING_REQUIRED")
            try:
                value, end = self.decoder.raw_decode(self.buffer, position)
            except json.JSONDecodeError:
                need(not final, "INCOMPLETE_OR_INVALID_JSON_STRING")
                break
            need(type(value) is str and end - position <= LIMITS["pending_string_characters"],
                 "INDEX_STRING_CAP")
            need(len(value) <= LIMITS["pending_string_characters"], "DECODED_STRING_CAP")
            value.encode("utf-8", errors="strict")  # Reject unpaired-surrogate strings.
            row = self.ledger["rows_parsed"]
            need(row < LIMITS["index_entries"], "INDEX_ENTRY_CAP")
            self.ledger["rows_parsed"] += 1
            if value in self.hits:
                hit = self.hits[value]
                if hit["occurrences"] == 0:
                    hit["first_row"] = row
                hit["occurrences"] += 1
                hit["last_row"] = row
            position = end
            self.state = "separator"
        self.buffer = self.buffer[position:]
        need(len(self.buffer) <= LIMITS["pending_string_characters"], "PENDING_STRING_CAP")
        if final:
            need(self.state == "done" and not self.buffer, "COMPLETE_INDEX_ARRAY_REQUIRED")


def alarm_handler(*_):
    raise Rejected("PYTHON_WALL_LIMIT")


def safe_failure(exc):
    failure = dict(exception_class=type(exc).__name__)
    if isinstance(exc, Rejected):
        failure["fixed_code"] = str(exc)
    if isinstance(exc, urllib.error.HTTPError):
        failure["http_status"] = exc.code
        exc.close()
    if type(getattr(exc, "errno", None)) is int:
        failure["errno"] = exc.errno
    return failure


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 10,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(300)
    affinity = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(affinity)})
    need(os.geteuid() == 1000 and sys.flags.no_site and sys.flags.isolated, "OPERATOR_ISOLATED_NO_SITE")
    need(len(sys.argv) == 4 and all(len(s) <= 24000 for s in sys.argv[1:3]), "CONTROL_ARGV")
    source = sys.orig_argv[sys.orig_argv.index("-c") + 1].encode("utf-8")
    need(len(source) <= 32 << 10, "SOURCE_CAP")
    protocol_raw, binding_raw = [base64.b64decode(s, validate=True) for s in sys.argv[1:3]]
    need(len(protocol_raw) <= 16 << 10 and len(binding_raw) <= 16 << 10, "CONTROL_BYTE_CAP")
    need(digest(protocol_raw) == sys.argv[3], "PROTOCOL_TRANSPORT_PIN")
    protocol, binding = unique(protocol_raw), unique(binding_raw)
    need(protocol["status"] == "FROZEN_APPROVED_ONCE" and protocol["event"] == EVENT, "FROZEN_STATUS")
    need(protocol["source"] == dict(bytes=len(source), sha256=digest(source)), "ACTUAL_C_SOURCE_PIN")
    need(protocol["input"] == dict(bytes=len(binding_raw), sha256=digest(binding_raw)), "INPUT_BINDING_PIN")
    need(protocol["limits"] == LIMITS, "EXACT_RESOURCE_CONTRACT")
    need(binding["public_index"] == dict(repository=REPO, revision=REV, path=RELATIVE,
         url=URL, bytes=EXPECTED_BYTES, sha256=EXPECTED_SHA), "FIXED_PUBLIC_INDEX")
    need(binding["queries"] == [dict(key=k, shape=list(shape), lookup=text)
         for k, shape, text in QUERIES], "EXACT_FOUR_QUERY_AXIS")
    os.umask(0o077)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    fsync_directory(ROOT.parent)
    recorder = Recorder()
    recorder.write("SOURCE.py", source)
    recorder.write("PROTOCOL.json", protocol_raw)
    recorder.write("INPUT_BINDING.json", binding_raw)
    ledger = dict(explicit_object_open_attempts=0, redirect_requests=0, HTTP_request_intents=0,
        HTTP_returned=0, read_attempts=0, nonempty_blocks=0, body_bytes=0, rows_parsed=0,
        max_buffer_characters=0, EOF_observed=False, automatic_application_retries=0)
    parser = IndexArray(ledger)
    observed = dict(status=None, content_length=None, content_encoding=None, redirects=[])
    hasher = hashlib.sha256()
    failure = None
    verified = False
    recorder.json("START.json", dict(event=EVENT, public_index=binding["public_index"],
        queries=binding["queries"], limits=LIMITS, no_credentials=True,
        model_imports=0, model_calls=0, target_payload_reads=0))
    try:
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED, "VERIFIED_TLS")
        class Redirects(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                parsed = urllib.parse.urlsplit(newurl)
                host = parsed.hostname or ""
                need(parsed.scheme == "https" and parsed.username is None and parsed.password is None
                     and parsed.port in (None, 443) and not parsed.fragment
                     and (host in ("huggingface.co", "hf.co")
                          or host.endswith((".huggingface.co", ".hf.co"))), "REDIRECT_PUBLIC_SCOPE")
                need(ledger["redirect_requests"] < LIMITS["redirect_requests"], "REDIRECT_CAP")
                next_request = super().redirect_request(req, fp, code, msg, headers, newurl)
                need(next_request is not None and next_request.get_method() == "GET", "REDIRECT_GET_ONLY")
                ledger["redirect_requests"] += 1
                ledger["HTTP_request_intents"] += 1
                observed["redirects"].append(dict(status=code, hostname=host))
                return next_request
            def http_error_302(self, req, fp, code, msg, headers):
                # urllib's default handler drains redirect bodies with fp.read().
                # Close without reading: only the final fixed index body is consumed.
                try:
                    location = headers.get("Location")
                    need(type(location) is str and 0 < len(location) <=
                         LIMITS["redirect_location_characters"], "REDIRECT_LOCATION_CAP")
                    next_request = self.redirect_request(req, fp, code, msg, headers,
                        urllib.parse.urljoin(req.full_url, location))
                finally:
                    fp.close()
                return self.parent.open(next_request, timeout=req.timeout)
            http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=context), Redirects())
        request = urllib.request.Request(URL, headers={"Accept-Encoding": "identity"}, method="GET")
        ledger["explicit_object_open_attempts"] += 1
        ledger["HTTP_request_intents"] += 1
        with opener.open(request, timeout=LIMITS["socket_timeout_seconds"]) as stream:
            ledger["HTTP_returned"] += 1
            observed["status"] = stream.status
            observed["content_encoding"] = stream.headers.get("Content-Encoding", "identity")
            length = stream.headers.get("Content-Length")
            if length is not None:
                need(len(length) <= 12 and length.isascii() and length.isdecimal(), "CONTENT_LENGTH_FORMAT")
                observed["content_length"] = int(length)
                need(observed["content_length"] == EXPECTED_BYTES, "CONTENT_LENGTH_IDENTITY")
            need(stream.status == 200 and observed["content_encoding"] == "identity", "HTTP_FORMAT")
            while True:
                remaining = EXPECTED_BYTES - ledger["body_bytes"]
                ledger["read_attempts"] += 1
                raw = stream.read(min(LIMITS["block_bytes"], remaining + 1))
                if not raw:
                    ledger["EOF_observed"] = True
                    break
                ledger["nonempty_blocks"] += 1
                ledger["body_bytes"] += len(raw)
                hasher.update(raw)
                need(ledger["body_bytes"] <= EXPECTED_BYTES, "BODY_OVERSIZE")
                parser.feed(raw)
            parser.feed(b"", final=True)
        need(ledger["body_bytes"] == EXPECTED_BYTES and hasher.hexdigest() == EXPECTED_SHA,
             "COMPLETE_BYTE_IDENTITY")
        verified = True
    except BaseException as exc:
        failure = safe_failure(exc)
    result = dict(schema="hepta.theta.lape-index-membership.v1", event=EVENT,
        complete=verified and failure is None, failure=failure, ledger=ledger, HTTP=observed,
        expected_index=binding["public_index"], observed_sha256=hasher.hexdigest(),
        source_sha256=digest(source), protocol_sha256=digest(protocol_raw),
        input_sha256=digest(binding_raw), prefix_matches=parser.hits,
        mapping=None, missing_keys=None, absence_claim_allowed=verified and failure is None,
        index_membership_only=True, LAPE_vectors_downloaded=0, weight_files_downloaded=0,
        model_imports=0, model_calls=0, embeddings_generated=0, target_payload_reads=0,
        neural_compatibility_qualified=False, index_body_saved_to_disk=False,
        HTTP_headers_TLS_DNS_bytes_not_in_body_counter=True,
        cpu_before_result=time.process_time(), wall_before_result=time.monotonic() - started)
    if result["complete"]:
        result["mapping"] = {key: dict(lookup=text, present=parser.hits[text]["occurrences"] > 0,
            official_last_row=parser.hits[text]["last_row"], occurrences=parser.hits[text]["occurrences"])
            for key, _, text in QUERIES}
        result["missing_keys"] = [key for key, _, text in QUERIES if parser.hits[text]["occurrences"] == 0]
    result_ref = recorder.json("RESULT.json", result)
    manifest_ref = recorder.json("OUTPUT_MANIFEST.json", dict(event=EVENT,
        files=recorder.files.copy(), scope="all prior five files; this manifest excluded from own list"))
    fsync_directory(ROOT)
    fsync_directory(ROOT.parent)
    terminal = dict(event=EVENT, complete=result["complete"], result=result_ref, manifest=manifest_ref,
        output_bytes=recorder.total, output_files=len(recorder.files), ledger=ledger,
        cpu_after_fsync=time.process_time(), wall_after_fsync=time.monotonic() - started,
        maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(terminal, sort_keys=True, allow_nan=False), flush=True)
    need(result["complete"] and time.process_time() < 12 and time.monotonic() - started < 300,
         "DURABLE_EXIT_ZERO_AND_POSTFLUSH_LIMITS_REQUIRED")


if __name__ == "__main__":
    main()

