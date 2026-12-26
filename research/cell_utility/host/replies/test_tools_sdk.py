"""An installed SDK and scripted synthetic two-call batch. No credential or model service."""
import os
from secrets import token_hex
from unittest import IsolatedAsyncioTestCase,skipUnless

from host.adapter import test_offline_runner as fixture
from host.adapter.live import VisibleRun
from .tools import finish,answer_source
from . import Answers,LEARN_ANSWER


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","local SDK 0.28.0")
class Combined(IsolatedAsyncioTestCase):
    setUp = fixture.OfflineRunnerTests.setUp

    async def simulate(self,group,allowed=True):
        from agents import Agent, RunConfig, Runner, function_tool
        from agents.testing import ScriptedModel,assistant_message
        from agents.stream_events import RunItemStreamEvent,AgentUpdatedStreamEvent,RawResponsesStreamEvent
        from openai.types.responses import ResponseFunctionToolCall
        actual = []

        @function_tool(name_override=fixture.ALIAS,failure_error_function=None)
        async def static_value(slot:int)->str:
            """Return an in-memory synthetic value for a test case."""
            actual.append(slot)
            return fixture.OUTPUT

        def call(j):
            return ResponseFunctionToolCall(type="function_call",name=fixture.ALIAS,
                call_id=fixture.CALL+str(j),id="test"+str(j),status="completed",
                arguments='{"slot":'+str(j)+'}')
        model = ScriptedModel([[call(1),call(2)],[assistant_message(fixture.ANSWER)]],emit_traces=False)
        a = Agent(name="offline",model=model,tools=[static_value])
        stream = VisibleRun.for_sdk(self.endpoint.start(self.source,group,0,learn=self.learn),a)
        try:
            stream.begin(accepted=True)
            result = Runner.run_streamed(a,fixture.INPUT,max_turns=2,run_config=RunConfig(
                tracing_disabled=True,trace_include_sensitive_data=False))
            async for event in result.stream_events():
                if isinstance(event,RawResponsesStreamEvent):
                    continue
                if isinstance(event,AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent,a)
                    continue
                self.assertIsInstance(event,RunItemStreamEvent)
                stream.push(lambda:event,accepted=True)
            model.assert_complete()
            self.assertEqual(sorted(actual),[1,2])
            self.assertEqual(result.final_output,fixture.ANSWER)
            return finish(stream,lambda:result,self.answers,lambda:fixture.ANSWER,
                          structure_approved=True,answer_approved=allowed,learn=self.permit,success=True)
        finally:
            stream.abort()

    async def test_two_functions_plus_answer(self):
        key = answer_source(self.source)
        self.answers = Answers()
        self.permit = self.answers.grant(key,LEARN_ANSWER,approved=True,ttl_seconds=60)
        group = token_hex(32)
        r = await self.simulate(group)
        self.assertEqual((r.structure,r.answer),('learned','learned'))
        self.assertTrue(self.host._store._read()[2].any())
        self.assertEqual(self.answers._tables[key][0][511],len(fixture.ANSWER)+1)
        self.assertEqual(self.answers.withdraw(key),1)
        self.assertEqual(self.host.withdraw(self.source),1)
        self.assertFalse(self.answers._tables)
        self.assertFalse(self.host._store._read()[2].any())

    async def test_structural_only(self):
        self.answers = Answers()
        self.permit = self.learn
        r = await self.simulate(token_hex(32),allowed=False)
        self.assertEqual((r.structure,r.answer),('learned','skipped'))
        self.assertFalse(self.answers._tables)

    async def test_continuation_with_two_tools(self):
        key = answer_source(self.source)
        self.answers = Answers(estimator='continuation')
        self.permit = self.answers.grant(key,LEARN_ANSWER,approved=True,ttl_seconds=60)
        result = await self.simulate(token_hex(32))
        self.assertEqual((result.structure,result.answer),('learned','learned'))
        self.assertIsNone(result.receipt.bits_per_symbol)
        self.assertEqual(sum(self.answers._index.counts[5].values()),len(fixture.ANSWER.encode())+1)
        self.assertEqual(self.answers.withdraw(key),1)
        self.assertFalse(any(self.answers._index.counts))
        self.assertTrue(self.host._store._read()[2].any())
        self.assertEqual(self.host.withdraw(self.source),1)
        self.assertFalse(self.host._store._read()[2].any())
