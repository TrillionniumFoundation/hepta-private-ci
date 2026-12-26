"""Offline openai-agents 0.28.0 Runner, only in-memory fictional constants."""
import asyncio
from contextlib import ExitStack
import os
from secrets import token_hex
import socket
from unittest import IsolatedAsyncioTestCase,mock,skipUnless

from .test_session import fixture,ALIAS
from .session import View,Outcome


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","opt in to SDK 0.28.0")
class SDK(IsolatedAsyncioTestCase):
    def setUp(self):
        fixture(self)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.dict(os.environ,clear=True,OPENAI_AGENTS_DISABLE_TRACING="1"))
        for obj,key in ((socket,"getaddrinfo"),(socket.socket,"connect"),
                        (socket.socket,"connect_ex"),(socket.socket,"sendto")):
            blocker = stack.enter_context(mock.patch.object(obj,key,side_effect=AssertionError("network")))
            stack.callback(blocker.assert_not_called)
        from agents import get_trace_processors,set_trace_processors
        stack.callback(set_trace_processors,list(get_trace_processors()))
        set_trace_processors([])

    async def simulate(self,stop):
        from agents import Agent,RunConfig,Runner,function_tool
        from agents.stream_events import AgentUpdatedStreamEvent,RawResponsesStreamEvent,RunItemStreamEvent
        from agents.testing import ScriptedModel,assistant_message
        from openai.types.responses import ResponseFunctionToolCall

        executed = []
        @function_tool(name_override=ALIAS,failure_error_function=None)
        async def constant(position:int)->str:
            """Return a constant for the local fixture."""
            executed.append(position)
            await asyncio.sleep(0)
            return "fictional-output"

        def request(k):
            return ResponseFunctionToolCall(type="function_call",name=ALIAS,id=f"fixture-{k}",
                call_id=f"fictional-call-{k}",status="completed",arguments='{"position":'+str(k)+'}')
        script = ScriptedModel([[request(0),request(1)],[request(2)],[assistant_message("fictional-end")]],
                               emit_traces=False)
        agent = Agent(name="only-fixture",model=script,tools=[constant])
        session = self.owner.start(self.permit,token_hex(32),0,agent=agent)
        version = self.host.version(self.source,self.permit.shadow)
        hints = [session.begin(lambda:View(3,scope="known"),accepted=True)]
        stream = Runner.run_streamed(agent,"fictional-input",max_turns=3,run_config=RunConfig(
            tracing_disabled=True,trace_include_sensitive_data=False))
        n,results,closed = 0,0,False
        try:
            async for event in stream.stream_events():
                if isinstance(event,RawResponsesStreamEvent):
                    continue
                if isinstance(event,AgentUpdatedStreamEvent):
                    self.assertIs(event.new_agent,agent)
                    continue
                self.assertIsInstance(event,RunItemStreamEvent)
                n += 1
                if closed:
                    continue
                if stop and n==2:
                    with self.assertRaises(ValueError):
                        session.push(lambda:self.fail("declined item"),accepted=False)
                    closed = True
                    continue
                args = {}
                if event.name=="tool_output":
                    results += 1
                    # The host supplies these fictional positions, never a parsed SDK argument.
                    args["make_view"] = lambda:View(3,tuple(range(results)),scope="known")
                    if results in (1,3):
                        args["make_outcome"] = lambda:Outcome((0,1) if results==1 else (2,))
                hints.append(session.push(lambda:event,accepted=True,**args))
            script.assert_complete()
            self.assertEqual(n,7)
            self.assertEqual(sorted(executed),[0,1,2])
            self.assertEqual(stream.final_output,"fictional-end")
            if stop:
                self.assertIsNone(session.actor)
            else:
                self.assertEqual(session.finish(lambda:stream,accepted=True,success=True),"observed")
                self.assertEqual([(j,h.indices) for j,h in enumerate(hints) if h is not None],
                                 [(0,(0,)),(4,(2,)),(6,())])
            self.assertEqual(version,self.host.version(self.source,self.permit.shadow))
            db = self.host._store.db
            self.assertEqual(db.execute("SELECT count(*) FROM seen").fetchone()[0],0)
            dump = "\n".join(db.iterdump())
            self.assertNotIn("fictional-",dump)
            self.assertNotIn(ALIAS,dump)
        finally:
            session.abort()

    async def test_script(self):
        await self.simulate(False)

    async def test_declined(self):
        await self.simulate(True)
