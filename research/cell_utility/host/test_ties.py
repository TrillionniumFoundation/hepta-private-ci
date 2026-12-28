"""Demonstrations with ambiguous next actions must preserve the session."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from host import Controller,LEARN,SHADOW
from prefix import ACTIONS,root


class HostTies(unittest.TestCase):
    def exercise(self,domain,order):
        with TemporaryDirectory() as td,closing(Controller(
                Path(td)/"host.db",domain,create=True,clock=lambda:1)) as local:
            shadow_source = root("local viewer")
            shadow = local.grant(shadow_source,SHADOW,until=30,approved=True)
            user = dict(seq=0,kind="user",cues=[])
            def episode(i):
                return [user,dict(seq=1,kind="assistant",action=ACTIONS[domain][i],parallel=False),
                        dict(seq=2,kind="tool"),dict(seq=3,kind="assistant",action="reply",parallel=False)]
            for i in order:
                token = local.grant(root(i),LEARN,until=30,approved=True)
                train = local.start(root(i),root(["demo",i]),0,learn=token)
                for e in episode(i):
                    train.push(e)
                self.assertEqual(train.finish(success=True),"learned")
                if i==order[0]:
                    clear = local.start(shadow_source,root("clear"),0,shadow=shadow)
                    self.assertEqual(clear.push(user).label,ACTIONS[domain][i])
                    clear.cancel()
            rev = local.version(shadow_source,shadow)
            view = local.start(shadow_source,root("tie"),0,shadow=shadow,expected=rev)
            self.assertIsNone(view.push(user))
            self.assertIsNone(view.push(user))
            for step,event in enumerate(episode(order[0])[1:],1):
                hint = view.push(event)
                if step==2:
                    self.assertEqual(hint.label,"reply")
            self.assertEqual(view.finish(success=True),"observed")
            self.assertEqual(rev,local.version(shadow_source,shadow))
            fit = local.grant(shadow_source,LEARN,until=30,approved=True)
            combined = local.start(shadow_source,root("correction"),0,shadow=shadow,learn=fit)
            for e in episode(order[1]):
                if e["kind"]=="user":
                    self.assertIsNone(combined.push(e))
                else:
                    combined.push(e)
            self.assertEqual(combined.finish(success=True),"learned")
            fresh = local.start(shadow_source,root("next"),0,shadow=shadow)
            self.assertEqual(fresh.push(user).label,ACTIONS[domain][order[1]])
            fresh.cancel()
            local.withdraw(shadow_source)
            with self.assertRaises(PermissionError):
                local.start(shadow_source,root("stale"),0,shadow=shadow)

    def test_airline(self):
        for order in ((1,2),(2,1)):
            self.exercise("airline",order)

    def test_retail(self):
        for order in ((1,2),(2,1)):
            self.exercise("retail",order)
