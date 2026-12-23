"""Offline audit/_open integration. No DNS, sockets, TLS, framework, or model."""
import csv
import io
import json
import sys
import time
from urllib.parse import urlsplit
import zipfile

FIXED_URL = "https://pypi.nvidia.com/nx-cugraph-cu13/nx_cugraph_cu13-26.6.0-py3-none-any.whl"
FIXTURE_BODY = b"fixture"
CASE_PLAN = (
    ("old_imported_reproduces_failure", "old", "provenance_imported", "record", "official_provenance_https_host"),
    ("new_preimport_record", "new", "provenance_before_import", "record", None),
    ("new_imported_record", "new", "provenance_imported", "record", None),
    ("new_postabi_record", "new", "provenance_abi", "record", None),
    ("dependencies_closed", "new", "dependencies", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("abi_closed", "new", "abi", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("meta_closed", "new", "meta", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("load_checkpoint_scope", "new", "load", "record", "unapproved_download_redirect"),
    ("ready_closed", "new", "ready", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("generate_closed", "new", "generate", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("done_closed", "new", "done", "record", "undeclared_full_inference_operation:socket.getaddrinfo"),
    ("same_host_other_path", "new", "provenance_imported", "other_path", "fixed_official_https_authority"),
    ("same_host_query", "new", "provenance_imported", "query", "fixed_official_https_authority"),
    ("redirect_still_rejected", "new", "provenance_imported", "redirect", "official_wheel_redirect_rejected"),
    ("dns_port_80_rejected", "new", "provenance_imported", "port", "https_download_port"),
    ("unreviewed_host", "new", "provenance_imported", "other_host", "fixed_official_https_authority"),
    ("nvidia_subdomain", "new", "provenance_imported", "subdomain", "fixed_official_https_authority"),
    ("original_pypi_host_retained", "new", "provenance_imported", "pypi", None),
)


def need(ok, message):
    if not ok:
        raise AssertionError(message)


class AuditHarness:
    def __init__(self):
        self.active, self.synthetic_dns = None, False
        self.real_operation_attempts, self.deliberate_dns_events = [], 0

    def audit(self, event, args):
        if event == "socket.getaddrinfo" and self.synthetic_dns and self.active is not None:
            self.deliberate_dns_events += 1
            return self.active.audit(event, args)
        if event in {"socket.__new__", "socket.getaddrinfo", "socket.connect", "socket.connect_ex",
                     "subprocess.Popen", "os.system", "os.posix_spawn", "os.posix_spawnp", "os.exec"}:
            self.real_operation_attempts.append(event)
            raise RuntimeError("offline_real_operation_forbidden:" + event)

    def dns(self, host, port):
        need(not self.synthetic_dns and self.active is not None, "single_deliberate_event")
        self.synthetic_dns = True
        try:
            sys.audit("socket.getaddrinfo", host, port, 0, 1, 0)
        finally:
            self.synthetic_dns = False


class Response:
    status = 200

    def __init__(self, url, body):
        self.url, self.stream = url, io.BytesIO(body)
        self.headers = {"Content-Length": str(len(body)), "Content-Encoding": "identity"}

    def geturl(self):
        return self.url

    def read(self, size):
        return self.stream.read(size)

    def close(self):
        self.stream.close()


class Opener:
    def __init__(self, harness, body):
        self.harness, self.body, self.calls = harness, body, 0

    def open(self, request, timeout):
        need(timeout > 0, "positive_fixture_timeout")
        self.calls += 1
        parsed = urlsplit(request.full_url)
        self.harness.dns(parsed.hostname, parsed.port or 443)
        return Response(request.full_url, self.body)


class Distribution:
    metadata, version = {"Name": "nx-cugraph-cu13"}, "26.6.0"

    def read_text(self, name):
        need(name == "WHEEL", "fixture_reads_only_wheel_tag")
        return "Wheel-Version: 1.0\nTag: py3-none-any\n"


def policy(kind, phase):
    obj = kind.__new__(kind)
    obj.phase, obj.pending_spawn, obj.spawn_backends = phase, {}, []
    obj.violations, obj.process_attempts, obj.network_attempts = [], [], []
    obj.sources, obj.binaries, obj.events = {}, {}, []
    obj.record = obj.events.append
    return obj


def run(wheels, old, new, wheel_path, output, record, harness, deadline):
    need(new.InferencePolicy.OFFICIAL_HOSTS == old.InferencePolicy.OFFICIAL_HOSTS | {"pypi.nvidia.com"},
         "exact_one_host_delta")
    need(old.InferencePolicy.PHASES == new.InferencePolicy.PHASES and
         old.InferencePolicy.PROVENANCE == new.InferencePolicy.PROVENANCE, "unchanged_phases")
    need(wheels.NVIDIA_FIXED_WHEEL["url"] == FIXED_URL, "same_reviewed_url")
    body = wheel_path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names = [n for n in archive.namelist() if n.endswith(".dist-info/RECORD") and n.count("/") == 1]
        need(len(names) == 1, "independent_record_selection")
        reference_record = archive.read(names[0])
    reference_rows = list(csv.reader(io.StringIO(reference_record.decode())))
    totals = {"accepted": 0, "rejected": 0, "fixture_opener_calls": 0,
              "complete_official_record_verifications": 0, "fixture_body_bytes": 0}
    for index, (name, version, phase, mode, expected) in enumerate(CASE_PLAN):
        need(time.monotonic() < deadline, "unit_absolute_case_deadline")
        p = policy((old if version == "old" else new).InferencePolicy, phase)
        harness.active = p
        events, error, answer = [], None, None
        official = wheels.OfficialWheels(output / ("%02d_%s" % (index, name)), deadline, events.append)
        opener = Opener(harness, FIXTURE_BODY if mode == "pypi" else body)
        official.opener = opener
        try:
            if mode == "record":
                value = official.record(Distribution())
                need(value["receipt"]["full_sha_verified"] is True, "whole_official_fixture_verified")
                need((official.output / "nx-cugraph-cu13.RECORD").read_bytes() == reference_record and
                     len(value["rows"]) == len(reference_rows), "independent_zip_record_bytes")
                answer = value["receipt"]
                totals["complete_official_record_verifications"] += 1
            elif mode == "redirect":
                wheels.NoRedirect().redirect_request(None, None, 302, "Found", {}, FIXED_URL)
            elif mode == "port":
                harness.dns("pypi.nvidia.com", 80)
            else:
                urls = {"other_path": "https://pypi.nvidia.com/nx-cugraph-cu13/other.whl",
                        "query": FIXED_URL + "?extra=1",
                        "other_host": "https://unreviewed.invalid/file.whl",
                        "subdomain": "https://child.pypi.nvidia.com/file.whl",
                        "pypi": "https://pypi.org/pypi/example/1/json"}
                response, size, row = official._open(urls[mode], 1024)
                received = b"".join(official._body(response, size, row))
                need(mode == "pypi" and received == FIXTURE_BODY, "original_authority_body")
                answer = {"bytes": len(received)}
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
        finally:
            harness.active = None
        passed = ((expected is None and error is None) or
                  (expected is not None and error is not None and error["message"] == expected))
        if expected is None:
            passed = passed and not p.violations
        else:
            passed = passed and official.wire_bytes == 0
        totals["accepted" if expected is None else "rejected"] += 1
        totals["fixture_opener_calls"] += opener.calls
        totals["fixture_body_bytes"] += official.wire_bytes
        record({"index": index, "name": name, "policy": version, "phase": phase, "mode": mode,
                "expected_error": expected, "observed_error": error, "passed": bool(passed),
                "answer": answer, "http_attempts": official.requests, "fixture_opener_calls": opener.calls,
                "audit_violations": p.violations, "allowed_network_events": p.network_attempts,
                "fixture_scope_only": True})
        need(passed, "fixed_case_failed:" + name)
    need(totals == {"accepted": 4, "rejected": 14, "fixture_opener_calls": 12,
                   "complete_official_record_verifications": 3, "fixture_body_bytes": 459901},
         "fixed_total_work")
    need(harness.deliberate_dns_events == 13 and not harness.real_operation_attempts,
         "bounded_synthetic_audit_no_real_network")
    need(time.monotonic() < deadline, "unit_complete_before_deadline")
    return totals
