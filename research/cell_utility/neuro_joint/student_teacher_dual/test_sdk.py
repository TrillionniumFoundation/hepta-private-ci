"""Local Runner. No provider credentials, network, order arguments or operational tools."""
import os
from secrets import token_hex
from unittest import IsolatedAsyncioTestCase,skipUnless

from ..student_teacher_shadow import test_sdk as previous
from .test_session import ALIAS,READ,BOTH,TRAIN,VIEW
from . import session as s


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","opt in to SDK 0.28.0")
class DualSDK(IsolatedAsyncioTestCase):
    def setUp(self):
        previous.SDK.setUp(self)
        self.owner.revoke(self.permit)
        self.owner = s.Local(self.host,{ALIAS:s.slot.ACTIONS_R[READ]})
        self.learn = self.owner.learn(self.source,until=60,approved=True)
        self.permit = self.owner.slots.grant(self.source,until=60,approved=True,approve_slots=True)

    async def trial(self,grants,group=None,show=None):
        from agents import Agent,RunConfig,Runner,function_tool
        from agents.stream_events import AgentUpdatedStreamEvent,RawResponsesStreamEvent,RunItemStreamEvent
        from agents.testing import ScriptedModel,assistant_message
        from openai.types.responses import ResponseFunctionToolCall

        @function_tool(name_override=ALIAS,failure_error_function=None)
        async def fixed(fixture:int)->str:
            """An inert observation used in a local script."""
            return "example-only"

        calls = [ResponseFunctionToolCall(type="function_call",name=ALIAS,status="completed",
                 id=f"fixture-{i}",call_id=f"sample-{i}",arguments='{"fixture":'+str(i)+'}') for i in (0,1)]
        script = ScriptedModel([calls,[assistant_message("done")]],emit_traces=False)
        agent = Agent(name="example",model=script,tools=[fixed])
        ephemeral = self.owner.start(self.source,group or token_hex(32),0,agent=agent,
                                     learn=self.learn if grants.get("learning") else None,
                                     permit=self.permit if grants.get("shadow") else None)
        enabled = grants.get("shadow",False) if show is None else show
        def projection():
            self.assertTrue(enabled,"position projection outside scope")
            return s.slot.View(3,tuple(range(outputs)),scope="known")
        def feedback():
            self.assertTrue(enabled,"outcome projection outside scope")
            return s.slot.Outcome((0,1))
        outputs = 0
        try:
            hints = [ephemeral.begin(projection,**grants)]
            stream = Runner.run_streamed(agent,"example",max_turns=2,run_config=RunConfig(
                tracing_disabled=True,trace_include_sensitive_data=False))
            async for event in stream.stream_events():
                if isinstance(event,RawResponsesStreamEvent):
                    continue
                if isinstance(event,AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent,agent)
                    continue
                self.assertIsInstance(event,RunItemStreamEvent)
                options = {}
                if event.name=="tool_output":
                    outputs += 1
                    options["make_view"] = projection
                    if outputs==1:
                        options["make_outcome"] = feedback
                hints.append(ephemeral.item(lambda:event,**options,**grants))
            script.assert_complete()
            self.assertEqual(stream.final_output,"done")
            self.assertEqual(outputs,2)
            return ephemeral.finish(lambda:stream,success=True,**grants),hints
        finally:
            ephemeral.abort()

    async def test_matrix(self):
        with self.assertRaises(ValueError):
            self.owner.start(self.source,token_hex(32),0,agent=object())
        status,hints = await self.trial(VIEW)
        self.assertEqual(status,"observed")
        self.assertFalse(any(h.structural for h in hints if h))
        self.assertEqual(await self.trial(TRAIN),("learned",[None]*6))
        before = self.host._store._read()[2].copy()
        group = token_hex(32)
        status,hints = await self.trial(BOTH,group)
        self.assertEqual(status,"learned")
        self.assertEqual([(j,h.structural.label,h.positions.indices) for j,h in enumerate(hints) if h],
                         [(0,"get_order_details",()),(4,"reply",(2,))])
        self.assertEqual(await self.trial(BOTH,group,show=False),("duplicate",[None]*6))
        self.assertTrue((self.host._store._read()[2]==2*before).all())
        self.assertTrue(self.host.revoke(self.learn))
        self.assertFalse(self.host._store._read()[2].any())
        status,hints = await self.trial(VIEW)
        self.assertEqual(status,"observed")
        self.assertFalse(any(h.structural for h in hints if h))
        self.assertEqual(hints[4].positions.indices,(2,))
        self.assertNotIn("example-only","\n".join(self.host._store.db.iterdump()))
