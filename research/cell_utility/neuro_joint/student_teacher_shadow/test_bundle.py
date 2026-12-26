"""The same authorized model used on archive trials can run without loading the archive."""
import os
from secrets import token_hex
from unittest import IsolatedAsyncioTestCase,TestCase,skipUnless

from . import bundle,test_sdk
from .session import ACTIONS_R,Outcome,View
from .test_session import ALIAS,READ,fixture,FIRST,CALL,RETURN,LAST


def install(test):
    test.owner.revoke(test.permit)
    test.owner = bundle.attach(test.host,{ALIAS:ACTIONS_R[READ]})
    test.permit = test.owner.grant(test.source,until=60,approved=True,approve_slots=True)


class Aggregate(TestCase):
    def test_model(self):
        fixture(self)
        install(self)
        episode = self.owner.start(self.permit,token_hex(32),0)
        try:
            results = [episode.push(lambda:z,accepted=True) for z in (FIRST,CALL,RETURN,LAST)]
            self.assertEqual(results[0].indices,())
            self.assertEqual(results[1:3],[None,None])
            self.assertEqual(results[3].indices,(2,))
            self.assertEqual(episode.finish(success=True,accepted=True),"observed")
        finally:
            episode.abort()


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","opt in to SDK 0.28.0")
class AggregateSDK(IsolatedAsyncioTestCase):
    setUp = test_sdk.SDK.setUp

    async def test_runner(self):
        from agents import Agent,RunConfig,Runner,function_tool
        from agents.stream_events import AgentUpdatedStreamEvent,RawResponsesStreamEvent,RunItemStreamEvent
        from agents.testing import ScriptedModel,assistant_message
        from openai.types.responses import ResponseFunctionToolCall

        install(self)
        @function_tool(name_override=ALIAS,failure_error_function=None)
        async def fixture_only(i:int)->str:
            """Emit an observation with no changes."""
            return "ok"

        calls = [ResponseFunctionToolCall(type="function_call",name=ALIAS,status="completed",
                 id=f"example-{i}",call_id=f"run-{i}",arguments='{"i":'+str(i)+'}') for i in (0,1)]
        script = ScriptedModel([calls,[assistant_message("done")]],emit_traces=False)
        agent = Agent(name="example",model=script,tools=[fixture_only])
        session = self.owner.start(self.permit,token_hex(32),0,agent=agent)
        try:
            hints = [session.begin(lambda:View(3,scope="known"),accepted=True)]
            stream = Runner.run_streamed(agent,"example",max_turns=2,run_config=RunConfig(
                tracing_disabled=True,trace_include_sensitive_data=False))
            outputs = 0
            async for event in stream.stream_events():
                if isinstance(event,RawResponsesStreamEvent):
                    continue
                if isinstance(event,AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent,agent)
                    continue
                self.assertIsInstance(event,RunItemStreamEvent)
                opts = {}
                if event.name=="tool_output":
                    outputs += 1
                    if outputs==1:
                        opts["make_outcome"] = lambda:Outcome((0,1))
                    opts["make_view"] = lambda:View(3,tuple(range(outputs)),scope="known")
                hints.append(session.push(lambda:event,accepted=True,**opts))
            script.assert_complete()
            self.assertEqual(outputs,2)
            self.assertEqual([(j,z.indices) for j,z in enumerate(hints) if z is not None],[(0,()),(4,(2,))])
            self.assertEqual(session.finish(lambda:stream,accepted=True,success=True),"observed")
            self.assertFalse(self.host._store._read()[2].any())
        finally:
            session.abort()
