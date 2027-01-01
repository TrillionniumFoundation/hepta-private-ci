"""Control-flow contract for ORIGINAL stage -> numeric facts -> AlwaysRestore.

No SDK imports and no import-time effects. The offline test uses explicitly
labelled simulated ports. Those calls are NOT native transactions or SQL tests.
The future real adapter is in existing_owner_controller.py.
"""
from __future__ import annotations
import json

class FlowContractError(RuntimeError):
    pass

def freeze(value):
    return json.loads(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))

def need(ok, code):
    if not ok:
        raise FlowContractError(code)

def drive_once(ports):
    """No retries, acceptance branch, fallback lease or synthetic recovery.

    ports is a trusted, separately admitted controller boundary, never IR data.
    The finally block always executes for normal Python unwinding, including
    BaseException. SIGKILL, a hard CPU limit, process death, or an unconfirmed
    SDK child cannot be repaired by a Python finally: they remain UNKNOWN.
    """
    state = {"schema":"hepta.target-word.always-restore-flow.v2",
             "stage_attempted":False, "stage_returned":False, "stage_completed":False,
             "stage_rejection_independently_closed":False,
             "numeric_entered":False, "numeric_returned":False,
             "finally_entered":False, "restore_attempts":0,
             "restore_returned":False, "parent_byte_restore_confirmed":False,
             "complete_container_restore_confirmed":False,
             "postcommit_observation_returned":False,
             "unknown_preserved":False, "errors":[],
             "positive_acceptance_calls":0, "production_adoption_count":0,
             "pass":False}
    stage_head = None
    fact = None
    try:
        ports.note("STAGE_CALL_INTENT")
        state["stage_attempted"] = True
        # Every attempted stage is unconfirmed until the original restoration
        # and postcommit observations close it. A returned rejection alone is
        # not a validated native/SQL terminal and never proves zero calls.
        state["unknown_preserved"] = True
        reply = ports.stage()
        state["stage_returned"] = True
        # Establish the cleanup obligation BEFORE any further validation,
        # retention, numerical checks, reporting or fsync can fail.
        if type(reply) is dict and reply.get("status") == "staged":
            state["stage_completed"] = True
            stage_head = freeze(reply.get("head"))
        need(state["stage_completed"] and type(stage_head) is dict,
             "NO_COMPLETE_STAGED_HEAD")
        ports.validate_stage(reply)
        ports.note("STAGE_COMPLETE_CLEANUP_REQUIRED")
        native_container = ports.retain_and_check_candidate(stage_head)
        state["numeric_entered"] = True
        fact = ports.numeric_fact(stage_head, native_container)
        state["numeric_returned"] = True
        ports.validate_fact_identity(stage_head, native_container, fact)
        ports.note("NUMERIC_FACT_IDENTITY_ONLY")
    except BaseException as exc:
        state["errors"].append({"where":"body", "type":type(exc).__name__,
                                "message":str(exc)[:500]})
    finally:
        state["finally_entered"] = True
        # A failed note must not suppress the independent restoration attempt.
        try:
            ports.note("FINALLY_ENTERED")
        except BaseException as exc:
            state["errors"].append({"where":"finally_note",
                                    "type":type(exc).__name__, "message":str(exc)[:500]})
        if state["stage_completed"]:
            try:
                need(type(stage_head) is dict, "STAGED_HEAD_NOT_RECOVERED")
                need(ports.numeric_scope_closed_for_restore() is True,
                     "NUMERIC_SCOPE_TERMINATION_OR_PRIVATE_RESTORE_UNKNOWN")
                state["restore_attempts"] = 1
                # This must call ORIGINAL owner.decide with the ORIGINAL
                # negative policy artifact. There is no caller accepted flag.
                restored = ports.always_restore(stage_head)
                state["restore_returned"] = True
                need(type(restored) is dict
                     and restored.get("status") == "quality_rejected_rolled_back"
                     and restored.get("complete_parent_restored") is True,
                     "ORIGINAL_ALWAYS_RESTORE_NOT_CONFIRMED")
                state["parent_byte_restore_confirmed"] = True
                ports.retain_and_check_restoration(restored)
                state["complete_container_restore_confirmed"] = True
                ports.observe_original_commit()
                state["postcommit_observation_returned"] = True
                ports.note("ORIGINAL_RESTORATION_AND_POSTCOMMIT_CONFIRMED")
                state["unknown_preserved"] = False
            except BaseException as exc:
                state["unknown_preserved"] = True
                state["errors"].append({"where":"restore", "type":type(exc).__name__,
                                        "message":str(exc)[:500]})
        elif state["stage_attempted"]:
            # Exceptions, non-dicts, unknown statuses, and all returned
            # rejections remain unconfirmed here. This component does not
            # independently close rejection head/SQL/native evidence. Do not
            # replay, guess an inverse, or infer zero native calls.
            state["unknown_preserved"] = True
        try:
            ports.note("FLOW_FINISHED")
        except BaseException as exc:
            state["errors"].append({"where":"final_note", "type":type(exc).__name__,
                                    "message":str(exc)[:500]})
    state["numeric_fact_returned"] = fact is not None
    state["numeric_fact_is_acceptance_authority"] = False
    state["pass"] = bool(not state["errors"] and state["stage_completed"]
       and state["numeric_returned"] and state["finally_entered"]
       and state["restore_attempts"] == 1 and state["restore_returned"]
       and state["complete_container_restore_confirmed"]
       and state["postcommit_observation_returned"] and not state["unknown_preserved"])
    return state
