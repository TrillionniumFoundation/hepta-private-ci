"""Real Runner, no network calls, no credentials, only a pure synthetic tool."""
import asyncio
import os
from secrets import token_hex
from unittest import IsolatedAsyncioTestCase,skipUnless

from host import SHADOW
from . import test_offline_runner as local
from .live import VisibleRun


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","opt in to SDK 0.28.0")
class ToolRoundTests(IsolatedAsyncioTestCase):
    setUp = local.OfflineRunnerTests.setUp

    async def stream(self,*,grant,cancel=False):
        from agents import Agent, RunConfig, Runner, function_tool
        from agents.testing import ScriptedModel,assistant_message
        from agents.stream_events import AgentUpdatedStreamEvent,RunItemStreamEvent,RawResponsesStreamEvent
        from openai.types.responses import ResponseFunctionToolCall
        @function_tool(name_override=local.ALIAS,failure_error_function=None)
        async def fixed(slot:int)->str:
            """Return a synthetic observation for this fixture only."""
            await asyncio.sleep(0)
            return local.OUTPUT+str(slot)
        def call(s):
            return ResponseFunctionToolCall(type="function_call",name=local.ALIAS,
                call_id=local.CALL+str(s),id="stub"+str(s),status="completed",
                arguments='{"slot":'+str(s)+'}')
        model = ScriptedModel([[call(1),call(2)],[call(3)],[assistant_message(local.ANSWER)]],
                              emit_traces=False)
        agent = Agent(name="test",model=model,tools=[fixed])
        ch = self.endpoint.start(self.source,token_hex(32),0,**grant)
        stream = VisibleRun.for_sdk(ch,agent)
        try:
            hints = [stream.begin(accepted=True)]
            run = Runner.run_streamed(agent,local.INPUT,max_turns=3,run_config=RunConfig(
                tracing_disabled=True,trace_include_sensitive_data=False))
            order = []
            async for event in run.stream_events():
                if isinstance(event,RawResponsesStreamEvent):
                    continue
                if isinstance(event,AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent,agent)
                    continue
                self.assertIsInstance(event,RunItemStreamEvent)
                order.append(event.name)
                if cancel and len(order)==2:
                    # The host cancels observation; the original scripted task still completes.
                    stream.abort()
                if not cancel or len(order)<2:
                    hints.append(stream.push(lambda:event,accepted=True))
            model.assert_complete()
            self.assertEqual(order,["tool_called"]*2+["tool_output"]*2+
                             ["tool_called","tool_output","message_output_created"])
            self.assertEqual(run.final_output,local.ANSWER)
            self.assertEqual(len(model.calls),3)
            if cancel:
                self.assertIsNone(stream.sink._agent)
                return None
            return stream.finish(lambda:run,accepted=True,success=True),hints
        finally:
            stream.abort()

    async def test_live(self):
        status,hints = await self.stream(grant=dict(learn=self.learn))
        self.assertEqual((status,hints),("learned",[None]*8))
        shadow = self.endpoint.grant(self.source,SHADOW,until=60,approved=True)
        before = self.host.version(self.source,shadow)
        status,hints = await self.stream(grant=dict(shadow=shadow))
        self.assertEqual(status,"observed")
        self.assertEqual([j for j,z in enumerate(hints) if z is not None],[0,4,6])
        self.assertEqual(before,self.host.version(self.source,shadow))
        self.assertEqual(self.host.withdraw(self.source),2)
        self.assertFalse(self.host._store._read()[2].any())

    async def test_stop_observation(self):
        self.assertIsNone(await self.stream(grant=dict(learn=self.learn),cancel=True))
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(),(0,))
