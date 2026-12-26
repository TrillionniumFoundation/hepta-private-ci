#!/usr/bin/env python3
"""Fixed offline diagnostic-contract checks; no SDK/provider import or network."""
from __future__ import annotations
import argparse
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import ssl
import types
import traceback
import urllib.error
import urllib.request

EXPECTED = {
  "colab_manage.py": "fc8976def311ee9a5cbee4b8ba6522ccd3d8a4715fdb40e8c5dcf372ba341053",
  "kaggle_ordinary_transport.py": "bebf9c3f574749a857fb648d7cf4cb756d3db2ad8fe895f47d9385ee04b0db5f",
  "kaggle_sunfo_transport.py": "2210948aa27c42c626272ba13e85b43fbc632d96fb3ec44036f52208c216b1ea",
  "hepta_compute_base.py": "a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2"
}
SECRET = "SYNTHETIC-PRIVATE-URL-AND-TOKEN-MUST-NOT-ESCAPE"


def compiled_nodes(text, names, namespace, class_methods=None):
    original = ast.parse(text)
    selected = []
    for name in names:
        choices = [node for node in original.body
                   if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name]
        if len(choices) != 1:
            raise ValueError("Unique retained source definition required")
        node = choices[0]
        if isinstance(node, ast.ClassDef) and class_methods is not None and name in class_methods:
            wanted = class_methods[name]
            methods = [item for item in node.body
                       if isinstance(item, ast.FunctionDef) and item.name in wanted]
            if {item.name for item in methods} != set(wanted):
                raise ValueError("Exact retained source methods required")
            node = ast.ClassDef(name=node.name, bases=node.bases, keywords=node.keywords,
                                body=methods, decorator_list=node.decorator_list,
                                type_params=getattr(node, "type_params", []))
        selected.append(node)
    tree = ast.Module(body=[ast.ImportFrom(module="__future__",
                      names=[ast.alias(name="annotations")], level=0), *selected], type_ignores=[])
    exec(compile(ast.fix_missing_locations(tree), "<retained-offline-subset>", "exec"), namespace)


class AuthRequired(Exception):
    pass


class IntegrityError(Exception):
    pass


class AuthFailure(Exception):
    pass


class BootstrapError(Exception):
    pass


class ResourceProfileError(Exception):
    pass


class ContractError(Exception):
    pass


class ContinuationError(Exception):
    pass


class Recorder:
    def __init__(self, root):
        root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.root = root
        self.rows = []
        self.stream = (root / "CASES.jsonl").open("xb")
        self.observations = (root / "RAW_RETURNS.jsonl").open("xb")
        self.observation_count = 0
        self.current_case = None

    def retain(self, role, value):
        self.observation_count += 1
        record = {"sequence": self.observation_count, "case": self.current_case,
                  "role": role, "value": value}
        data = json.dumps(record, sort_keys=True, allow_nan=False).encode() + b"\n"
        self.observations.write(data)
        self.observations.flush()
        os.fsync(self.observations.fileno())

    def begin(self, name):
        self.current_case = name
        self.retain("case_intent", {"name": name})

    def check(self, name, actual, okay):
        row = {"name": name, "actual": actual, "passed": bool(okay)}
        encoded = json.dumps(row, sort_keys=True, allow_nan=False).encode() + b"\n"
        self.stream.write(encoded)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.rows.append(row)
        if not okay:
            raise AssertionError("Frozen offline diagnostic case failed: " + name)

    def close(self):
        first_error = None
        for stream in (self.stream, self.observations):
            try:
                stream.close()
            except BaseException as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sources = {}
    for name, expected in EXPECTED.items():
        data = (args.source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Frozen candidate source SHA mismatch: " + name)
        sources[name] = data.decode("utf-8")
    rec = Recorder(args.output)
    failure = None
    try:
        colab = {
            "argparse": argparse, "io": io, "json": json, "re": re,
            "redirect_stdout": contextlib.redirect_stdout,
            "redirect_stderr": contextlib.redirect_stderr,
            "nullcontext": contextlib.nullcontext,
            "os": types.SimpleNamespace(umask=lambda _value: 0),
            "logging": types.SimpleNamespace(CRITICAL=50, disable=lambda _value: None),
            "resources": types.SimpleNamespace(NAMES=(), LEGACY="legacy",
                                               ResourceProfileError=ResourceProfileError),
            "stale_bound": types.SimpleNamespace(ContractError=ContractError),
            "ContinuationError": ContinuationError, "BootstrapError": BootstrapError,
            "AuthFailure": AuthFailure, "AuthRequired": AuthRequired,
            "IntegrityError": IntegrityError, "VALID_ACCELERATORS": frozenset({"NONE", "T4"}),
            "canonical": lambda value: json.dumps(value, sort_keys=True).encode(),
        }
        compiled_nodes(sources["colab_manage.py"], ["safe_bootstrap_failure", "main"], colab)
        colab_cases = [
            ("C01_timeout", type("ReadTimeout", (Exception,), {})(SECRET), "network_timeout", None),
            ("C02_tls", ssl.SSLError(SECRET), "tls_failure", None),
            ("C03_cached_auth", AuthRequired("AUTH_KEYRING_LOCKED"), "cached_authorization", "AUTH_KEYRING_LOCKED"),
            ("C04_cached_private", AuthRequired(SECRET), "cached_authorization", None),
            ("C05_account_identity", IntegrityError("account_identity_request_failed"),
             "account_identity", "account_identity_request_failed"),
            ("C06_unknown_private", RuntimeError(SECRET), "unclassified", None),
        ]
        for name, error, kind, safe_code in colab_cases:
            rec.begin(name)
            def fail_backend(*_args, error=error, **_kwargs):
                raise error
            colab["Backend"] = fail_backend
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = colab["main"](["--state-dir", "/not-used", "inventory"])
            rec.retain("colab_main_raw_return", {"returncode": rc, "stdout_utf8": output.getvalue(),
                       "stdout_hex": output.getvalue().encode().hex()})
            actual = json.loads(output.getvalue())
            rec.retain("colab_main_parsed_return", actual)
            diagnostic = actual.get("failure_diagnostic", {})
            rec.check(name, {"rc": rc, "result": actual},
                      rc == 2 and actual.get("error_code") == "BOOTSTRAP_OPERATION_FAILED"
                      and diagnostic.get("stage") == "backend_construction"
                      and diagnostic.get("kind") == kind and diagnostic.get("safe_code") == safe_code
                      and SECRET not in output.getvalue())

        for name, command, expected_stage in (
                ("C07_inventory_phase", "inventory", "inventory"),
                ("C08_readiness_phase", "readiness", "readiness")):
            rec.begin(name)
            def stage_failure():
                raise RuntimeError(SECRET)
            colab["Backend"] = lambda *_args, **_kwargs: types.SimpleNamespace(
                inventory=stage_failure, close=lambda: None)
            colab["Journal"] = lambda _path: object()
            colab["Manager"] = lambda _journal, _backend: types.SimpleNamespace(readiness=stage_failure)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = colab["main"](["--state-dir", "/not-used", command])
            rec.retain("colab_main_raw_return", {"returncode": rc, "stdout_utf8": output.getvalue(),
                       "stdout_hex": output.getvalue().encode().hex()})
            actual = json.loads(output.getvalue())
            rec.retain("colab_main_parsed_return", actual)
            rec.check(name, {"rc": rc, "result": actual},
                      rc == 2 and actual.get("error_code") == "BOOTSTRAP_OPERATION_FAILED"
                      and actual["failure_diagnostic"]["stage"] == expected_stage
                      and actual["failure_diagnostic"]["kind"] == "unclassified"
                      and SECRET not in output.getvalue())

        kaggle = {"json": json, "urllib": urllib, "base64": __import__("base64"),
                  "scrub": lambda value: value, "MAX_RESPONSE_BYTES": 16777216,
                  "sdk_payload": lambda _action, _values: {},
                  "RPC": {action: ("fixture.Service", "Method", "", "")
                          for action in ("refresh", "introspect", "quota")},
                  "API_ORIGIN": "https://fixture.invalid",
                  "safe_http_error_diagnostics": lambda _error, _action: {}}
        methods = {"KaggleTransport": {"_request"}}
        compiled_nodes(sources["kaggle_ordinary_transport.py"],
                       ["AdapterError", "RemoteError", "safe_transport_failure", "KaggleTransport"],
                       kaggle, methods)
        second = dict(kaggle)
        compiled_nodes(sources["kaggle_sunfo_transport.py"],
                       ["AdapterError", "RemoteError", "safe_transport_failure", "KaggleTransport"],
                       second, methods)
        for definition in ("safe_transport_failure", "KaggleTransport"):
            def source_ast(text):
                root = ast.parse(text)
                node = next(item for item in root.body
                            if isinstance(item, (ast.FunctionDef, ast.ClassDef)) and item.name == definition)
                if isinstance(node, ast.ClassDef):
                    node.body = [item for item in node.body
                                 if isinstance(item, ast.FunctionDef) and item.name == "_request"]
                return ast.dump(node, include_attributes=False)
            if source_ast(sources["kaggle_ordinary_transport.py"]) != source_ast(sources["kaggle_sunfo_transport.py"]):
                raise ValueError("Both installed Kaggle branches must use identical diagnostic logic")

        class Response:
            headers = {"Content-Type": "application/json"}
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, _limit):
                return b"{"

        kaggle_cases = [
            ("K01_dns", urllib.error.URLError(socket.gaierror(-3, SECRET)), "quota", False, "dns_failure", -3),
            ("K02_timeout", urllib.error.URLError(TimeoutError(SECRET)), "introspect", False, "network_timeout", None),
            ("K03_os", OSError(13, SECRET), "quota", False, "os_error", 13),
            ("K04_json", None, "quota", False, "json_decode", None),
            ("K05_url_private", urllib.error.URLError(SECRET), "quota", False, "url_error", None),
            ("K06_refresh_unknown", TimeoutError(SECRET), "refresh", True, "network_timeout", None),
        ]
        kaggle_rows = []
        for name, error, action, mutation, kind, number in kaggle_cases:
            rec.begin(name)
            transport = object.__new__(kaggle["KaggleTransport"])
            transport.token, transport.basic, transport.timeout = None, None, 45
            def open_stub(*_args, error=error, **_kwargs):
                if error is not None:
                    raise error
                return Response()
            transport.opener = types.SimpleNamespace(open=open_stub)
            try:
                transport._request(action, {}, mutation=mutation)
                raise AssertionError("Expected fixed transport refusal")
            except kaggle["RemoteError"] as caught:
                actual = caught.as_dict()
                rec.retain("kaggle_request_raw_refusal", actual)
            diagnostic = actual["details"]["failure_diagnostic"]
            encoded = json.dumps(actual)
            rec.check(name, actual, actual["code"] == "TRANSPORT_ERROR"
                      and diagnostic["kind"] == kind and diagnostic.get("errno") == number
                      and diagnostic["rpc_action"] == action
                      and diagnostic["stage"] == ("decode" if error is None else "open")
                      and diagnostic["remote_effect_unknown"] is mutation
                      and actual["details"]["remote_effect_unknown"] is mutation
                      and SECRET not in encoded)
            kaggle_rows.append(actual)

        router = {"Path": Path, "json": json, "re": re,
                  "now": lambda: "offline-no-clock-claim"}
        compiled_nodes(sources["hepta_compute_base.py"],
                       ["RouterError", "public_readiness_failure", "Launcher", "Router"],
                       router, {"Launcher": {"__init__", "call"}, "Router": {"probe"}})
        public = router["public_readiness_failure"]
        cd = {"schema": "hepta.readiness.failure.v1", "provider": "colab",
              "stage": "backend_construction", "kind": "network_timeout"}
        kd = kaggle_rows[-1]["details"]["failure_diagnostic"]
        gate_cases = [
            ("G01_colab", cd, "colab", cd),
            ("G02_kaggle", kd, "kaggle", kd),
            ("G03_extra_private", {**cd, "message": SECRET}, "colab", None),
            ("G04_wrong_provider", cd, "kaggle", None),
            ("G05_invalid_enum", {**cd, "kind": {"private": SECRET}}, "colab", None),
            ("G06_bool_errno", {**kd, "errno": True}, "kaggle", None),
        ]
        for name, value, provider, expected in gate_cases:
            rec.begin(name)
            actual = public(value, provider)
            rec.retain("projection_raw_return", actual)
            rec.check(name, actual, actual == expected and SECRET not in json.dumps(actual))

        def launch_error(provider, argv, payload):
            calls = []
            def run_stub(command, **kwargs):
                calls.append({"argv": command, "timeout": kwargs["timeout"]})
                returned = types.SimpleNamespace(stdout=json.dumps(payload).encode(), stderr=b"", returncode=2)
                rec.retain("injected_provider_raw_return", {"provider": provider, "args": argv,
                           "stdout_hex": returned.stdout.hex(), "stderr_hex": returned.stderr.hex(),
                           "returncode": returned.returncode})
                return returned
            router["subprocess"] = types.SimpleNamespace(run=run_stub, PIPE=-1, DEVNULL=-3,
                                                         TimeoutExpired=type("TimeoutExpired", (Exception,), {}))
            launcher = router["Launcher"]("/owned-fixture")
            try:
                launcher.call(provider, "qiqian", argv)
                raise AssertionError("Expected fixed launcher refusal")
            except router["RouterError"] as caught:
                rec.retain("launcher_raw_refusal", {"type": type(caught).__name__,
                           "code": caught.code, "details": caught.details, "calls": calls})
                return caught, calls

        rec.begin("L01_colab")
        error_c, calls_c = launch_error("colab", ["manage", "inventory"],
                    {"status": "blocked", "error_code": "BOOTSTRAP_OPERATION_FAILED", "failure_diagnostic": cd})
        rec.check("L01_colab", {"code": error_c.code, "details": error_c.details, "calls": calls_c},
                  error_c.code == "BOOTSTRAP_OPERATION_FAILED" and error_c.details == {"readiness_failure": cd}
                  and len(calls_c) == 1 and calls_c[0]["timeout"] == 90)
        rec.begin("L02_kaggle")
        error_k, calls_k = launch_error("kaggle", ["batch", "quota"],
                                      {"ok": False, "error": kaggle_rows[-1]})
        rec.check("L02_kaggle", {"code": error_k.code, "details": error_k.details, "calls": calls_k},
                  error_k.code == "TRANSPORT_ERROR" and error_k.details == {"readiness_failure": kd}
                  and len(calls_k) == 1)
        rec.begin("L03_legacy_cursor")
        log_error, _ = launch_error("kaggle", ["batch", "logs"],
                    {"ok": False, "error": {"code": "LOG_REPLACED", "details": {"next_cursor": "fixture:7"}}})
        rec.check("L03_legacy_cursor", {"code": log_error.code, "details": log_error.details},
                  log_error.code == "LOG_REPLACED" and log_error.details == {"next_cursor": "fixture:7"})

        for name, provider, cause in (("L04_probe_colab", "colab", error_c),
                                     ("L05_probe_kaggle", "kaggle", error_k)):
            rec.begin(name)
            instance = object.__new__(router["Router"])
            instance.store = types.SimpleNamespace(account_lock=lambda *_args, **_kwargs: contextlib.nullcontext())
            attempts = []
            def refuse(*call_args, **_kwargs):
                attempts.append(call_args)
                raise cause
            instance.launcher = types.SimpleNamespace(call=refuse)
            actual = instance.probe(provider, "qiqian", "T4", 20, "offline")
            rec.retain("probe_raw_return", {"result": actual, "attempted_calls": attempts})
            rec.check(name, actual, actual["ready"] is False and actual["authenticated"] is False
                      and actual["blockers"] == [cause.code]
                      and actual["failure_diagnostic"] == cause.details["readiness_failure"]
                      and len(attempts) == 1)
        rec.begin("L06_bad_diagnostic_original_failure")
        malformed, _ = launch_error("colab", ["manage", "inventory"],
                    {"status": "blocked", "error_code": "BOOTSTRAP_OPERATION_FAILED",
                     "failure_diagnostic": {**cd, "safe_code": {"private": SECRET}}})
        rec.check("L06_bad_diagnostic_original_failure", {"code": malformed.code, "details": malformed.details},
                  malformed.code == "BOOTSTRAP_OPERATION_FAILED" and malformed.details == {})
        if len(rec.rows) != 26:
            raise AssertionError("Fixed case count mismatch")
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "completed_rows": len(rec.rows),
                   "traceback": traceback.format_exc()}
        rec.retain("qualification_error_before_finalization", failure)
        raise
    finally:
        result = {"schema": "cloud-readiness-diagnostics.offline.v1", "source_sha256": EXPECTED,
                  "case_count": len(rec.rows), "passed": failure is None and len(rec.rows) == 26,
                  "failure": failure, "observation_count": rec.observation_count,
                  "network_calls": 0, "official_entry_invocations": 0,
                  "credential_reads": 0, "resource_allocations": 0, "science_runs": 0,
                  "scope": "Actual retained source subsets with synthetic injected outcomes only"}
        try:
            data = json.dumps(result, sort_keys=True, allow_nan=False).encode() + b"\n"
            with (args.output / "RESULT.json").open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            rec.close()


if __name__ == "__main__":
    main()
