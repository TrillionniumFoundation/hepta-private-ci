"""Finite Owner qualification for the frozen mixture-only state transport."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import traceback
from unittest.mock import patch

sys.dont_write_bytecode = True


def clone(module, parent, **changes):
    values = dict(config=parent.config, core=parent.core, readout=parent.readout,
                  rates=parent.rates, memory_weights=parent.memory_weights,
                  encoder=parent.encoder, backend=parent.backend, parent=parent.identity,
                  contract=parent.contract, exact_receipt=parent.exact_receipt)
    values.update(changes)
    return module.Stem(**values)


def evaluate(old, new, records, protocol, api):
    import numpy as np
    width = old.config.width
    prescribed = Fraction(protocol["transfer"]["first_mode_delta"])
    expected = [Fraction(float(v)) for v in old.memory_weights]
    expected[0] += prescribed
    expected[-1] -= prescribed
    records.check("evaluator:prescribed_stored_transfer",
                  [Fraction(float(v)) for v in new.memory_weights] == expected)
    records.check("evaluator:readout_unchanged", old.readout.tobytes() == new.readout.tobytes())
    old_loss = new_loss = retained = 0.
    probes = []
    for coordinate in range(4):
        features_old = np.zeros(width + 7)
        features_new = features_old.copy()
        features_old[width:width + 4] = -1.
        features_new[width:width + 4] = -1.
        features_old[width + coordinate] = 2 * old.memory_weights[0] - 1
        features_new[width + coordinate] = 2 * new.memory_weights[0] - 1
        features_old[-1] = features_new[-1] = 1.
        target = float(2 * (Fraction(float(old.memory_weights[0])) + prescribed) - 1)
        before = float((old.readout.astype(np.float64) @ features_old)[4 + coordinate])
        after = float((new.readout.astype(np.float64) @ features_new)[4 + coordinate])
        old_loss += (before - target) ** 2
        new_loss += (after - target) ** 2
        probes.append(dict(coordinate=coordinate, target=target, old=before, new=after))
    for level in (0., .5, 1.):
        q = np.full((4, len(old.rates)), level)
        a = np.r_[np.zeros(width), 2 * (q @ old.memory_weights - .5), 0., 0., 1.]
        b = np.r_[np.zeros(width), 2 * (q @ new.memory_weights - .5), 0., 0., 1.]
        retained = max(retained, float(np.max(abs(
            old.readout.astype(np.float64) @ a - new.readout.astype(np.float64) @ b))))
    records.emit("independent_evaluation", probes=probes, old_loss=old_loss,
                 new_loss=new_loss, retained_error=retained, target_uses_candidate=False)
    return api.Evaluation(old_loss, new_loss, retained, 4, protocol["schema"])


def rejection_controls(module, transport, parent, target, owner, records, support):
    import numpy as np
    _, state = owner.snapshot("daughter")
    count = records.started
    core = {name: value.copy() for name, value in parent.core.items()}
    name = sorted(core)[0]
    core[name].flat[0] = np.nextafter(core[name].flat[0], np.float32(np.inf))
    variants = [
        ("core", clone(module, parent, core=core)),
        ("rates", clone(module, parent, rates=parent.rates * 1.125)),
        ("config", clone(module, parent, config=replace(parent.config, dt_min=parent.config.dt_min * 1.125))),
        ("encoder", clone(module, parent, encoder=parent.encoder + "-changed")),
        ("backend", clone(module, parent, backend="hia-f64")),
        ("receipt", clone(module, parent, exact_receipt=True)),
        ("contract", clone(module, parent, contract=parent.contract + "-changed")),
    ]
    with patch.object(module, "runtime_id", return_value="explicit-runtime-id-fault"):
        variants.append(("runtime-fault", clone(module, parent)))
    for name, model in variants:
        records.reject("transport:" + name, lambda model=model:
                       transport.transport_mixture_state(parent, model, state))
    records.reject("transport:invalid-receipt", lambda:
                   transport.transport_mixture_state(parent, target,
                       replace(state, receipt=1, receipt_cursor=0)))
    readout = parent.readout.copy()
    readout[0, 0] += np.float32(1 / 1024)
    only_readout = parent.replace_readout(readout)
    copied = transport.transport_mixture_state(parent, only_readout, state)
    records.check("readout-only:allowed", support.state_key(copied) == support.state_key(state)
                  and only_readout.identity != parent.identity)
    for label, epoch in (("stale", 0), ("bool", True)):
        records.reject("owner:" + label, lambda epoch=epoch:
                       owner.continue_mixture_with_active("daughter", "bad-" + label,
                                                          expected_epoch=epoch), owner=owner)
    records.reject("owner:collision", lambda:
                   owner.continue_mixture_with_active("daughter", "transport", expected_epoch=1),
                   error=sqlite3.IntegrityError, owner=owner)
    owner.db.execute("CREATE TEMP TRIGGER reject_transport BEFORE INSERT ON sessions "
                     "WHEN NEW.id='fault-insert' BEGIN SELECT RAISE(ABORT,'injected insert failure'); END")
    try:
        records.reject("owner:insert-rollback", lambda:
                       owner.continue_mixture_with_active("daughter", "fault-insert", expected_epoch=1),
                       error=sqlite3.IntegrityError, owner=owner)
    finally:
        owner.db.execute("DROP TRIGGER reject_transport")
    raw, = owner.db.execute("SELECT state FROM sessions WHERE id='daughter'").fetchone()
    owner.db.execute("UPDATE sessions SET state=? WHERE id='daughter'", (raw + b"x",))
    try:
        records.reject("owner:checksum", lambda:
                       owner.continue_mixture_with_active("daughter", "bad-checksum", expected_epoch=1),
                       owner=owner)
    finally:
        owner.db.execute("UPDATE sessions SET state=? WHERE id='daughter'", (raw,))
    owner.finish("parent")
    records.reject("owner:closed", lambda:
                   owner.continue_mixture_with_active("parent", "bad-closed", expected_epoch=0), owner=owner)
    owner.revoke(target.identity)
    records.reject("owner:revoked-target", lambda:
                   owner.continue_mixture_with_active("daughter", "bad-revoked", expected_epoch=1), owner=owner)
    owner.revoke(parent.identity)
    records.reject("owner:revoked-source", lambda:
                   owner.continue_mixture_with_active("daughter", "bad-source", expected_epoch=1), owner=owner)
    records.check("controls:zero-original-steps", records.started == count)


def run_panel(base, module, api, transport, records, support, protocol):
    import numpy as np
    parent = module.Stem.loads((base / "inputs/PARENT.model.npz").read_bytes())
    target = module.Stem.loads((base / "inputs/BALANCED.model.npz").read_bytes())
    records.check("models:finite-numpy-profile", parent.backend == target.backend == "numpy"
                  and not parent.exact_receipt and not target.exact_receipt)
    records.check("models:parent-binding", target.parent == parent.identity)
    width = parent.config.width
    mem = np.zeros_like(parent.readout[4:8])
    mem[:, width:width + 4] = np.eye(4)
    records.check("models:actual-memory-readout", np.array_equal(parent.readout[4:8], mem))
    events = {}
    for row in protocol["events"]:
        x = np.zeros(32)
        for coordinate, value in row["coordinates"].items():
            x[int(coordinate)] = value
        events[row["name"]] = (x, row["elapsed"])
    owner = api.Owner(records.output / "owner.sqlite")
    def perform(session, sequence, name):
        x, elapsed = events[name]
        return owner.step(session, sequence, x, elapsed=elapsed)
    def capture(label, session):
        metadata, state = owner.snapshot(session)
        records.emit("lease", name=label, **metadata)
        records.save_state(label, state, api.encode_state)
        return state
    try:
        owner.register("parent-cell", "memory-reference", parent)
        owner.begin("parent-cell", "parent")
        perform("parent", 0, "prefix0")
        perform("parent", 1, "prefix1")
        prefix = capture("prefix", "parent")
        before = records.started
        owner.divide("parent", "daughter-cell", "daughter", "memory-reference")
        records.check("divide:zero-forward", records.started == before)
        records.check("divide:exact-frontier", support.state_key(
            owner.snapshot("daughter")[1]) == support.state_key(prefix))
        perform("parent", 2, "parent_only")
        parent_branch = capture("parent_branch", "parent")
        perform("daughter", 2, "daughter_only")
        daughter = capture("daughter_branch", "daughter")
        epoch = owner.adopt("daughter-cell", target, 0,
                            lambda a, b: evaluate(a, b, records, protocol, api))
        records.check("adopt:epoch-and-fixed-old-lease", epoch == 1
                      and owner.snapshot("daughter")[0]["model"] == parent.identity)
        records.reject("ordinary-continuation", lambda:
                       owner.continue_with_active("daughter", "ordinary"), owner=owner)
        replay = owner.replay_with_active("daughter", "replay")
        reference = capture("reference_prefix", "replay")
        before_tables = support.tables(owner)
        before = records.started
        receipt = owner.continue_mixture_with_active("daughter", "transport", expected_epoch=1)
        transported = capture("transport_prefix", "transport")
        records.check("transport:zero-forward", records.started == before
                      and receipt["replayed_events"] == 0 and replay["replayed_events"] == 3)
        records.check("transport:complete-replay-equality",
                      support.state_key(transported) == support.state_key(reference))
        records.check("transport:source-unmodified",
                      support.state_key(owner.snapshot("daughter")[1]) == support.state_key(daughter))
        after_tables = support.tables(owner)
        records.check("transport:single-session-publication",
                      all(after_tables[k] == before_tables[k] for k in support.TABLES if k != "sessions")
                      and [r for r in after_tables["sessions"] if r[0] != "transport"]
                      == before_tables["sessions"])
        direct = transport.transport_mixture_state(parent, target, daughter)
        records.check("transport:private-readonly-copies", all(
            not getattr(direct, key).flags.writeable
            and not np.shares_memory(getattr(direct, key), getattr(daughter, key))
            for key in ("boundary", "ready", "memory")))
        results = {name: perform(name, 3, "future0") for name in ("daughter", "replay", "transport")}
        states = {name: capture(name + "_future0", name) for name in results}
        records.check("future0:three-latent-frontiers", len({
            support.state_key(s, latent_only=True) for s in states.values()}) == 1)
        records.check("future0:new-lease-output-equality",
                      results["replay"]["values"] == results["transport"]["values"])
        before = records.started
        for name, original in results.items():
            records.check("dedup:" + name, perform(name, 3, "future0") == original)
            x, elapsed = events["future0"]
            changed = x.copy()
            changed[0] = .25
            records.reject("conflict:" + name, lambda name=name:
                           owner.step(name, 3, changed, elapsed=elapsed), owner=owner)
        records.check("dedup:zero-forward", records.started == before)
        owner.close()
        owner = api.Owner(records.output / "owner.sqlite")
        for name in ("replay", "transport"):
            records.check("reopen:" + name, support.state_key(owner.snapshot(name)[1])
                          == support.state_key(states[name]))
        cold_results = {name: perform(name, 4, "future1") for name in ("replay", "transport")}
        cold_states = {name: capture(name + "_future1", name) for name in cold_results}
        records.check("reopen:complete-state-and-output", support.state_key(cold_states["replay"])
                      == support.state_key(cold_states["transport"])
                      and cold_results["replay"]["values"] == cold_results["transport"]["values"])
        full = owner.replay_with_active("transport", "ancestry")
        final = capture("ancestry_reference", "ancestry")
        records.check("ancestry:five-event-exact-replay", full["replayed_events"] == 5
                      and support.state_key(final) == support.state_key(cold_states["transport"]))
        stored, = owner.db.execute("SELECT result FROM events WHERE session='ancestry' AND seq=4").fetchone()
        records.check("ancestry:last-output", json.loads(stored)["values"]
                      == cold_results["transport"]["values"])
        records.check("parent:fixed-old-branch", support.state_key(owner.snapshot("parent")[1])
                      == support.state_key(parent_branch) and owner.active("parent-cell")["model"] == parent.identity)
        records.check("original-forward-count", records.started == records.completed == 17)
        rejection_controls(module, transport, parent, target, owner, records, support)
        records.emit("final_tables", tables=support.table_record(support.tables(owner)))
        return dict(parent_identity=parent.identity, target_identity=target.identity,
                    runtime=parent.runtime, transport_receipt=receipt,
                    analytic_readout_products=14, database="owner.sqlite")
    finally:
        owner.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    output = base / "attempt1"
    output.mkdir()
    started = time.monotonic()
    records = before = support = lock = freeze = None
    result = dict(schema="hepta.mixture-state-transport.result.v1", passed=False,
                  native_calls=0, gpu_calls=0, qualification_transferred=False)
    try:
        raw = (base / "FREEZE.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
            raise ValueError("external freeze digest mismatch")
        freeze = json.loads(raw)
        expected = {"qualify.py", "qualification_support.py", "PROTOCOL.json", "SOURCE_LOCK.json"}
        if set(freeze["files"]) != expected:
            raise ValueError("frozen control closure mismatch")
        for name, pin in freeze["files"].items():
            path = base / name
            data = path.read_bytes()
            actual = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                          git_blob=hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())
            if path.is_symlink() or actual != pin:
                raise ValueError("control admission failed: " + name)
        support = importlib.import_module("qualification_support")
        lock = json.loads((base / "SOURCE_LOCK.json").read_bytes())
        protocol = json.loads((base / "PROTOCOL.json").read_bytes())
        before = support.snapshot(base, lock, freeze)
        support.write_json(output / "INPUTS_BEFORE.json", before)
        if support.np.__version__ != lock["numpy_version"]:
            raise ValueError("frozen NumPy version mismatch")
        sys.path.insert(0, str(base / "runtime"))
        prefix = "tools.hcsn.leased_stem_20261230."
        module, api, transport = [importlib.import_module(prefix + name)
                                  for name in ("model", "owner", "mixture_transport")]
        imported = {}
        for name, loaded in list(sys.modules.items()):
            path = getattr(loaded, "__file__", None)
            if name.startswith("tools.hcsn.") and path is not None:
                relative = Path(path).resolve().relative_to(base / "runtime").as_posix()
                if relative not in lock["sources"]:
                    raise ValueError("unlocked imported source: " + name)
                imported[name] = relative
        records = support.Records(output)
        records.emit("admission", imports=imported, numpy=support.np.__version__,
                     source_commit=lock["source_commit"], external_freeze=args.freeze_sha256)
        original = module.Stem.step
        with patch.object(module.Stem, "step", records.wrap_step(original)):
            result.update(run_panel(base, module, api, transport, records, support, protocol))
        records.check("observer:restored-original-step", module.Stem.step is original)
        result["passed"] = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        if support is not None and lock is not None and freeze is not None:
            try:
                after = support.snapshot(base, lock, freeze)
                support.write_json(output / "INPUTS_AFTER.json", after)
                result["unchanged_inputs"] = (before == after and hashlib.sha256(
                    (base / "FREEZE.json").read_bytes()).hexdigest() == args.freeze_sha256)
                if not result["unchanged_inputs"]:
                    result["passed"] = False
            except BaseException as error:
                result.update(passed=False, after_error=repr(error))
        if records is not None:
            result.update(original_steps_started=records.started, original_steps_completed=records.completed,
                          checks=records.checks, checks_passed=sum(x["passed"] for x in records.checks))
            records.trace.close()
        result.update(elapsed_seconds=time.monotonic() - started, python=sys.version,
                      external_freeze=args.freeze_sha256)
        with (output / "RESULT.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
    print(json.dumps({k: result.get(k) for k in ("passed", "original_steps_started",
          "original_steps_completed", "checks_passed", "unchanged_inputs", "error")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
