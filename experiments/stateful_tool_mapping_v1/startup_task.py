"""External real SQLite owner; policy only sees complete admitted public bodies."""
import secrets
from experiments.stateful_tool_cas_v2 import store
from experiments.stateful_tool_loop_v2.common import sha
from experiments.stateful_tool_loop_v2.owner_worker import actual_tool
from experiments.stateful_tool_loop_v2.public_process import run_public, write
from experiments.stateful_tool_loop_v2.stage_planner_child import REQUEST
from .protocol import initial_view
from .startup_io import implementation

STATUSES = ("CONDITIONAL_STAGE_PROPOSAL", "AWAIT_FRESH_STAGE_READ", "CONDITIONAL_COMMIT_PROPOSAL",
            "AWAIT_FRESH_GOAL_READ", "OBSERVED_GOAL_STOP")


def make_plan(root, prepared, prior, parent_manifest):
    _, _, context = initial_view(prior["checkpoint"])
    # Exactly the originally authored deployment, not newly sampled semantics.
    # This owner-only mapping never enters a policy closure or stdin.
    info = store.create_database(root / "world.sqlite", context["deployment_id"], context["revision"],
        dict(zip(context["tokens"], store.FUNCTIONS, strict=True)), secrets.token_bytes(32), dict(a=17))
    calls = []
    for index, operation in enumerate(("probe", "probe", "probe", "read", "stage", "read", "commit", "read"), 1):
        suffix = f"probe_{index}" if index <= 3 else f"act_{index-3}"
        calls.append(dict(index=index, expected_operation=operation, request_id=prepared["run_id"]+"_"+suffix,
            source_id=prepared["source_ids"][index-1], episode_id=prepared["episode_id"]))
    return dict(schema="hepta.fixed-mapping-eight-call-owner-plan.v1", run_id=prepared["run_id"],
        frozen=prepared["frozen"], context=context, world_id=prepared["world_id"], private_tool_info=info,
        calls=calls, goal=289, initial_value=17, tool_budget=8, parent_manifest_sha256=parent_manifest,
        original_source_count=14, original_window_count=2, probe_schedule=[dict(token=f"k{i}", input=11) for i in range(4, 7)],
        mapping_semantics="original authored deployment preserved; hidden only at policy ingress; no new randomized world cohort",
        current_native_act_authorization=False, independent_science_n=0, adoption="NO_ADOPTION")


def require_sources(prepared):
    if implementation() != prepared["frozen"]:
        raise ValueError("complete frozen source/runtime changed before effect")


def probe(root, prepared, plan, plan_sha, index, proposed):
    require_sources(prepared)
    expected = dict(profile=store.PROFILE, deployment_id=plan["context"]["deployment_id"],
        revision=plan["context"]["revision"], request_id=plan["calls"][index-1]["request_id"],
        operation="probe", arguments=dict(token=f"k{index+3}", input=11))
    if proposed != expected:
        raise ValueError("public controller changed the fully frozen probe")
    return actual_tool(root, root / "worker", plan, plan_sha, index,
                       {key: proposed[key] for key in ("operation", "arguments")}, proposed)[0]


def act(root, prepared, plan, plan_sha, original, readiness, planner_identity):
    steps, intents, decisions = [], [], []
    action, previous = dict(operation="read", arguments=dict(object_key="a")), None
    for position, index in enumerate(range(4, 9)):
        require_sources(prepared)
        public, intent = actual_tool(root, root / "worker", plan, plan_sha, index, action, previous)
        steps.append(dict(body_utf8=public.decode("ascii"), body_sha256=sha(public)))
        if intent is not None:
            intents.append(intent)
        payload = dict(schema=REQUEST, operation_id=f"{prepared['run_id']}_decide_{position+1}", mode="decide",
            expected_identity=planner_identity, original_artifact_utf8=original.decode("ascii"),
            original_artifact_sha256=sha(original), goal=289, current_steps=steps, read_intents=intents)
        value, process = run_public(root / "planner" / f"child-{position+1:02}", root / "planner-code", payload)
        if (value["retained_artifact_utf8"].encode("ascii") != original or value["retained_artifact_sha256"] != sha(original)
                or len(value["actual_source_read_manifest"]) != 17 or len(value["actual_window_read_manifest"]) != 2
                or len(value["actual_task_read_manifest"]) != position+1 or value["consumer_identity"] != planner_identity):
            raise ValueError("actual planner omitted complete continued state or current task prefix")
        previous = value["decision"]
        write(root / "worker" / f"DECISION-{index:02}.json", previous)
        decisions.append(dict(decision=previous, process=process))
        if previous["status"] != STATUSES[position]:
            raise RuntimeError("actual public planner stopped or violated the frozen five-step task; no retry")
        action = previous["next_action"]
        if position == 0 and action["arguments"]["token"] != readiness["square_token"]:
            raise ValueError("actual task action did not consume the newly identified square mapping")
    if action is not None:
        raise ValueError("final real read did not stop the fixed task")
    return decisions
