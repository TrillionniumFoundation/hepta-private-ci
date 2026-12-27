"""Only a scripted model and synthetic public fixtures. No credentials, SDK tracing or network."""
from math import log2
import os
from secrets import token_bytes
from unittest import IsolatedAsyncioTestCase,skipUnless

from host.adapter import test_offline_runner as local
from . import Answers,LEARN_ANSWER,SCORE_ANSWER,Rejected
from .terminal import final_answer


@skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES")=="1","offline SDK 0.28.0 check")
class FinalItem(IsolatedAsyncioTestCase):
    setUp = local.OfflineRunnerTests.setUp

    async def test_grants_are_separate(self):
        from agents import Agent,RunConfig,Runner
        from agents.testing import ScriptedModel,assistant_message
        m = ScriptedModel([[assistant_message(local.ANSWER)]],emit_traces=False)
        agent = Agent(name="offline",model=m)
        run = Runner.run_streamed(agent,local.INPUT,run_config=RunConfig(
            tracing_disabled=True,trace_include_sensitive_data=False))
        async for _ in run.stream_events():
            pass
        m.assert_complete()
        self.assertEqual(run.final_output,local.ANSWER)
        h,src = Answers(),token_bytes(32)
        ok = dict(accepted=True,success=True)
        # Existing structured grant cannot read a reply.
        with self.assertRaises(Rejected):
            final_answer(h,src,token_bytes(32),self.fail,agent,learn=self.learn,**ok)
        read = h.grant(src,SCORE_ANSWER,approved=True,ttl_seconds=60)
        write = h.grant(src,LEARN_ANSWER,approved=True,ttl_seconds=60)
        first = final_answer(h,src,token_bytes(32),lambda:run,agent,score=read,learn=write,**ok)
        self.assertAlmostEqual(first.bits_per_symbol,log2(257))
        again = final_answer(h,src,token_bytes(32),lambda:run,agent,score=read,**ok)
        self.assertLess(again.bits_per_symbol,first.bits_per_symbol)
        self.assertEqual(h.withdraw(src),2)
        self.assertFalse(h._tables)
        self.assertFalse(self.host._store._read()[2].any())
