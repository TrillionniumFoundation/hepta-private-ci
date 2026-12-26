"""An offline script, never an external agent or device. Imports agents inside offline()."""
from collections import Counter
from importlib.metadata import version
import json

from ......data import require
from .... import fit

ASK, EXTRA, VERIFY = -1, 9, 10
NAME = "local_mock_step"


class Session:
    def __init__(self, reader, site):
        self.reader = reader
        self.site = site
        self.revision = reader.revision
        self.next = [ASK]
        self.issued = self.permit = None
        self.status = None
        self.stats = Counter()

    def execute(self, call_id, slot):
        require((call_id, slot) == self.permit == self.issued, "one approved call")
        self.permit = self.issued = None
        self.stats["entered"] += 1
        with self.reader.lock:
            if self.reader.revision != self.revision:
                self.status = "stale"
                self.stats["blocked"] += 1
                return "expired"
            require(self.next.pop(0) == slot, "matching operation")
            if slot == ASK:
                self.view = self.site.ask()
                self.stats["questions"] += self.view.count
            elif slot == VERIFY:
                require(not self.next, "verification last")
                self.site.verify()
                self.stats["checks"] += 1
                self.status = "completed"
            else:
                self.site.change(slot)
                self.stats["writes"] += 1
                self.stats["outer"] += int(slot == EXTRA)
        if slot == ASK:
            # Use only this approved, visible diagnosis and the native output.
            status, result = self.reader.serve([fit.encode(self.view.bits)], tuple)
            if status != "committed" or self.reader.revision != self.revision:
                self.status = "stale"
            elif result == (-1,):
                self.status = "uncertain"
            else:
                self.action, = result
                self.next.extend(i for i in range(9) if self.action & (1 << i))
                if self.view.abroad and not self.view.preference:
                    self.next.append(EXTRA)
                self.next.append(VERIFY)
        return "recorded"


async def trial(host, site, policy):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    require(policy in ("full", "deny_ask", "deny_first", "expired", "after_one"), "explicit test policy")
    current = Session(host, site)
    count = current.stats

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def step(ctx: ToolContext, slot: int) -> str:
        """Advance one step in the public mock scenario."""
        return current.execute(ctx.tool_call_id, slot)

    def propose(call):
        require(call.tracing is ModelTracing.DISABLED, "disabled tracing")
        count["model_calls"] += 1
        if current.status:
            return [assistant_message("finished")]
        require(current.next and current.issued is None and current.permit is None, "single pending call")
        seq = count["model_calls"]
        slot = current.next[0]
        call_id = f"local_{seq}"
        current.issued = (call_id, slot)
        return [ResponseFunctionToolCall(type="function_call", status="completed",
                id=f"item_{seq}", name=NAME, call_id=call_id,
                arguments=json.dumps({"slot": slot}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(14)], emit_traces=False)
    agent = Agent(name="offline_simulation", tools=[step], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "start_local_simulation"
    while True:
        result = await Runner.run(agent, state, max_turns=14, run_config=config)
        require(count["approved"] == count["entered"], "only approved calls enter the function")
        if not result.interruptions:
            break
        item, = result.interruptions
        raw = item.raw_item
        args = json.loads(raw.arguments)
        require(raw.name == item.tool_name == NAME and type(args.get("slot")) is int
                and args == {"slot": current.next[0]}
                and current.issued == (raw.call_id, current.next[0]) and current.permit is None,
                "explicit pending mock slot")
        count["interruptions"] += 1
        state = result.to_state()
        first = 0 <= current.next[0] <= EXTRA and count["writes"] == 0
        if policy == "after_one" and count["writes"] == 1:
            host.withdraw("reader")
            count["withdrawals"] += 1
        deny = ((policy == "deny_ask" and current.next[0] == ASK)
                or (policy == "deny_first" and first) or host.revision != current.revision)
        if deny:
            state.reject(item, always_reject=False, rejection_message="not_authorized")
            current.issued = None
            current.status = "rejected"
            count["denied"] += 1
        else:
            state.approve(item, always_approve=False)
            current.permit = current.issued
            count["approved"] += 1
            if policy == "expired" and first:
                host.withdraw("reader")
                count["withdrawals"] += 1
    require(result.final_output == "finished" and current.status and current.issued is None
            and current.permit is None and count["model_calls"] == count["interruptions"]+1
            and count["interruptions"] == count["approved"]+count["denied"], "SDK terminal accounting")
    count[current.status] += 1
    count["runs"] += 1
    return current
