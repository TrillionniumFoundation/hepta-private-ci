"""Fresh-process crash/restore entry; only the crash side can read raw or run native."""
import argparse
import hashlib
from dataclasses import asdict
from pathlib import Path
import os
import time

from .qualification_io import decoded, read, write, resources, preserve_failure, bound_time
from .qualification_inputs import ActualInputs, RestoreInputs, DATA_FREEZE, REQUESTS
from .qualification_owner import Session, model_flags
from .qualification_meter import Meter
from .qualification_cases import save_prefix, final_result
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from shared_capture_conditional_selector_v1.joint_dispatch import plan_once, dispatch_slot, cleanup_and_close
from durable_real_forward_v1.durable_bridge import decode

def run_crash(repo, inputs, directory, deadline):
    import torch
    bank = PolicyInputs(inputs.root/"policy", inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"], DATA_FREEZE)
    pool = ModelPool(repo, bank)
    session = Session(pool, bank, REQUESTS[0], directory, inputs)
    meter = Meter(session, deadline, Path(directory)/"crash_admission_observations")
    rng = torch.get_rng_state().clone()
    primary = None
    try:
        session.setup(); plan_once(session.joint, "conditional.plan")
        save_prefix(session, meter, directory, "CRASH_PLANNED")
        write(Path(directory)/"PAID_VALUE.json", session.value())
        before = session.view()
        original = session.owner.complete_batch
        def committed_then_exit(batch_id, completions):
            frontiers = original(batch_id, completions)
            if batch_id != "conditional.slot0": raise ValueError("only the fixed first-slot crash")
            # The actual API has no load_current helper: read the just-committed owner row.
            with session.owner._connect() as db:
                saved = dict(db.execute("SELECT * FROM snapshots WHERE run_id=? AND process_id=?",
                    ("conditional", "controller")).fetchone())
            if (hashlib.sha256(saved["payload"]).hexdigest() != saved["payload_digest"]
                    or saved["state_digest"] != frontiers[0].state_digest):
                raise ValueError("actual committed controller payload identity")
            control = decode(saved["payload"])
            actual = session.owner.inspect_batch("conditional", batch_id)
            if (control.get("conditional_slot") != 1 or session.joint.control.get("conditional_slot") != 0
                    or actual["outcome"] != "committed"):
                raise ValueError("real committed DB versus not-yet-returned local cursor")
            row = dict(schema="hepta.conditional-selector-crash.v1", exit_code=77,
                db_slot=control["conditional_slot"], local_slot=session.joint.control["conditional_slot"],
                before=before, owner=session.owner.inspect("conditional"), actual_batch=actual,
                committed_frontiers=[asdict(f) for f in frontiers], physical=meter.totals(),
                observations=meter.observations, raw_attempts=session.registry.raw_attempts,
                raw_returns=session.registry.raw_returns, bank_read_log=bank.read_log,
                value=session.value(), native_history=session.native_history(),
                model_parameters_unchanged=pool.parameter_digests()==pool.before_parameters,
                model_flags=model_flags(pool),model_flags_unchanged=model_flags(pool)==session.before_flags,
                rng_unchanged=torch.equal(rng, torch.get_rng_state()), resources=resources())
            write(Path(directory)/"COMMITTED_EXIT.json", row)
            if not row["model_parameters_unchanged"] or not row["model_flags_unchanged"] or not row["rng_unchanged"]:
                raise ValueError("crash execution mutated model or RNG")
            os._exit(77)
        session.owner.complete_batch = committed_then_exit
        dispatch_slot(session.joint, "conditional.slot0", session.registry.raw_input)
        raise AssertionError("fixed actual commit did not terminate")
    except BaseException as error:
        primary = error
        preserve_failure(Path(directory)/"CRASH_FAILED.json", error, {
            "session":session.view, "meter":meter.totals, "native":session.native_history})
        raise
    finally:
        try: meter.close()
        except BaseException:
            if primary is None: raise

def run_resume(repo, resume_root, directory, config, deadline):
    import torch
    bank = RestoreInputs(resume_root, config["policy_manifest_sha256"])
    pool = ModelPool(repo, bank)
    meta = type("FrozenRestoreMetadata", (), {"manifest":config["metadata"]})()
    before_owner = decoded(read(Path(directory)/"COMMITTED_EXIT.json"))
    session = Session(pool, bank, REQUESTS[0], directory, meta, restore=True)
    meter = Meter(session, deadline, Path(directory)/"resume_admission_observations")
    rng = torch.get_rng_state().clone(); started = time.perf_counter(); primary = None
    try:
        old = {p["process_id"]:p for p in before_owner["owner"]["processes"]}
        new = {p["process_id"]:p for p in session.owner.inspect("conditional")["processes"]}
        gate = dict(before=old, after=new, initial_view=session.view(), initial_meter=meter.totals(),
            raw_files_absent=True, raw_read_attempts=bank.raw_attempts,
            factory_is_none=session.factory is None, native_calls=0)
        write(Path(directory)/"RESUME_INITIAL.json", gate)
        if set(old) != set(new) or len(old) != 4: raise ValueError("all four restored members")
        for kind in old:
            if (new[kind]["epoch"] != old[kind]["epoch"]+1
                    or any(new[kind][k] != old[kind][k] for k in (
                        "revision", "state_digest", "status", "binding", "pending_operation"))):
                raise ValueError("one epoch fence preserving complete committed state")
        if (session.joint.control.get("conditional_slot") != 1
                or session.value() != before_owner["value"] or any(meter.totals().values())
                or bank.raw_attempts != 0 or session.factory is not None
                or model_flags(pool) != before_owner["model_flags"]):
            raise ValueError("restore must reuse the real stored paid plan")
        for slot in range(1,8):
            bound_time(deadline)
            dispatch_slot(session.joint, "conditional.slot"+str(slot), session.registry.raw_input)
            save_prefix(session, meter, directory, "RESUMED_SLOT_"+str(slot))
        cleanup_and_close(session.joint, "conditional")
        result = final_result(session, meter, directory, started, before_owner["physical"],
                              len(before_owner["observations"]))
        if (bank.raw_attempts != 0 or any(session.registry.raw_attempts.values())
                or not torch.equal(rng, torch.get_rng_state())):
            raise ValueError("fresh suffix raw-free/native-free/RNG-preserving contract")
        bank.verify_unchanged()
        gate.update(passed=True, suffix_physical=meter.totals(), suffix_slots=7,
            source_plan_digest=before_owner["value"]["query_sha256"],
            final_result_sha256=__import__("hashlib").sha256((Path(directory)/"RESULT.json").read_bytes()).hexdigest())
        write(Path(directory)/"RESUME_GATE.json", gate)
        return result
    except BaseException as error:
        primary = error
        preserve_failure(Path(directory)/"RESUME_FAILED.json", error, {
            "session":session.view, "meter":meter.totals, "native":session.native_history,
            "raw_attempts":lambda:bank.raw_attempts})
        raise
    finally:
        try: meter.close()
        except BaseException:
            if primary is None: raise
