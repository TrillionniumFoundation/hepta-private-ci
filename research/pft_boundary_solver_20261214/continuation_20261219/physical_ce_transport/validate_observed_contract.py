"""Offline compatibility checks for the exact observed installed Colab sources.

This script never runs the installed wrapper, imports an SDK, connects a provider,
reads a real job ledger, or executes a remote wrapper. All mutable fixtures are
created under /tmp and all provider calls are in-memory test doubles.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import types

import supervise as transport


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def load_module(path, name, expected, saved):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == expected, "source hash mismatch: " + path.name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    saved[name] = sys.modules.get(name)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def validate(source_root, protocol):
    started = time.monotonic()
    sources, raw_sources = {}, {}
    for name, digest in protocol["runtime_source_sha256"].items():
        raw = transport.regular_bytes(source_root / name, 262144)
        check(transport.sha(raw) == digest, "unreviewed observed source")
        raw_sources[name] = raw
        sources[name] = {"bytes": len(raw), "sha256": digest}
    wrapper = transport.regular_bytes(source_root / "hepta-colab-account.sh", 16384)
    check(transport.sha(wrapper) == protocol["runtime_bootstrap"]["wrapper"]["sha256"], "bootstrap snapshot mismatch")
    saved, checks = {}, []
    try:
        for name in ("resource_profiles.py", "colab_private_protocol.py"):
            tree = ast.parse(raw_sources[name])
            for node in tree.body:
                check(isinstance(node, (ast.Expr, ast.Import, ast.ImportFrom, ast.Assign,
                                        ast.FunctionDef, ast.ClassDef)), "unexpected support-module top-level statement")
                if isinstance(node, ast.Expr):
                    check(isinstance(node.value, ast.Constant) and isinstance(node.value.value, str),
                          "top-level support-module call")
                if isinstance(node, ast.Assign):
                    check(not any(isinstance(x, ast.Call) for x in ast.walk(node.value)),
                          "top-level support-module initializer call")
            checks.append(name + ": no top-level provider, file or execution calls")
        private = load_module(source_root / "colab_private_protocol.py", "colab_private_protocol",
                              sources["colab_private_protocol.py"]["sha256"], saved)
        resources = load_module(source_root / "resource_profiles.py", "_pft_observed_resources",
                                sources["resource_profiles.py"]["sha256"], saved)
        adapter = load_module(source_root / "hepta_colab.py", "_pft_observed_adapter",
                              sources["hepta_colab.py"]["sha256"], saved)
        profile = adapter.Profile(name="SYNTHETIC_ONLY", session_name="SYNTHETIC",
            state_file="/SYNTHETIC_ONLY/unused.json", endpoint="SYNTHETIC_ENDPOINT",
            kernel_id="SYNTHETIC_KERNEL", session_id="SYNTHETIC_SESSION")
        check(resources.from_record({"intent": {}})["name"] == resources.LEGACY, "legacy default changed")
        check(resources.verify_profile({"intent": {}}, profile)["name"] == resources.LEGACY,
              "legacy fixed profile rejected")
        explicit = resources.contract(resources.LEGACY)
        check(resources.verify_profile({"intent": {"resource_profile": resources.LEGACY},
            "resource_contract": explicit, "bound_resource_contract_sha256": explicit["sha256"]}, profile) == explicit,
            "explicit original legacy contract rejected")
        try:
            resources.verify_profile({"intent": {}, "resource_contract": {**explicit, "sha256": "0"*64}}, profile)
        except resources.ResourceProfileError:
            pass
        else:
            raise AssertionError("changed resource contract accepted")
        checks.append("legacy resource profile remains unchanged; altered contract rejected")

        runner_tree = ast.parse(raw_sources["remote_runner.py"])
        validator = next(x for x in runner_tree.body if isinstance(x, ast.FunctionDef) and x.name == "_hepta_validate_resources")
        namespace = {}
        exec(compile(ast.Module(body=[validator], type_ignores=[]), "<observed-resource-validator>", "exec"), namespace)
        payload_resources = {"wall_seconds": 120, "max_artifact_bytes": 33554432, "max_output_bytes": 8388608}
        namespace["_hepta_validate_resources"](payload_resources)
        for key, value in (("wall_seconds", True), ("wall_seconds", 0), ("max_output_bytes", 33554433)):
            try:
                namespace["_hepta_validate_resources"]({**payload_resources, key: value})
            except ValueError:
                pass
            else:
                raise AssertionError("malformed resource accepted")
        checks.append("actual remote resource validator accepts original 120-second contract and rejects malformed values")

        def forbidden(*args, **kwargs):
            raise AssertionError("unregistered private stage was invoked")
        private.snapshot = forbidden
        with tempfile.TemporaryDirectory(prefix="pft-observed-contract-", dir="/tmp") as temporary:
            ledger = adapter.Ledger(Path(temporary))
            captured = {"execute": 0, "close": 0}
            class FakeProvider:
                def execute(self, job, wrapper, record):
                    captured["execute"] += 1
                    captured["job"] = job
                    captured["wrapper"] = wrapper
                def close(self):
                    captured["close"] += 1
                def read_bytes(self, *args):
                    forbidden()
                def upload_private_archive(self, *args):
                    forbidden()
            provider = FakeProvider()
            engine = adapter.Engine(profile, ledger, provider_factory=lambda unused: provider)
            engine._stage_private = forbidden
            engine._refresh = lambda job_id, provider: {"synthetic_refresh_only": True, "job_id": job_id}
            code = "print('SYNTHETIC_ONLY; never executed')\n"
            queued = engine.submit("SYNTHETIC_NEW", code, ["OWNER_RESPONSE.json"], 120)
            binding = {"profile_hash": profile.fingerprint, "endpoint": profile.endpoint,
                       "kernel_id": profile.kernel_id, "session_id": profile.session_id}
            admitted = transport.verify_submit(queued, binding, code.encode(), sources["remote_runner.py"]["sha256"])
            check(queued["private_inputs"] is None, "nonprivate public response changed")
            check(engine.submit("SYNTHETIC_NEW", code, ["OWNER_RESPONSE.json"], 120)["job_id"] == queued["job_id"],
                  "same-key identity changed")
            try:
                engine.submit("SYNTHETIC_OTHER", code, ["OWNER_RESPONSE.json"], 120)
            except adapter.SessionBusy:
                pass
            else:
                raise AssertionError("unresolved synthetic session permitted another job")
            result = engine.run(admitted["job_id"])
            check(result["synthetic_refresh_only"], "mock refresh not used")
            check(captured["execute"] == 1 and captured["close"] == 1, "nonprivate execute/close count changed")
            first, body = captured["wrapper"].split("\n", 1)
            check(first.startswith("_HEPTA_PAYLOAD = "), "unexpected private prefix")
            payload = ast.literal_eval(first.partition(" = ")[2])
            check("private_inputs" not in payload and body == raw_sources["remote_runner.py"].decode(),
                  "nonprivate wrapper changed")
            check(payload["code"] == code and payload["wall_seconds"] == 120, "ordinary payload changed")
            check(ledger.get(admitted["job_id"])["submit_attempts"] == 1, "claim not single-attempt")
        checks.append("actual local Ledger/Engine ordinary branch: unchanged schema-1 payload, explicit null private inputs, one mock provider execute, no private stage")
        checks.append("actual local Ledger same-key identity and unresolved-session refusal preserved")

        dispatcher = load_module(source_root / "release_dispatcher.py", "_pft_observed_dispatcher",
                                 sources["release_dispatcher.py"]["sha256"], saved)
        args = ["qiqian", "--provision-key", protocol["provision_key"], "run", "inspect-key", "--key", "SYNTHETIC_NEW"]
        parsed, field, identity = dispatcher._parse(tuple(args))
        check(parsed.action == "run" and field == "idempotency_key" and identity == "SYNTHETIC_NEW",
              "ordinary routing parser changed")
        checks.append("actual dispatcher parses unchanged run/inspect-key identity; no make_plan or installed configuration invoked")
    finally:
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    return {"schema": "pft.physical-ce.observed-contract-local-checks.v1", "passed": True,
            "checks": checks, "sources": sources, "wrapper_sha256": transport.sha(wrapper),
            "wall_seconds": time.monotonic() - started, "real_provider_execution": False,
            "installed_cli_execution": False, "real_job_ledger_read": False,
            "private_training_or_model_loaded": False,
            "scope": "stdlib source review and temporary SQLite fixtures with in-memory provider doubles only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    protocol = json.loads((Path(__file__).parent / "PROTOCOL.json").read_bytes())
    result = validate(transport.safe_path(args.source_root), protocol)
    transport.write_new(transport.safe_path(args.out), transport.canonical(result))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

