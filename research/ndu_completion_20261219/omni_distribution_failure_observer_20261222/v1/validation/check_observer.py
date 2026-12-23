"""Six offline failure-observation cases; no provider or wheel download."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--self-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    own = identity(Path(__file__).resolve())
    need(own["sha256"] == args.self_sha256, "self_identity")
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_no_site_no_bytecode")
    need(sys.flags.optimize == 0 and __debug__, "assertions_enabled")
    need(args.source.is_absolute() and args.source.resolve() == args.source
         and args.output.is_absolute() and args.output.resolve() == args.output
         and not args.output.exists() and args.output != args.source
         and args.output not in args.source.parents and args.source not in args.output.parents,
         "fresh_separate_output")
    freeze = args.source / "SOURCE_FREEZE.json"
    need(identity(freeze)["sha256"] == args.freeze_sha256, "source_freeze")
    frozen = json.loads(freeze.read_bytes())
    before = {p.name: identity(p) for p in args.source.iterdir() if p.is_file()}
    need(not any(p.is_symlink() or not p.is_file() for p in args.source.iterdir())
         and before == frozen["files"] | {"SOURCE_FREEZE.json": identity(freeze)}, "closed_source")
    python_before = identity(Path(sys.executable).resolve())
    args.output.mkdir()
    actual_network_calls = 0

    def no_network(*unused, **kwargs):
        nonlocal actual_network_calls
        actual_network_calls += 1
        raise RuntimeError("network_forbidden_in_fixture")

    urllib.request.urlopen = no_network
    urllib.request.OpenerDirector.open = no_network
    sys.path.insert(0, str(args.source))
    from official_wheels import OfficialWheels
    from loaded_closure import LoadedClosure

    url = "https://pypi.org/pypi/synthetic-observer-fixture/1.0/json"
    rows = []
    fake_open_calls = 0

    class Opener:
        def __init__(self, value):
            self.value = value

        def open(self, request, timeout):
            nonlocal fake_open_calls
            fake_open_calls += 1
            if isinstance(self.value, BaseException):
                raise self.value
            return self.value

    class Response(io.BytesIO):
        status = 200

        def __init__(self, encoding="identity"):
            super().__init__(b"abc")
            self.headers = {"Content-Length": "3", "Content-Encoding": encoding}

        def geturl(self):
            return url

    def wheels(value):
        obj = OfficialWheels.__new__(OfficialWheels)
        obj.opener = Opener(value)
        obj.deadline = started + 30
        obj.requests, obj.wire_bytes = [], 0
        return obj

    for name, error, status in (
        ("http_404", urllib.error.HTTPError(url, 404, "Not Found", {}, None), 404),
        ("transport_reset", ConnectionResetError("x" * 3000), None),
    ):
        obj = wheels(error)
        caught = None
        try:
            obj._open(url, 1024)
        except BaseException as exc:
            caught = exc
        need(caught is error and len(obj.requests) == 1, name + "_same_exception_one_attempt")
        row = obj.requests[0]
        need(row["state"] == "open_failed" and row["http_status"] == status
             and row["content_length"] is None and row["body_bytes"] == 0
             and row["url"] == url and row["error_type"] == type(error).__name__
             and len(row["error_message"]) <= 2048, name + "_retained_attempt")
        rows.append({"case": name, "passed": True, "attempt": row})

    obj = wheels(RuntimeError("must_not_open"))
    obj.requests = [{"fixture_prior_attempt": i} for i in range(256)]
    count = fake_open_calls
    try:
        obj._open(url, 1024)
    except ValueError as exc:
        need(str(exc) == "official_admission_deadline_or_request_cap", "attempt_cap_reason")
    else:
        raise ValueError("attempt_cap_not_enforced")
    need(fake_open_calls == count and len(obj.requests) == 256, "attempt_cap_before_open")
    rows.append({"case": "all_attempts_count_toward_original_cap", "passed": True})

    response = Response("gzip")
    obj = wheels(response)
    try:
        obj._open(url, 1024)
    except ValueError as exc:
        need(str(exc) == "official_complete_http_response", "unchanged_header_gate")
    else:
        raise ValueError("invalid_encoding_accepted")
    need(response.closed and obj.requests[0]["state"] == "headers_rejected"
         and obj.requests[0]["http_status"] == 200, "header_rejection_retained_and_closed")
    rows.append({"case": "header_rejection", "passed": True, "attempt": obj.requests[0]})

    response = Response()
    obj = wheels(response)
    need(obj._small(url, 1024) == b"abc", "success_exact_body")
    need(response.closed and obj.wire_bytes == 3 and obj.requests[0]["body_bytes"] == 3
         and obj.requests[0]["state"] == "body_complete"
         and obj.requests[0]["content_length"] == 3, "success_unchanged_accounting")
    rows.append({"case": "successful_body", "passed": True, "attempt": obj.requests[0]})

    fixture = args.output / "fixture" / "dist-packages" / "google" / "__init__.py"
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b"# synthetic owner observation fixture\n")

    class Distribution:
        def __init__(self, name, version):
            self.metadata, self.version = {"Name": name}, version

    first = Distribution("first_namespace", "1.0")
    second = Distribution("failing_owner", "0.0.local")
    owner = LoadedClosure.__new__(LoadedClosure)
    owner.known, owner.trusted = {}, {}
    owner.owner_index = {str(fixture): {"first-namespace": first, "failing-owner": second}}
    owner.output = args.output
    owner.observation_bytes = owner.diagnostic_reserved_bytes = 0
    owner.module_rejections, owner.diagnostic_errors = [], []
    owner.module_snapshots = []
    owner_calls = []
    error = urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    def distribution(dist, fetch=True):
        owner_calls.append(dist.metadata["Name"])
        if dist is second:
            raise error

    owner.distribution = distribution
    context = {"label": "fixture_imports", "module_name": "google",
               "original_filename": str(fixture), "active_distribution_owner": {"stale": True}}
    try:
        owner._loaded(str(fixture), True, context)
    except BaseException as exc:
        need(exc is error, "owner_original_exception")
        owner._record_module_rejection(context, exc)
    else:
        raise ValueError("owner_failure_not_propagated")
    saved = json.loads((args.output / "fixture_imports.rejection.json").read_bytes())
    expected = [{"name": "first-namespace", "version": "1.0"},
                {"name": "failing-owner", "version": "0.0.local"}]
    need(context["distribution_owners"] == saved["distribution_owners"] == expected
         and saved["active_distribution_owner"] == expected[1]
         and owner_calls == ["first_namespace", "failing_owner"]
         and owner.diagnostic_errors == [], "exact_owner_and_failure_persisted")
    rows.append({"case": "exact_failed_owner_context", "passed": True, "rejection": saved})

    after = {p.name: identity(p) for p in args.source.iterdir() if p.is_file()}
    need(before == after and identity(Path(__file__).resolve()) == own
         and identity(Path(sys.executable).resolve()) == python_before, "final_identity")
    need(len(rows) == 6 and fake_open_calls == 4 and actual_network_calls == 0, "fixed_work")
    need(time.monotonic() - started < 30, "fixed_deadline")
    result = {"schema": "hepta.omni.distribution-observer.offline-tests.v1", "passed": True,
              "cases": rows, "fake_open_calls": fake_open_calls, "actual_network_calls": 0,
              "provider_calls": 0, "model_calls": 0, "source_before": before, "source_after": after,
              "python_before": python_before, "python_after": identity(Path(sys.executable).resolve()),
              "scope": "Actual observation/error code with synthetic HTTP and namespace owners only."}
    with (args.output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        stream.write("\n")
    print(json.dumps({"passed": True, "cases": 6, "fake_open_calls": 4, "actual_network_calls": 0}))


if __name__ == "__main__":
    main()
