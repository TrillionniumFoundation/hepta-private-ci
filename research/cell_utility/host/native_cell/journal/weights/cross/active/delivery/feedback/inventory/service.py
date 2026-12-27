"""Pinned public method projections. Only local aliases reach the synthetic SDK."""
from collections import Counter, defaultdict
from secrets import token_hex

from host.adapter.live import VisibleRun
from host.native_cell.utility.windows import window
from prefix import ACTIONS, read, split, task_root
from stream_owner import require
from ..drift.panel import TEACHERS
from .codec import ROUNDS, catalog


def projection(domain, messages, log):
    starts = [i for i, message in enumerate(messages) if message["role"] == "user"]
    log["pre_user"] += starts[0] if starts else len(messages)
    for lo, hi in zip(starts, starts[1:]+[len(messages)]):
        turn = messages[lo:hi]
        sizes = window(turn)
        if sizes is None:
            log["dropped_windows"] += 1
            continue
        batches = tuple(tuple(ACTIONS[domain].index(call["name"]) for call in m["tool_calls"])
                        for m in turn if m["role"] == "assistant" and m.get("tool_calls"))
        require(tuple(min(2, len(b)) for b in batches) == sizes and all(all(b) for b in batches), "whitelist")
        yield batches


def panel(archive, domain):
    roster, collected = None, {}
    logs = {stage: Counter() for stage in ROUNDS}
    for teacher in TEACHERS:
        tasks, episodes = read(archive, domain, teacher)
        require(roster is None or roster == tasks, "same tasks")
        roster = tasks
        by_key = defaultdict(list)
        for ep in episodes:
            by_key[task_root(domain, ep["task_id"])].append(ep)
        for task in roster:
            rows = sorted(by_key[task], key=lambda ep: ep["trial"])
            require(len(rows) == 4, "inventory")
            for j, row in enumerate(rows):
                collected[task, j, teacher] = row["messages"]
    early, late = split(roster)
    first = [(key, 0, TEACHERS[i % 3]) for i, key in enumerate(roster)]
    extra = [(key, j, teacher) for j in (1, 2, 3) for key in late for teacher in TEACHERS]
    require(len(set(first+extra)) == len(first)+len(extra), "duplicate trial")
    data = {}
    for stage, subset in zip(ROUNDS, (first[:len(early)], first[len(early):], extra)):
        log = logs[stage]
        data[stage] = []
        for key in subset:
            log["requested"] += 1
            windows = tuple(projection(domain, collected[key], log))
            if not windows:
                log["empty"] += 1
                continue
            data[stage].append(windows)
    return data, logs


async def observe(owner, shadow, groups):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    ran = Counter()

    def marker(name):
        @function_tool(name_override=name, failure_error_function=None)
        async def inert() -> str:
            """Offline fixture marker."""
            ran[owner.endpoint.names[name]] += 1
            return "fixture_tool_marker"
        return inert

    def call(i, j, index):
        return ResponseFunctionToolCall(type="function_call", status="completed", name=f"inventory_{index}",
                                        call_id=f"fixture_call_{i}_{j}", id=f"item_{i}_{j}", arguments="{}")

    script = [[call(i, j, x) for j, x in enumerate(group)] for i, group in enumerate(groups)]
    model = ScriptedModel([*script, [assistant_message("fixture_answer_marker")]], emit_traces=False)
    names = catalog(owner.endpoint.domain)
    agent = Agent(name="local_inventory", model=model, tools=[marker(k) for k in names])
    channel = owner.endpoint.start(shadow[0], token_hex(32), 0, shadow=shadow[1])
    observer = VisibleRun.for_sdk(channel, agent)
    actual, pending = [], []
    try:
        observer.begin(accepted=True)
        config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
        run = Runner.run_streamed(agent, "fixture_question_marker", max_turns=65, run_config=config)
        async for item in run.stream_events():
            if isinstance(item, RawResponsesStreamEvent):
                continue
            if isinstance(item, AgentUpdatedStreamEvent):
                require(item.new_agent is agent, "handoff")
                continue
            require(isinstance(item, RunItemStreamEvent), "stream type")
            observer.push(lambda: item, accepted=True)
            if item.name == "tool_called":
                key = observer.pending[-1]["item"]["raw_item"]["name"]
                pending.append(owner.endpoint.names[key])
            elif item.name == "tool_output" and not channel.remaining:
                require(bool(pending), "unmatched output")
                actual.append(tuple(pending))
                pending.clear()
        model.assert_complete()
        require(all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls), "no traces")
        require(not pending and run.final_output == "fixture_answer_marker", "complete reply")
        require(observer.finish(lambda: run, accepted=True, success=True) == "observed", "terminal")
        require(tuple(actual) == groups and ran == Counter(x for batch in actual for x in batch),
                "event / execution agreement")
        return tuple(actual)
    finally:
        observer.abort()
