"""Two SDK turns of local tools. Counts precede the reviewer decision and every detail."""
import asyncio
from collections import Counter
from dataclasses import astuple
import json
from time import perf_counter_ns as now

from prefix import encoded
from stream_owner import require
from ..connection.model import begin, elapsed
from ..connection.public import answer, DIRECT, CONNECTION
from .model import preliminary
from .service import Approval
from .worker import check


def approve(n):
    # A single batch also has an absolute upper lifetime of 10 seconds, including SDK work.
    return Approval(n, n, 1, now()+10_000_000_000, True, True, True, True, True)


async def episode(desk, reader, db, batch, lease, mode, model, contract, seed):
    from agents import Agent, RunConfig, Runner, function_tool
    from agents.testing import ScriptedModel, assistant_message
    from agents.models.interface import ModelTracing
    from openai.types.responses import ResponseFunctionToolCall

    check(lease)
    state = Counter(n=len(batch), batches=1)
    initial = begin()
    rules = preliminary(mode, batch, model)
    state["policy"], state["policy_cpu"] = elapsed(initial)
    entered, seen, complete = asyncio.Event(), set(), set()
    receipt, chosen, final, carry = [], [], [], []
    scope = astuple(lease)

    async def count(name, slot):
        check(lease)
        require(slot not in seen and 0 <= slot < len(batch) and batch[slot][0] == name, "position")
        seen.add(slot)
        if len(seen) == len(batch):
            start = begin()
            counts, active, costs = desk.call("counts", scope, batch, rules)
            state["request"], state["request_cpu"] = elapsed(start)
            receipt.extend(counts)
            carry.append(active)
            for key, cost in zip(("early", "stored", "refs", "legs", "spills", "first_cpu"),
                                 costs, strict=True):
                state[key] = cost
            entered.set()
        await asyncio.wait_for(entered.wait(), timeout=8)
        complete.add(slot)
        return str(receipt[slot][0])

    def tool(name):
        @function_tool(name_override=name, failure_error_function=None)
        async def cardinality(slot: int) -> str:
            """Count alternatives at the authorized position."""
            return await count(name, slot)
        return cardinality

    @function_tool(name_override="review", failure_error_function=None)
    async def review() -> str:
        """Deliver only the records actually requested by the local consumer."""
        check(lease)
        require(len(complete) == len(receipt) == len(batch) and len(carry) == 1, "all counts first")
        counts = [n for n, _ in receipt]
        chosen.extend(reader.call("choose", scope, counts, contract, seed))
        state["count_time"] = now()-initial[0]
        active = carry.pop()
        check(lease)
        if not lease.details:
            raise PermissionError("detail grant absent")
        missing = [i for i in chosen if counts[i] and receipt[i][1] is None]
        supplements = {}
        if active:
            t = begin()
            rows, work = desk.call("more", scope, missing)
            state["rpc2"], state["rpc2_cpu"] = elapsed(t)
            state["extra"], state["expanded"], state["second_cpu"] = work
            state["second"] = 1
            supplements = dict(rows)
        require(list(supplements) == missing, "exact supplements")
        check(lease)
        final.extend([[i, [] if not counts[i] else
                      receipt[i][1] if receipt[i][1] is not None else supplements[i]] for i in chosen)
        accepted = reader.call("finish", scope, final)
        require(accepted == [len(chosen), sum(counts[i] for i in chosen)], "consumer accepted")
        state["delivery_time"] = now()-initial[0]
        state.update(positive=sum(n > 0 for n in counts), need=len(chosen), rows=accepted[1],
                     filled=sum(counts[i] > 0 for i in chosen),
                     matched=sum(counts[i] > 0 and rules[i] in "DLS" for i in chosen),
                     extras=len(missing), ready=sum(x is not None for _, x in receipt))
        return str(accepted[1])

    def call(i, method, args):
        return ResponseFunctionToolCall(type="function_call", id="item"+str(i), name=method,
                                        call_id="call"+str(i), arguments=json.dumps(args),
                                        status="completed")

    first = [call(i, key[0], {"slot": i}) for i, key in enumerate(batch)]
    fake = ScriptedModel([first, [call(len(first), "review", {})], [assistant_message("done")]],
                         emit_traces=False)
    agent = Agent(name="offline", model=fake, tools=[tool(DIRECT), tool(CONNECTION), review])
    try:
        t = begin()
        result = await Runner.run(agent, "local fixture", max_turns=3,
                                  run_config=RunConfig(tracing_disabled=True,
                                                       trace_include_sensitive_data=False))
        state["sdk"], state["sdk_cpu"] = elapsed(t)
        fake.assert_complete()
        require(result.final_output == "done" and len(fake.calls) == 3 and
                all(c.tracing is ModelTracing.DISABLED for c in fake.calls), "terminal")
        t = begin()
        visible = {e.raw_item["call_id"]: e.output for e in result.new_items
                   if e.type == "tool_call_output_item"}
        expected = [answer(db, key[1:], connect=key[0] == CONNECTION) for key in batch]
        if contract == "min":
            ranked = sorted((len(v), i) for i, v in enumerate(expected) if v)
            require(chosen == ([ranked[0][1]] if ranked else []), "independent minimum")
        require(len(visible) == len(batch)+1 and all(visible["call"+str(i)] == str(len(v))
                for i, v in enumerate(expected)), "every count")
        require(visible["call"+str(len(batch))] == str(state["rows"]), "final size")
        require(encoded(final) == encoded([[i, expected[i]] for i in chosen]), "ordered record mismatch")
        require(all(n == len(expected[i]) and (data is None or data == expected[i])
                    for i, (n, data) in enumerate(receipt)), "initial delivery")
        require(state["early"] <= len(batch) and state["extra"] <= state["extras"]
                and state["refs"] <= 8*len(batch) and state["legs"] <= 2*state["refs"],
                "bounded work")
        state["audit"], state["audit_cpu"] = elapsed(t)
        return state, chosen
    except BaseException:
        desk.call("cancel")
        reader.call("cancel")
        raise
