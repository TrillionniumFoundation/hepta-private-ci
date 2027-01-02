"""Fixed synthetic regression for the shadow adapter; no real SDK or network.

The two adapter variants are evaluated through their exact three method ASTs.
ContentsClient.download is the exact pinned upstream class body with its imports
supplied by explicit mocks. This is a component simulation, not a cloud run.
"""
import ast
import base64
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import sys
import types
from urllib.parse import quote

METHODS = frozenset({"_bounded_contents", "read_bytes", "upload_private_archive"})
JOB_ID = "00000000-0000-4000-8000-000000000001"
SECRET = "FIXTURE_ONLY_SECRET_96d40a5e_NOT_A_CREDENTIAL"
STAGE = PurePosixPath("/content/hepta_jobs/" + JOB_ID + ".private-inputs-v1")
SENTINEL = b"PREEXISTING_OBSERVATION_MUST_NOT_CHANGE\n"


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(body):
    return hashlib.sha256(body).hexdigest()


def need(condition, label):
    if not condition:
        raise AssertionError(label)


class IntegrityError(Exception):
    pass


class HostileOSError(OSError):
    def __str__(self):
        raise AssertionError("FORBIDDEN_EXCEPTION_STR")
    def __repr__(self):
        raise AssertionError("FORBIDDEN_EXCEPTION_REPR")
    @property
    def response(self):
        raise AssertionError("FORBIDDEN_EXCEPTION_RESPONSE")


class PhaseRecorder:
    def __init__(self, root, payload):
        identity = {k: payload[k] for k in ("job_id", "endpoint", "kernel_id", "session_id")}
        self.journal = types.SimpleNamespace(root=root, binding={
            "identity": identity, "payload_sha256": payload["payload_sha256"],
            "code_sha256": payload["code_sha256"], "capture_policy": payload["phase_capture"],
            "private_contract_sha256": sha(canonical(payload["private_inputs"])),
        })
        self.events = []

    def call(self, name, fn):
        self.events.append((name, "ENTER"))
        try:
            value = fn()
        except BaseException:
            self.events.append((name, "RAISE"))
            raise
        self.events.append((name, "RETURN"))
        return value


class Environment:
    def __init__(self, case, body, root):
        self.case, self.body, self.root = case, body, root
        self.kind = case["kind"]
        self.claim = {"fixed_fixture_job": JOB_ID, "stage": str(STAGE)}
        self.puts = []
        self.wire_calls = []
        self.local_files = {}
        self.tmp_count = 0
        self.failure = None
        self.hostile_text_accesses = 0
        self.partial_write_bytes = 0
        self.protocol_checks = 0
        self.claim_sha = sha(canonical(self.claim))
        error_map = {
            "write_enospc": errno.ENOSPC, "sink_enospc": errno.ENOSPC,
            "existing_output": errno.ENOSPC, "transport_eio": errno.EIO,
            "stat_eio": errno.EIO, "read_eio": errno.EIO,
            "cleanup_eio": errno.EIO, "temp_create": errno.EACCES,
        }
        if self.kind in error_map:
            self.failure = OSError(error_map[self.kind], SECRET)
        elif self.kind == "transport_opaque":
            self.failure = OSError(SECRET)
        elif self.kind == "hostile":
            self.failure = HostileOSError(errno.EIO, SECRET)
            self.failure.reason = OSError(errno.EIO, SECRET)
        self.payload = {
            "job_id": JOB_ID, "endpoint": SECRET + "_endpoint",
            "kernel_id": SECRET + "_kernel", "session_id": SECRET + "_session",
            "code_sha256": "1" * 64, "payload_sha256": "2" * 64,
            "phase_capture": {"fixture_only": True, "version": 1},
            "private_inputs": {"archive": {"bytes": len(body), "sha256": sha(body)}},
        }
        self.recorder = PhaseRecorder(root, self.payload)

    def is_readback(self):
        return len(self.puts) == self.case["puts"]

    def request(self, method, url, params=None, json=None, timeout=None,
                stream=None, allow_redirects=None):
        self.wire_calls.append({
            "method": method, "url": url, "params": params, "json": json,
            "timeout": timeout, "stream": stream, "allow_redirects": allow_redirects,
        })
        need(timeout == (10, 30) and stream is True and allow_redirects is False,
             "UNCHANGED_HTTP_BOUNDARY")
        if method == "PUT":
            need(json["path"] == str(STAGE / "inputs.zip"), "PUT_DESTINATION")
            self.puts.append(dict(json))
            return Response(200, b"{}")
        need(method == "GET" and params["content"] == "1", "GET_CONTENT_BOUNDARY")
        if url.endswith("/claim.json"):
            body = canonical(self.claim)
        elif not self.puts:
            return Response(404, b'{"ignored_secret":"' + SECRET.encode() + b'"}')
        else:
            need(self.is_readback(), "READBACK_AFTER_ALL_PUTS")
            if self.kind in ("transport_eio", "transport_opaque", "hostile"):
                raise self.failure
            if self.kind == "http404":
                return Response(404, b'{"ignored_secret":"' + SECRET.encode() + b'"}')
            if self.kind == "http503":
                return Response(503, b'{"ignored_secret":"' + SECRET.encode() + b'"}')
            if self.kind == "bad_json":
                return Response(200, b'{"secret":"' + SECRET.encode())
            body = self.body
            if self.kind == "hash_mismatch":
                body = bytes([body[0] ^ 1]) + body[1:]
        return Response(200, canonical({
            "type": "file", "format": "base64",
            "content": base64.b64encode(body).decode("ascii"),
        }))

    def temporary_directory(self, *, prefix):
        need(prefix == "hepta-colab-read-", "UNCHANGED_TMP_PREFIX")
        if self.is_readback() and self.kind == "temp_create":
            raise self.failure
        self.tmp_count += 1
        return Temporary(self, "/mock-read-" + str(self.tmp_count), self.is_readback())

    def path_type(self):
        environment = self
        class FakePath:
            def __init__(self, path):
                self.value = str(path)
            def __truediv__(self, name):
                return FakePath(self.value + "/" + name)
            def __str__(self):
                return self.value
            def stat(self):
                if environment.is_readback() and environment.kind == "stat_eio":
                    raise environment.failure
                return types.SimpleNamespace(st_size=len(environment.local_files[self.value]))
            def read_bytes(self):
                if environment.is_readback() and environment.kind == "read_eio":
                    raise environment.failure
                return environment.local_files[self.value]
        return FakePath

    def mock_open(self, path, mode):
        need(mode == "wb" and path.endswith("/content.bin"), "MOCK_LOCAL_WRITE_ONLY")
        return Output(self, path)

    def private_module(self):
        def require(condition, label):
            self.protocol_checks += 1
            if not condition:
                raise IntegrityError(label)
        return types.SimpleNamespace(
            MAX_BUNDLE=1 << 20, require=require, unique_json=json.loads,
            contract=lambda payload: (payload["private_inputs"], STAGE, self.claim),
        )


class Response:
    def __init__(self, status, body):
        self.status_code, self.body = status, body
    def __enter__(self):
        return self
    def __exit__(self, etype, exc, tb):
        return False
    def iter_content(self, size):
        need(size == 65536, "UNCHANGED_HTTP_READ_CHUNKS")
        for offset in range(0, len(self.body), size):
            yield self.body[offset:offset + size]


class Temporary:
    def __init__(self, environment, path, readback):
        self.env, self.path, self.readback = environment, path, readback
    def __enter__(self):
        return self.path
    def __exit__(self, etype, exc, tb):
        if self.readback and self.env.kind == "cleanup_eio":
            raise self.env.failure
        for path in list(self.env.local_files):
            if path.startswith(self.path + "/"):
                del self.env.local_files[path]
        return False


class Output:
    def __init__(self, environment, path):
        self.env, self.path = environment, path
    def __enter__(self):
        return self
    def __exit__(self, etype, exc, tb):
        return False
    def write(self, body):
        need(type(body) is bytes, "MOCK_WRITE_BYTES")
        if self.env.is_readback() and self.env.kind in (
                "write_enospc", "sink_enospc", "existing_output"):
            self.env.local_files[self.path] = body[:7]
            self.env.partial_write_bytes = 7
            raise self.env.failure
        self.env.local_files[self.path] = body
        return len(body)


def load_local(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if previous is None:
            del sys.modules[name]
        else:
            sys.modules[name] = previous
        raise
    return module, previous


def extract_provider(source, environment, observer, upload_observer, upstream_source):
    upstream_tree = ast.parse(upstream_source)
    upstream_classes = [x for x in upstream_tree.body
                        if isinstance(x, ast.ClassDef) and x.name == "ContentsClient"]
    need(len(upstream_classes) == 1, "PINNED_CONTENTS_CLASS")
    upstream_namespace = {
        "__name__": "fixture_official_contents", "base64": base64,
        "quote": quote, "SessionState": object, "open": environment.mock_open,
    }
    exec(compile(ast.Module(body=upstream_classes, type_ignores=[]),
                 "PINNED_OFFICIAL_CONTENTS_CLASS", "exec"), upstream_namespace)

    fake_requests = types.ModuleType("requests")
    fake_requests.__fixture_only__ = True
    fake_requests.request = environment.request
    fake_package = types.ModuleType("colab_cli")
    fake_package.__fixture_only__ = True
    fake_package.__path__ = []
    fake_contents = types.ModuleType("colab_cli.contents")
    fake_contents.__fixture_only__ = True
    fake_contents.ContentsClient = upstream_namespace["ContentsClient"]
    previous = {name: sys.modules.get(name) for name in
                ("requests", "colab_cli", "colab_cli.contents")}
    sys.modules.update({"requests": fake_requests, "colab_cli": fake_package,
                        "colab_cli.contents": fake_contents})

    provider_tree = ast.parse(source)
    classes = [x for x in provider_tree.body
               if isinstance(x, ast.ClassDef) and x.name == "OfficialSDKProvider"]
    need(len(classes) == 1, "PINNED_PROVIDER_CLASS")
    methods = [x for x in classes[0].body
               if isinstance(x, ast.FunctionDef) and x.name in METHODS]
    need(len(methods) == 3 and {x.name for x in methods} == METHODS, "THREE_METHODS_ONLY")
    extracted = ast.ClassDef(name="OfficialSDKProvider", bases=[], keywords=[],
                             body=methods, decorator_list=[], type_params=[])
    ast.fix_missing_locations(extracted)
    phases = types.SimpleNamespace(
        _CURRENT=types.SimpleNamespace(get=lambda: environment.recorder),
        invoke=lambda phase, fn: environment.recorder.call(phase, fn),
    )
    namespace = {
        "__name__": "fixture_adapter", "base64": base64, "json": json,
        "tempfile": types.SimpleNamespace(TemporaryDirectory=environment.temporary_directory),
        "Path": environment.path_type(), "IntegrityError": IntegrityError,
        "sha256": sha, "private_protocol_module": lambda _: environment.private_module(),
        "resources": types.SimpleNamespace(require_private_profile=lambda *_: None),
        "phase_receipts": phases, "upload_diagnostics": upload_observer,
        "readback_diagnostics": observer,
    }
    try:
        exec(compile(ast.Module(body=[extracted], type_ignores=[]),
                     "FROZEN_PROVIDER_THREE_METHODS", "exec"), namespace)
        provider = object.__new__(namespace["OfficialSDKProvider"])
        provider.profile = types.SimpleNamespace(max_artifact_bytes=1 << 20)
        session = types.SimpleNamespace(url="https://fixture.invalid/" + SECRET,
                                        token=SECRET)
        provider.contents = provider._bounded_contents(session)
        return provider, previous
    except BaseException:
        restore_modules(previous)
        raise


def restore_modules(previous):
    for name, old in previous.items():
        if old is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = old


def run_variant(case, body, output, variant, source, observer, upload_observer, upstream):
    root = output / variant
    root.mkdir(mode=0o700)
    env = Environment(case, body, root)
    target = root / (JOB_ID + ".private-readback-observation-v1.json")
    if variant == "patched" and case["kind"] == "existing_output":
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            need(os.write(fd, SENTINEL) == len(SENTINEL), "SENTINEL_WRITE")
            os.fsync(fd)
        finally:
            os.close(fd)
    provider, previous_modules = extract_provider(source, env, observer, upload_observer, upstream)
    original_sink = observer._write_record
    if variant == "patched" and case["kind"] == "sink_enospc":
        def failing_sink(*_):
            raise OSError(errno.ENOSPC, SECRET + "_sink")
        observer._write_record = failing_sink
    saved_stderr = os.dup(2)
    pipe_read, pipe_write = os.pipe()
    caught = None
    try:
        os.dup2(pipe_write, 2)
        os.close(pipe_write)
        pipe_write = None
        try:
            provider.upload_private_archive(env.payload, body)
        except BaseException as exc:
            caught = exc
    finally:
        os.dup2(saved_stderr, 2)
        os.close(saved_stderr)
        if pipe_write is not None:
            os.close(pipe_write)
        observer._write_record = original_sink
        restore_modules(previous_modules)
    try:
        stderr = os.read(pipe_read, 4097)
        need(len(stderr) <= 4096 and not os.read(pipe_read, 1), "PUBLIC_STDERR_BOUND")
    finally:
        os.close(pipe_read)

    need(("RETURN" if caught is None else "RAISE") == case["result"], "ORIGINAL_OUTCOME")
    if caught is not None:
        need(type(caught).__name__ == case["error"], "ORIGINAL_ERROR_CLASS")
        if env.failure is not None:
            need(caught is env.failure, "ORIGINAL_EXCEPTION_OBJECT_PRESERVED")
        actual_errno = caught.errno if isinstance(caught, OSError) else None
        need(actual_errno == case.get("errno"), "ORIGINAL_ERRNO")
    need(len(env.puts) == case["puts"], "EXACT_PUT_RETURNS")
    expected_markers = [None] if case["puts"] == 1 else [1, 2, 3, -1]
    need([model.get("chunk") for model in env.puts] == expected_markers,
         "UNCHANGED_CHUNK_MARKERS")
    need(b"".join(base64.b64decode(model["content"]) for model in env.puts) == body,
         "EXACT_CHUNK_PAYLOAD")
    need([x for x in env.recorder.events if x[0] == "archive_put"]
         == [item for _ in range(case["puts"])
             for item in (("archive_put", "ENTER"), ("archive_put", "RETURN"))],
         "PHASE_PUT_COUNT")
    need(env.recorder.events[-2:] == [
        ("archive_readback_verify", "ENTER"),
        ("archive_readback_verify", case["result"])], "ORIGINAL_PHASE_ORDER")
    need(SECRET.encode() not in stderr, "NO_SECRET_IN_PUBLIC_STDERR")

    retention, summary, private_record = None, None, None
    if variant == "baseline":
        need(stderr == b"" and not target.exists(), "BASELINE_HAS_NO_NEW_OBSERVER")
    else:
        need(stderr.endswith(b"\n") and stderr.count(b"\n") == 1,
             "ONE_PUBLIC_OBSERVATION")
        summary = json.loads(stderr)
        need(summary["put_calls_returned"] == case["puts"]
             and summary["readback_callback_returned"] == (case["result"] == "RETURN"),
             "PUBLIC_COUNTS_AND_RESULT")
        need(summary["input_archive_sha256"] == sha(body)
             and summary["input_archive_bytes"] == len(body), "PUBLIC_INPUT_IDENTITY")
        need(summary["first_error_phase"] == case["phase"], "PREDECLARED_ERROR_PHASE")
        need(summary["http_statuses_observed"]
             == ([] if case["http"] is None else [case["http"]]), "HTTP_STATUS_OBSERVATION")
        need(summary["private_observation"]["retained"] is case["retained"],
             "PREDECLARED_RETENTION")
        for key in ("terminal_transition", "retry_authorized", "release_authorized",
                    "resume_authorized", "scientific_dispatch_authorized"):
            need(summary[key] is False, "NO_AUTHORITY_" + key)
        if caught is not None:
            need(summary["original_error"]["reason"] == case["reason"], "SAFE_REASON")
        if "observation_error" in case:
            need(summary["observation_error"]["reason"] == case["observation_error"],
                 "SINK_ERROR_RETAINED")
        if case["retained"]:
            raw = target.read_bytes()
            need(len(raw) <= 32768 and SECRET.encode() not in raw,
                 "PRIVATE_BOUNDED_NO_RESPONSE_SECRET")
            private_record = json.loads(raw)
            need(private_record["remote_request_path"] == str(STAGE / "inputs.zip"),
                 "EXACT_PRIVATE_REMOTE_PATH")
            need(private_record["put_calls_returned"] == case["puts"]
                 and private_record["readback_callback_returned"]
                 == (case["result"] == "RETURN"), "PRIVATE_COUNTS")
            need(private_record["events_truncated"] is False, "FULL_FIXED_EVENT_PREFIX")
            retention = {"bytes": len(raw), "sha256": sha(raw)}
            need(retention["bytes"] == summary["private_observation"]["bytes"]
                 and retention["sha256"] == summary["private_observation"]["sha256"],
                 "PRIVATE_READBACK_IDENTITY")
        elif case["kind"] == "existing_output":
            need(target.read_bytes() == SENTINEL, "EXISTING_FILE_NOT_OVERWRITTEN")
        else:
            need(not target.exists(), "FAILED_SINK_NO_FALSE_ARTIFACT")
    return {
        "environment": env, "summary": summary, "retention": retention,
        "exception_class": None if caught is None else type(caught).__name__,
        "exception_errno": (caught.errno if isinstance(caught, OSError) else None),
        "exception_object_preserved": caught is env.failure if env.failure is not None else None,
        "public_observation_bytes": len(stderr),
    }


def run_fixed_suite(package_root, output_root, emit, counters):
    fixtures = json.loads((package_root / "tests/FIXED_CASES.json").read_bytes())
    need(fixtures["cases_count"] == 16 and len(fixtures["expected_cases"]) == 16,
         "FIXED_CASE_COUNT")
    original = (package_root / "baseline/hepta_colab.py").read_bytes()
    patched = (package_root / "patched/hepta_colab.py").read_bytes()
    upstream = (package_root / "baseline/official_contents.py").read_bytes()
    upload, previous_upload = load_local(
        "stage_upload_diagnostics", package_root / "baseline/stage_upload_diagnostics.py")
    observer, previous_observer = load_local(
        "stage_readback_diagnostics", package_root / "patched/stage_readback_diagnostics.py")
    fixed_large = bytes(range(256)) * 3126 + bytes(range(251))
    need(len(fixed_large) == 800507, "FIXED_SYNTHETIC_ARCHIVE_LENGTH")
    try:
        for case in fixtures["expected_cases"]:
            case_root = output_root / case["id"]
            case_root.mkdir(mode=0o700)
            body = bytes(range(17)) if case["bytes"] == 17 else fixed_large
            counters["cases_started"] += 1
            emit({"kind": "CASE_ENTER", "case_id": case["id"],
                  "expected_result": case["result"], "synthetic_input_bytes": len(body),
                  "synthetic_input_sha256": sha(body)})
            results = []
            for variant, source in (("baseline", original), ("patched", patched)):
                counters["adapter_upload_attempts"] += 1
                result = run_variant(case, body, case_root, variant, source,
                                     observer, upload, upstream)
                counters["adapter_upload_calls_checked"] += 1
                results.append(result)
            baseline, changed = results
            need(baseline["environment"].wire_calls == changed["environment"].wire_calls,
                 "IDENTICAL_REQUEST_METHOD_PATH_QUERY_PAYLOAD_ORDER")
            need(baseline["environment"].recorder.events == changed["environment"].recorder.events,
                 "IDENTICAL_ORIGINAL_PHASE_EVENTS")
            need(baseline["exception_class"] == changed["exception_class"]
                 and baseline["exception_errno"] == changed["exception_errno"],
                 "IDENTICAL_ORIGINAL_ERROR")
            need(baseline["environment"].protocol_checks
                 == changed["environment"].protocol_checks, "IDENTICAL_ORIGINAL_REQUIRE_COUNT")
            counters["cases_completed"] += 1
            counters["mock_put_returns"] += 2 * case["puts"]
            counters["private_observations_retained"] += int(case["retained"])
            emit({
                "kind": "CASE_RETURN", "case_id": case["id"], "passed": True,
                "expected_result": case["result"],
                "original_exception_class": changed["exception_class"],
                "original_exception_errno": changed["exception_errno"],
                "original_exception_object_preserved": changed["exception_object_preserved"],
                "mock_put_returns_per_variant": case["puts"],
                "wire_request_sequence_equal": True, "phase_sequence_equal": True,
                "input_verification_checks_equal": True,
                "private_observation": changed["retention"],
                "public_summary": changed["summary"],
                "partial_mock_write_bytes": changed["environment"].partial_write_bytes,
                "real_network_calls": 0, "real_sdk_imports": 0, "science_calls": 0,
            })
        need(counters["cases_completed"] == 16
             and counters["adapter_upload_calls_checked"] == 32
             and counters["mock_put_returns"] == 122
             and counters["private_observations_retained"] == 14,
             "FROZEN_FINAL_COUNTS")
    finally:
        restore_modules({"stage_readback_diagnostics": previous_observer,
                         "stage_upload_diagnostics": previous_upload})
