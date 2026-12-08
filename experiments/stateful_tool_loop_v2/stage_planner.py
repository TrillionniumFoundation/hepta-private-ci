"""Consume the full v3 state; the original v2 producer source remains frozen."""

from .stage_belief import restore
from .common import I64_MAX, canonical, fields, function_values, integer, name, nonce, sha
from .exposure import parse


INTENT = "hepta.current-tool-read-intent.v2"


def bind_read(value, intent, history):
    """Data binding only: the actual owner must create this intent before dispatch."""
    fields(intent, ("schema", "context_id", "world_id", "episode_id", "request_id", "object_key"))
    if intent["schema"] != INTENT:
        raise ValueError("explicit current read intent required")
    for key in ("context_id", "world_id", "episode_id"):
        nonce(intent[key])
    for key in ("request_id", "object_key"):
        name(intent[key])
    request = value["request"]
    if (value["context"]["context_id"] != intent["context_id"] or value["world_id"] != intent["world_id"]
            or value["episode_id"] != intent["episode_id"] or request["request_id"] != intent["request_id"]
            or request["operation"] != "read" or request["arguments"] != dict(object_key=intent["object_key"])):
        raise ValueError("actual read body differs from its pre-dispatch public intent")
    key = (intent["context_id"], intent["world_id"], intent["request_id"])
    if any(old["source_id"] == value["source_id"] or (old["context"]["context_id"], old["world_id"],
            old["request"]["request_id"]) == key for old in history):
        raise ValueError("historical checkpoint source or request cannot become a current read")
    observed = value["observation"]
    return observed["outcome"] if observed["resolution"] == "new" and observed["outcome"]["status"] == "OBSERVED" else None


def decide(state, goal, raw_steps, read_intents):
    """Every proposed mutation depends on the complete actual public prefix."""
    integer(goal, -10**12, 10**12)
    if type(raw_steps) is not list or not 1 <= len(raw_steps) <= 5:
        raise ValueError("one bounded actual task prefix required")
    if type(read_intents) is not list or len(read_intents) != (len(raw_steps)+1)//2:
        raise ValueError("one pre-dispatch intent for each actual read required")
    restored_sources, restored_windows = restore(state)
    history = [parse(raw) for raw in restored_sources]
    steps = [parse(raw) for raw in raw_steps]
    historical_ids = {value["source_id"] for value in history}
    historical_keys = {(value["context"]["context_id"], value["world_id"], value["request"]["request_id"]) for value in history}
    if any(value["source_id"] in historical_ids or (value["context"]["context_id"], value["world_id"],
            value["request"]["request_id"]) in historical_keys for value in steps):
        raise ValueError("historical checkpoint exposure cannot become a current task step")
    first = steps[0]
    if len({v["source_id"] for v in steps}) != len(steps) or len({v["request"]["request_id"] for v in steps}) != len(steps):
        raise ValueError("current task steps require distinct source and request identities")
    if any(any(v[key] != first[key] for key in ("context", "world_id", "episode_id")) for v in steps):
        raise ValueError("one task prefix cannot cross context, world or episode")
    reads = [bind_read(steps[i], read_intents[i//2], history) for i in range(0, len(steps), 2)]
    if len({intent["object_key"] for intent in read_intents}) != 1:
        raise ValueError("all current reads must name the same object")
    object_key = read_intents[0]["object_key"]
    base = dict(schema="hepta.conditional-stage-memory-decision.v3", goal=goal, observed_prefix_length=len(steps),
        current_body_sha256=[sha(raw) for raw in raw_steps], read_intents=read_intents,
        memory_schema=state["schema"], memory_status=state["derived"]["status"],
        memory_checkpoint_sha256=sha((canonical(state)+"\n").encode("ascii")),
        memory_source_sha256=[sha(raw) for raw in restored_sources],
        memory_stage_windows=restored_windows,
        memory_window_sha256=[sha(canonical(w).encode("ascii")) for w in restored_windows],
        checkpoint_recomputations=1,
        checkpoint_arithmetic_function_evaluations=state["derived"]["arithmetic_function_evaluations"],
        checkpoint_enumeration_nodes=state["derived"]["enumeration_nodes"],
        conditional_arithmetic_evaluations=0, native_authority=False, qualified_risk=None,
        adoption_status="NO_ADOPTION", independent_science_n=0,
        scope="conditional proposal or goal observed at the final fresh read; external owner supplies current custody")
    def result(status, reason, action=None):
        return dict(base, status=status, reason=reason, next_action=action)
    if state["derived"]["status"] != "CONDITIONAL_COMPATIBLE":
        return result("HOLD_UNKNOWN", "complete_memory_contains_inconsistent_context")
    belief = next((b for b in state["derived"]["contexts"] if b["context"] == first["context"]), None)
    if belief is None or belief["status"] != "CONDITIONAL_COMPATIBLE":
        return result("HOLD_UNKNOWN", "no_compatible_current_context")
    if any(value is None for value in reads):
        return result("HOLD_UNKNOWN", "current_read_unresolved_rejected_or_historical")
    current = reads[0]
    if current["staged_value"] is not None:
        return result("HOLD_UNKNOWN", "initial_pending_stage_requires_separate_resolution")
    if current["value"] == goal:
        return result("OBSERVED_GOAL_STOP" if len(steps) == 1 else "HOLD_UNKNOWN", "goal_already_observed_at_initial_read")
    if abs(current["value"]) > 1000000 or current["version"] >= I64_MAX or current["stage_revision"] > I64_MAX-2:
        return result("HOLD_UNKNOWN", "registered_domain_or_cas_capacity_exhausted")
    values = function_values(current["value"])
    base["conditional_arithmetic_evaluations"] = len(values)
    candidates = [token for token, functions in sorted(belief["possibilities"].items())
        if functions and all(values[f] == goal for f in functions)]
    if not candidates:
        return result("HOLD_UNKNOWN", "no_token_has_the_target_under_every_compatible_function")
    v, r = current["version"], current["stage_revision"]
    stage = dict(operation="stage", arguments=dict(object_key=object_key, token=candidates[0],
        expected_version=v, expected_stage_revision=r))
    if len(steps) == 1:
        return result("CONDITIONAL_STAGE_PROPOSAL", "all_compatible_functions_match_goal", stage)
    def actual_action(index, action, expected):
        value = steps[index]
        return (all(value["request"][key] == action[key] for key in ("operation", "arguments"))
            and value["observation"] == dict(resolution="new", outcome=expected))
    if not actual_action(1, stage, dict(status="ACCEPTED", version=v, stage_revision=r+1)):
        return result("HOLD_UNKNOWN", "actual_stage_differs_or_is_not_new_accepted")
    read = dict(operation="read", arguments=dict(object_key=object_key))
    if len(steps) == 2:
        return result("AWAIT_FRESH_STAGE_READ", "stage_ack_is_not_a_value_observation", read)
    expected_stage = dict(status="OBSERVED", value=current["value"], version=v, stage_revision=r+1,
        staged_value=goal, staged_base=v)
    if reads[1] != expected_stage:
        return result("HOLD_UNKNOWN", "actual_staged_read_does_not_confirm_the_planned_goal_and_versions")
    commit = dict(operation="commit", arguments=dict(object_key=object_key,
        expected_version=reads[1]["version"], expected_stage_revision=reads[1]["stage_revision"]))
    if len(steps) == 3:
        return result("CONDITIONAL_COMMIT_PROPOSAL", "actual_stage_confirmed_at_both_versions", commit)
    if not actual_action(3, commit, dict(status="ACCEPTED", version=v+1, stage_revision=r+2)):
        return result("HOLD_UNKNOWN", "actual_commit_differs_or_is_not_new_accepted")
    if len(steps) == 4:
        return result("AWAIT_FRESH_GOAL_READ", "commit_ack_is_not_goal_verification", read)
    expected_goal = dict(status="OBSERVED", value=goal, version=v+1, stage_revision=r+2,
        staged_value=None, staged_base=None)
    if reads[2] != expected_goal:
        return result("HOLD_UNKNOWN", "final_fresh_read_does_not_confirm_goal_and_clean_stage")
    return result("OBSERVED_GOAL_STOP", "goal_and_clean_stage_observed_by_independent_fresh_tool_read")
