#!/usr/bin/env python3
"""Bounded offline tests: extract three declarations, never import the router.

Only saved source and the saved 240-byte sanitized error are read. No provider
module, credentials, HTTP client, notebook or runtime is used by this test.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
BEFORE = "a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2"
AFTER = "50f2df536a9af4d8419562725e84d11a70f65fadd4a7423987b325374cc15fdd"
ACTUAL = "fe751987fadb594eccce20cd7c7a6ef97007a6aa2df92a89604236a94b671447"


def load_declarations(path, sha, wanted):
    raw = path.read_bytes()
    assert len(raw) <= 160000 and hashlib.sha256(raw).hexdigest() == sha
    tree = ast.parse(raw, filename=str(path))
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
             and n.name in wanted]
    assert {n.name for n in nodes} == set(wanted)
    assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) for x in nodes for n in ast.walk(x))
    scope = {"Path": Path, "json": json}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
    return raw, scope


def main():
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("offline test deadline")))
    signal.alarm(10)
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    started = time.monotonic()
    oldraw, old = load_declarations(ROOT / "before/hepta_compute_base.py", BEFORE,
                                   {"public_readiness_failure"})
    newraw, new = load_declarations(ROOT / "after/hepta_compute_base.py", AFTER,
                                   {"public_kaggle_http_failure", "public_readiness_failure",
                                    "RouterError", "Launcher"})
    raw = (ROOT / "ACTUAL_HTTP_ERROR.original.json").read_bytes()
    assert len(raw) == 240 and hashlib.sha256(raw).hexdigest() == ACTUAL
    actual = json.loads(raw)
    expected = {"schema": "hepta.readiness.http-failure.v1", "provider": "kaggle",
                "rpc_action": "refresh", "http_status": 401,
                "api_error_code": 401, "api_error_status": "UNAUTHENTICATED",
                "remote_effect_unknown": True}
    checks = []

    def check(name, condition):
        assert condition, name
        checks.append(name)

    project = new["public_kaggle_http_failure"]
    accept = new["public_readiness_failure"]
    check("actual refresh401 exact projection", project(actual["error"]["details"]) == expected)
    check("second public projection exact", accept(expected, "kaggle") == expected)
    check("no Colab cross-provider projection", accept(expected, "colab") is None)
    secret = "SYNTHETIC_CANARY_MUST_NOT_APPEAR"
    poisoned = actual["error"]["details"] | {
        "access_token": secret, "refresh_token": secret, "headers": {"Authorization": secret},
        "body": secret, "url": "https://example.invalid/" + secret, "message": secret,
        "required_permission": secret, "denied_permission": secret}
    value = project(poisoned)
    check("unknown raw fields dropped", value == expected)
    check("no canary in encoded output", secret not in json.dumps(value))
    check("unknown projected fields rejected", accept(expected | {"body": secret}, "kaggle") is None)
    check("projected wrong provider rejected", accept(expected | {"provider": "colab"}, "kaggle") is None)
    for key in ("http_status", "rpc_action", "remote_effect_unknown"):
        item = dict(actual["error"]["details"])
        del item[key]
        check("missing " + key, project(item) is None)
    invalid = {
        "http_status": [True, 401.0, "401", None, 99, 600, 1 << 200],
        "rpc_action": [None, 1, "submit", "refresh " + secret],
        "remote_effect_unknown": [None, 0, 1, "true"],
        "api_error_code": [False, 401.0, "401", -1, 600, float("inf")],
        "api_error_status": [None, 401, "UNAUTHENTICATED " + secret, secret],
    }
    for field, values in invalid.items():
        for index, bad in enumerate(values):
            check(f"reject {field} {index}", project(actual["error"]["details"] | {field: bad}) is None)
    network = {"schema": "hepta.readiness.failure.v1", "provider": "kaggle",
               "stage": "open", "kind": "network_timeout", "rpc_action": "quota",
               "remote_effect_unknown": False}
    colab = {"schema": "hepta.readiness.failure.v1", "provider": "colab",
             "stage": "readiness", "kind": "cached_authorization",
             "safe_code": "AUTH_VALID_CACHED_CREDENTIALS_REQUIRED"}
    for provider, record in (("kaggle", network), ("colab", colab)):
        check(provider + " old valid branch unchanged", accept(record, provider) == old["public_readiness_failure"](record, provider))
        check(provider + " old unexpected fields unchanged", accept(record | {"body": secret}, provider) == old["public_readiness_failure"](record | {"body": secret}, provider) is None)

    calls = []

    class FakeTimeout(Exception):
        pass

    def fake_run(argv, **kwargs):
        assert argv == ["/not-a-real-home/.local/bin/hepta-kaggle-account", "qiqian", "batch", "quota"]
        assert kwargs["stdin"] == -3 and kwargs["timeout"] == 90
        calls.append(tuple(argv))
        return SimpleNamespace(stdout=raw, stderr=b"", returncode=1)

    new["subprocess"] = SimpleNamespace(run=fake_run, TimeoutExpired=FakeTimeout, PIPE=-1, DEVNULL=-3)
    try:
        new["Launcher"].call(SimpleNamespace(home=Path("/not-a-real-home")), "kaggle", "qiqian", ["batch", "quota"])
    except new["RouterError"] as exc:
        check("actual CLI error code retained", exc.code == "HTTP_ERROR")
        check("launcher emits only diagnostic", exc.details == {"readiness_failure": expected})
        check("evaluator accepts exact diagnostic", accept(exc.details["readiness_failure"], "kaggle") == expected)
    else:
        raise AssertionError("HTTP error must still fail")
    check("one fake launcher observation", len(calls) == 1)
    check("source before unchanged", (ROOT / "before/hepta_compute_base.py").read_bytes() == oldraw)
    check("source after unchanged", (ROOT / "after/hepta_compute_base.py").read_bytes() == newraw)
    signal.alarm(0)
    print(json.dumps({"schema": "ndu.kaggle-http-projection.offline-test.v1", "passed": True,
                      "checks": checks, "check_count": len(checks),
                      "provider_calls": 0, "credential_reads": 0, "runtime_operations": 0,
                      "router_imported": False, "elapsed_seconds": time.monotonic() - started,
                      "before_sha256": BEFORE, "after_sha256": AFTER}, sort_keys=True))


if __name__ == "__main__":
    main()
