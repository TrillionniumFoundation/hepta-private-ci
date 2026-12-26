"""Only a trusted local host owns the transient scope and pending receipts."""
from itertools import count
from typing import NamedTuple
from time import perf_counter_ns as clock

from stream_owner import require
from .......bridge import METHOD

SERIAL = count(1)


class Receipt(NamedTuple):
    scope: object
    number: int
    raw: object


class Scope:
    def __init__(self):
        self.key = object()
        self.sequence = next(SERIAL)
        self.receipts = []
        self.used = 0
        self.verified = False

    def call(self, n):
        from openai.types.responses import ResponseFunctionToolCall
        require(n in (1, 2), "synthetic schedule")
        stem = f"local_{self.sequence}_{n}"
        return ResponseFunctionToolCall(type="function_call", name=METHOD, status="completed",
                                        call_id=stem, id=f"item_{stem}",
                                        arguments='{"slot":'+str(n)+'}')

    def match(self, raw, n):
        expected = self.call(n)
        require(type(raw) is type(expected) and raw == expected, "different invocation")

    def issue(self, raw, n):
        require(n == self.used+1 == len(self.receipts)+1 and not self.verified,
                "one outstanding receipt")
        self.match(raw, n)
        record = Receipt(self.key, n, raw)
        self.receipts.append(record)
        return record

    def consume(self, record, n):
        require(record.scope is self.key and n == record.number == self.used+1
                and n <= len(self.receipts) and self.receipts[n-1] is record,
                "wrong task or consumed")
        self.used += 1

    def final(self, run, agent, approvals, actual, stats):
        started = clock()
        require(run.is_complete is True and run.last_agent is agent and run.interruptions == [],
                "not final")
        require(not self.verified and actual == self.used == len(approvals) == len(self.receipts)
                and len(run.new_items) == 3*actual+1, "missing receipt")
        keep = []
        for i, ticket in enumerate(approvals):
            require(ticket.scope is self.key and ticket is self.receipts[i]
                    and ticket.number == i+1, "different approval")
            call, decision, output = run.new_items[3*i:3*i+3]
            require(call.type == "tool_call_item" and decision.type == "tool_approval_item"
                    and output.type == "tool_call_output_item", "order")
            require(call.agent is agent and decision.agent is agent and decision.tool_name == METHOD,
                    "agent mismatch")
            self.match(call.raw_item, i+1)
            self.match(decision.raw_item, i+1)
            require(call.raw_item == decision.raw_item == ticket.raw, "receipt mismatch")
            keep.extend((call, output))
        require(run.new_items[-1].type == "message_output_item", "terminal")
        self.verified = True
        keep.append(run.new_items[-1])
        stats.update(checked=actual, projected=1, projection_ns=clock()-started)
        return dict(is_complete=run.is_complete, interruptions=run.interruptions,
                    last_agent=run.last_agent, new_items=keep, raw_responses=run.raw_responses)

    async def restore(self, run, agent, n, stats):
        from agents import RunState
        before, = run.interruptions
        self.match(before.raw_item, n)
        state = run.to_state()
        start = clock()
        raw = state.to_string(include_tracing_api_key=False)
        encoded = clock()
        current = await RunState.from_string(agent, raw)
        decoded = clock()
        after, = current.get_interruptions()
        require(after.agent is agent and after.tool_name == METHOD, "task agent")
        self.match(after.raw_item, n)
        require(before.raw_item == after.raw_item, "restore mismatch")
        stats.update(restored=1, memory_bytes=len(raw.encode()), encode_ns=encoded-start,
                     decode_ns=decoded-encoded, approval_new=int(before is not after),
                     raw_new=int(before.raw_item is not after.raw_item))
        return current, after
