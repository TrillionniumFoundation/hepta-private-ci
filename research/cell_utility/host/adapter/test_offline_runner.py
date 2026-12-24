"""Opt-in local SDK 0.28.0 integration on a deliberately narrow scripted transcript.

Use the packaged agents.testing model (as in tests/test_scripted_model.py at
bc66eb31a815c818e1b5c22a712114dfd0e725a2). No imports from upstream tests.
The SDK invokes one pure fixture function. The shadow never dispatches anything.
"""
from contextlib import ExitStack, closing
import json
import os
from pathlib import Path
from secrets import token_hex
import socket
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, mock, skipUnless

from host import Controller, LEARN, SHADOW
from .projection import Exporter
from .receiver import Endpoint

ALIAS = "fixture_status_lookup"
INPUT = "synthetic_question_4831"
ARG = "synthetic_route_8123"
OUTPUT = "synthetic_result_5712"
ANSWER = "synthetic_message_3943"
CALL = "synthetic_call_4092"


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES") == "1", "opt in to SDK 0.28.0")
class OfflineRunnerTests(IsolatedAsyncioTestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = stack.enter_context(TemporaryDirectory())
        self.host = stack.enter_context(closing(Controller(
            Path(directory) / "owner.sqlite", "airline", create=True, clock=lambda: 10)))
        self.endpoint = Endpoint(self.host, {ALIAS: "get_flight_status"})
        self.source = token_hex(32)
        self.learn = self.endpoint.grant(self.source, LEARN, approved=True, until=60)

        # Local test tripwires, not an OS sandbox. No inherited provider credentials.
        stack.enter_context(mock.patch.dict(os.environ, clear=True,
                                            OPENAI_AGENTS_DISABLE_TRACING="1"))
        for obj, key in ((socket, "getaddrinfo"), (socket.socket, "connect"),
                         (socket.socket, "connect_ex"), (socket.socket, "sendto")):
            blocker = stack.enter_context(mock.patch.object(
                obj, key, side_effect=AssertionError("unexpected network operation")))
            stack.callback(blocker.assert_not_called)
        from agents import get_trace_processors, set_trace_processors
        stack.callback(set_trace_processors, list(get_trace_processors()))
        set_trace_processors([])

    async def episode(self, *, explicit_status=True, **grants):
        from agents import Agent, RunConfig, Runner, function_tool
        from agents.items import MessageOutputItem, ToolCallItem, ToolCallOutputItem
        from agents.models.interface import ModelTracing
        from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent
        from agents.stream_events import RunItemStreamEvent
        from agents.testing import ScriptedModel, assistant_message, function_call
        from openai.types.responses import ResponseFunctionToolCall

        @function_tool(name_override=ALIAS, failure_error_function=None)
        async def fixture(route: str) -> str:
            """Return a fixed value for the one fictional route."""
            if route != ARG:
                raise ValueError("unexpected route")
            return OUTPUT

        # Specify status at the model boundary. Never patch a received event.
        if explicit_status:
            call = ResponseFunctionToolCall(
                type="function_call", id="item_1", name=ALIAS, call_id=CALL,
                arguments=json.dumps({"route": ARG}), status="completed")
        else:
            call = function_call(ALIAS, {"route": ARG}, call_id=CALL, item_id="item_1")
        model = ScriptedModel([[call], [assistant_message(ANSWER)]], emit_traces=False)
        agent = Agent(name="fictional", model=model, tools=[fixture])
        channel = self.endpoint.start(self.source, token_hex(32), 0, **grants)
        exporter = Exporter.for_sdk(channel, agent)
        try:
            first = exporter.user(None, accepted=True)
            result = Runner.run_streamed(agent, INPUT, max_turns=2, run_config=RunConfig(
                tracing_disabled=True, trace_include_sensitive_data=False))
            items = []
            async for event in result.stream_events():
                if isinstance(event, RawResponsesStreamEvent):
                    continue
                if isinstance(event, AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent, agent)
                    continue
                self.assertIsInstance(event, RunItemStreamEvent)
                items.append(event)
            model.assert_complete()
            self.assertEqual(len(model.calls), 2)
            self.assertTrue(all(c.streamed and c.tracing is ModelTracing.DISABLED
                                for c in model.calls))
            self.assertTrue(result.is_complete)
            self.assertFalse(result.interruptions)
            self.assertEqual(result.final_output, ANSWER)
            self.assertEqual([(e.name, type(e.item)) for e in items], [
                ("tool_called", ToolCallItem), ("tool_output", ToolCallOutputItem),
                ("message_output_created", MessageOutputItem)])
            self.assertEqual(items[1].item.output, OUTPUT)
            self.assertEqual(items[1].item.raw_item["call_id"], CALL)
            self.assertEqual(items[0].item.raw_item.status, "completed" if explicit_status else None)
            # The fixture host accepts exactly this terminal, single-call exchange.
            # General streaming turn boundaries cannot be inferred from these names.
            exporter.turn(lambda: [items[0]], accepted=True)
            second = exporter.result(lambda: items[1], accepted=True)
            exporter.turn(lambda: [items[2]], accepted=True)
            return exporter.finish(success=True), first, second
        finally:
            exporter.abort()

    async def test_completed_call_learn_shadow_withdraw(self):
        self.assertEqual(await self.episode(learn=self.learn), ("learned", None, None))
        self.assertTrue(self.host._store._read()[2].any())
        shadow = self.endpoint.grant(self.source, SHADOW, approved=True, until=60)
        version = self.host.version(self.source, shadow)
        outcome, first, second = await self.episode(shadow=shadow)
        self.assertEqual(outcome, "observed")
        self.assertEqual((first.label, first.after_seq), ("get_flight_status", 0))
        self.assertEqual((second.label, second.after_seq), ("reply", 2))
        self.assertEqual(version, self.host.version(self.source, shadow))
        dump = "\n".join(self.host._store.db.iterdump())
        for marker in (ALIAS, INPUT, ARG, OUTPUT, ANSWER, CALL):
            self.assertFalse(marker in dump or marker.encode().hex().upper() in dump)
        self.assertEqual(self.host.withdraw(self.source), 2)
        self.assertFalse(any(row[-1] for row in self.endpoint.ledger()))
        self.assertFalse(self.host._store._read()[2].any())
        for grant in (dict(shadow=shadow), dict(learn=self.learn)):
            with self.assertRaises(PermissionError):
                self.endpoint.start(self.source, token_hex(32), 0, **grant)

    async def test_omitted_call_status_is_rejected_even_after_runner_success(self):
        with self.assertRaisesRegex(ValueError, "incomplete item"):
            await self.episode(learn=self.learn, explicit_status=False)
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(), (0,))
