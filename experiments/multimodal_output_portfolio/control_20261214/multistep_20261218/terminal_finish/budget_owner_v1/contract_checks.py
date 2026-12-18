"""No-model contract scenarios; independent callable entry/return counters are the oracle."""
import copy
from dataclasses import asdict, replace
import importlib
import importlib.util
import json
from pathlib import Path
import pickle
import queue
import subprocess
import sys
import threading

import owner

A, B, C, BIND = "a" * 64, "b" * 64, "c" * 64, "f" * 64


class Probe:
    def __init__(self):
        self.entered, self.completed = 0, 0

    def forward(self, fail=False):
        self.entered += 1
        if fail:
            raise LookupError("injected callable failure")
        self.completed += 1
        return "stub-return"


def new(name, cap=6, reserve=2, inherited=0):
    return owner.register_path("contract-v1/" + name, cap=cap, terminal_reserve=reserve, state_sha256=A, binding_sha256=BIND, verified_prefix_calls=inherited)


def reject(function, exceptions=(ValueError, RuntimeError, TypeError)):
    try:
        function()
    except exceptions as exc:
        return {"type": type(exc).__name__, "reason": str(exc)}
    raise AssertionError("An invalid operation was admitted")


def step(handle, probe, kind="continue", calls=2, state=B):
    token = handle.checkpoint()
    with handle.begin(token, token.state_sha256, kind=kind, allowance=calls) as action:
        for _ in range(calls):
            action.call(probe.forward)
        action.commit(state)


def reserve_before_entry():
    h, probe = new("reserve", cap=4), Probe()
    token, before = h.checkpoint(), h.receipt()
    error = reject(lambda: h.begin(token, A, kind="continue", allowance=3))
    assert h.receipt() == before and probe.entered == 0
    step(h, probe, "terminal", 2)
    assert h.receipt()["entered"] == probe.entered == probe.completed == 2
    return {"rejection": error, "receipt": h.receipt()}


def aliases_share_ledger():
    h, probe = new("aliases"), Probe()
    alias = owner.attach_path(h.checkpoint().path_id, BIND)
    assert copy.copy(h) is h and copy.deepcopy(h) is h
    step(h, probe)
    assert alias.receipt() == h.receipt()
    detached = alias.receipt()
    detached["entered"], detached["operations"][0]["entered"] = 0, 0
    assert h.receipt()["entered"] == h.receipt()["operations"][0]["entered"] == 2
    step(alias, probe, state=C)
    assert h.receipt()["entered"] == probe.entered == 4
    assert h.receipt()["remaining_unentered_calls"] == 2
    return h.receipt()


def live_restore_preserves_spend():
    h, probe = new("restore", inherited=2), Probe()
    step(h, probe)
    serialized = json.loads(json.dumps(asdict(h.checkpoint())))
    restored = owner.restore_checkpoint(owner.Checkpoint(**serialized), B)
    assert restored.receipt()["entered"] == 4 and restored.receipt()["new_entered_calls"] == 2
    step(restored, probe, "terminal", 2, C)
    assert h.receipt()["entered"] == 6 and h.receipt()["new_entered_calls"] == probe.entered == 4
    return h.receipt()


def stale_revision_and_state():
    h, probe = new("stale"), Probe()
    old = h.checkpoint()
    step(h, probe, state=A)
    token, before = h.checkpoint(), h.receipt()
    errors = [reject(lambda: h.begin(old, A, kind="continue", allowance=1)), reject(lambda: owner.restore_checkpoint(old, A)), reject(lambda: h.begin(token, C, kind="continue", allowance=1)), reject(lambda: h.begin(replace(token, revision=token.revision + 1), A, kind="continue", allowance=1))]
    assert h.receipt() == before and probe.entered == 2 and token.state_sha256 == old.state_sha256
    return {"rejections": errors, "receipt": h.receipt()}


def entry_failure_no_refund():
    h, probe = new("entry-failure"), Probe()
    token = h.checkpoint()
    try:
        with h.begin(token, A, kind="continue", allowance=2) as action:
            action.call(probe.forward)
            action.call(probe.forward, fail=True)
    except LookupError:
        pass
    else:
        raise AssertionError("Injected failure disappeared")
    r = h.receipt()
    assert (r["entered"], r["completed"], r["status"]) == (probe.entered, probe.completed, "failed") == (2, 1, "failed")
    reject(lambda: owner.restore_checkpoint(token, A))
    reject(lambda: owner.attach_path(token.path_id, BIND).begin(token, A, kind="terminal", allowance=2))
    return r


def post_validation_failure_no_refund():
    h, probe = new("validation-failure"), Probe()
    try:
        with h.begin(h.checkpoint(), A, kind="continue", allowance=2) as action:
            action.call(probe.forward)
            action.call(probe.forward)
            action.commit(B)
            raise ArithmeticError("copy or final validation failed after staged commit")
    except ArithmeticError:
        pass
    r = h.receipt()
    assert (r["entered"], r["completed"], r["status"], r["state_sha256"]) == (2, 2, "failed", A)
    assert probe.entered == probe.completed == 2
    return r


def uncommitted_context_closed():
    h, probe = new("uncommitted"), Probe()
    try:
        with h.begin(h.checkpoint(), A, kind="continue", allowance=1) as action:
            action.call(probe.forward)
    except RuntimeError:
        pass
    r = h.receipt()
    assert r["status"] == "failed" and r["entered"] == r["completed"] == probe.entered == 1
    return r


def terminal_closure_and_identity():
    h, probe = new("terminal", cap=2), Probe()
    token = h.checkpoint()
    step(h, probe, "terminal", 2)
    reject(lambda: h.begin(token, A, kind="terminal", allowance=2))
    reject(lambda: new("terminal", cap=2))
    identity = new("identity", cap=50, reserve=0, inherited=50)
    step(identity, probe, "terminal", 0, A)
    assert identity.receipt()["entered"] == 50 and identity.receipt()["new_entered_calls"] == 0
    assert h.receipt()["status"] == identity.receipt()["status"] == "closed" and probe.entered == 2
    return {"paid_terminal": h.receipt(), "identity_terminal": identity.receipt()}


def allowance_ceiling_before_entry():
    h, probe = new("ceiling"), Probe()
    with h.begin(h.checkpoint(), A, kind="continue", allowance=2) as action:
        action.call(probe.forward)
        action.call(probe.forward)
        error = reject(lambda: action.call(probe.forward))
        action.commit(B)
    assert h.receipt()["entered"] == h.receipt()["completed"] == probe.entered == 2
    return {"rejection": error, "receipt": h.receipt()}


def incomplete_commit_fails():
    h, probe = new("incomplete"), Probe()
    try:
        with h.begin(h.checkpoint(), A, kind="continue", allowance=2) as action:
            action.call(probe.forward)
            action.commit(B)
    except RuntimeError:
        pass
    r = h.receipt()
    assert r["status"] == "failed" and r["entered"] == r["completed"] == probe.entered == 1
    return r


def race_same_checkpoint():
    h, probe = new("race", cap=2, reserve=0), Probe()
    token, start, release, outcomes, errors = h.checkpoint(), threading.Barrier(2), threading.Event(), queue.Queue(), []
    def worker():
        try:
            alias = owner.attach_path(token.path_id, BIND)
            start.wait(timeout=5)
            try:
                action = alias.begin(token, A, kind="continue", allowance=1)
            except RuntimeError:
                outcomes.put("rejected")
                return
            outcomes.put("claimed")
            if not release.wait(timeout=5):
                raise TimeoutError("Test release did not arrive")
            with action:
                action.call(probe.forward)
                action.commit(B)
        except BaseException as exc:
            errors.append(type(exc).__name__ + ": " + str(exc))
    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    try:
        statuses = [outcomes.get(timeout=5), outcomes.get(timeout=5)]
    finally:
        release.set()
        for thread in threads:
            thread.join(timeout=5)
    assert not errors and all(not t.is_alive() for t in threads) and sorted(statuses) == ["claimed", "rejected"]
    assert h.receipt()["entered"] == h.receipt()["completed"] == probe.entered == 1
    return {"outcomes": sorted(statuses), "receipt": h.receipt()}


def registry_identity_and_process_scope():
    h, probe = new("registry"), Probe()
    step(h, probe)
    token = h.checkpoint()
    reject(lambda: owner.attach_path(token.path_id, C))
    reject(lambda: pickle.dumps(h))
    spec = importlib.util.spec_from_file_location("owner_duplicate_import", Path(owner.__file__))
    duplicate = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = duplicate
    spec.loader.exec_module(duplicate)
    assert duplicate.restore_checkpoint(token, B).receipt() == h.receipt()
    importlib.reload(owner)
    assert owner.restore_checkpoint(token, B).receipt() == h.receipt()
    reject(lambda: new("registry"))
    script = "import json,sys\nfrom owner import Checkpoint,restore_checkpoint\np=json.load(sys.stdin)\ntry:\n restore_checkpoint(Checkpoint(**p),p['state_sha256'])\nexcept RuntimeError as e:\n print(json.dumps({'rejected':True,'reason':str(e)}))\nelse:\n raise AssertionError('Cross-process restore unexpectedly created budget')\n"
    child = subprocess.run([sys.executable, "-B", "-c", script], input=json.dumps(asdict(token)), text=True, capture_output=True, cwd=Path(__file__).resolve().parent, timeout=5, check=False)
    assert child.returncode == 0 and not child.stderr and json.loads(child.stdout)["rejected"]
    assert h.receipt()["entered"] == probe.entered == 2
    return {"receipt": h.receipt(), "new_process_stdout": child.stdout, "new_process_stderr": child.stderr, "new_process_exit": child.returncode}


SCENARIOS = (reserve_before_entry, aliases_share_ledger, live_restore_preserves_spend, stale_revision_and_state, entry_failure_no_refund, post_validation_failure_no_refund, uncommitted_context_closed, terminal_closure_and_identity, allowance_ceiling_before_entry, incomplete_commit_fails, race_same_checkpoint, registry_identity_and_process_scope)
