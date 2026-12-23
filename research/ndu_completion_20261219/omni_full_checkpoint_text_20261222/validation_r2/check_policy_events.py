"""Finite event-dispatch regression; no installed audit hook, process spawn or Torch."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from threading import Thread


def identify(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    pins = json.loads(args.manifest.read_bytes())["sources"]
    assert not sys.flags.optimize and not args.output.exists()
    assert {p.name for p in args.source.iterdir()} == set(pins)
    before = {n: identify(args.source / n) for n in pins}
    assert before == pins
    sys.path.insert(0, str(args.source))
    from import_policy import InferencePolicy
    binary = Path("/sbin/ldconfig").resolve(strict=True)
    binding = {"requested": "/sbin/ldconfig", "resolved": str(binary), **identify(binary)}
    environment = {"LC_ALL": "C", "LANG": "C"}
    popen = ("/sbin/ldconfig", ["/sbin/ldconfig", "-p"], None, environment)
    spawn = ("/sbin/ldconfig", ["/sbin/ldconfig", "-p"], environment)
    rows = []

    def policy():
        value = object.__new__(InferencePolicy)  # No constructor/runtime package discovery.
        value.phase = "dependencies"
        value.violations, value.process_attempts, value.network_attempts = [], [], []
        value.pending_spawn, value.spawn_backends = {}, []
        value.binaries = {"ldconfig": binding}
        value.record = lambda event: None
        return value

    def arm(value, arguments=popen):
        value.audit("subprocess.Popen", arguments)
        assert len(value.pending_spawn) == 1

    def denied(value, event="os.posix_spawn", arguments=spawn):
        count = len(value.violations)
        try:
            value.audit(event, arguments)
        except (ValueError, RuntimeError):
            assert len(value.violations) == count + 1
            return True
        raise AssertionError("unexpected permission: " + event)

    value = policy(); arm(value); value.audit("os.posix_spawn", spawn)
    assert len(value.process_attempts) == len(value.spawn_backends) == 1
    assert not value.pending_spawn and not value.violations
    rows.append({"case": "matching_immediate_backend", "accepted": True})
    for name, changed in (
        ("different_absolute_path", ("/bin/true", spawn[1], environment)),
        ("different_argv", (spawn[0], [spawn[0], "-v"], environment)),
        ("different_env", (spawn[0], spawn[1], {"LC_ALL": "C", "LANG": "en_US"})),
        ("relative_path", ("ldconfig", spawn[1], environment)),
    ):
        value = policy(); arm(value)
        rows.append({"case": name, "rejected": denied(value, arguments=changed)})
        assert not value.pending_spawn
    rows.append({"case": "direct_without_Popen", "rejected": denied(policy())})
    value = policy(); arm(value); value.audit("os.posix_spawn", spawn)
    rows.append({"case": "repeated_spawn", "rejected": denied(value)})
    value = policy(); arm(value); observed = []
    child = Thread(target=lambda: observed.append(denied(value)))
    child.start(); child.join()
    assert observed == [True] and not value.spawn_backends
    rows.append({"case": "different_thread_object", "rejected": True})
    value = policy(); arm(value); value.audit("open", ("/not_opened", "r", 0))
    rows.append({"case": "intervening_event", "rejected": denied(value)})
    value = policy(); arm(value); value.transition("meta")
    rows.append({"case": "phase_transition", "rejected": denied(value)})
    value = policy(); arm(value)
    rows.append({"case": "spawnp_remains_rejected", "rejected": denied(value, "os.posix_spawnp")})
    value = policy()
    assert denied(value, "subprocess.Popen", ("/bin/true", ["/bin/true"], None, None))
    rows.append({"case": "invalid_Popen_cannot_arm", "rejected": denied(value)})
    value = policy(); arm(value)
    assert denied(value, arguments=(spawn[0], [spawn[0], "-v"], environment))
    rows.append({"case": "mismatch_consumes_permission", "rejected": denied(value)})
    value = policy()
    for _ in range(8):
        arm(value); value.audit("os.posix_spawn", spawn)
    rows.append({"case": "unchanged_eight_call_cap", "rejected": denied(value, "subprocess.Popen", popen)})
    assert len(value.process_attempts) == len(value.spawn_backends) == 8
    value = policy()
    def fail_record(event):
        raise OSError("injected_record_error")
    value.record = fail_record
    try:
        value.audit("subprocess.Popen", popen)
    except OSError:
        assert value.violations and not value.pending_spawn
    else:
        raise AssertionError("record failure did not fail closed")
    rows.append({"case": "record_failure_no_permission", "rejected": True})
    assert len(rows) == 15
    after = {n: identify(args.source / n) for n in pins}
    assert before == after and "torch" not in sys.modules
    result = {"schema": "hepta.omni.fulltext.policy-event-regression.v1", "passed": True,
              "cases": rows, "source_before": before, "source_after": after,
              "checker": identify(Path(__file__)), "actual_spawn_calls": 0,
              "audit_hook_installed": False, "model_calls": 0, "torch_imported": False,
              "qualification_scope": "synthetic direct audit method events; not CPython 3.13 backend execution"}
    with args.output.open("x") as out:
        json.dump(result, out, sort_keys=True, separators=(",", ":")); out.write("\n")
    print(json.dumps({"passed": True, "cases": len(rows), "spawn_calls": 0, "model_calls": 0}))


if __name__ == "__main__":
    main()
