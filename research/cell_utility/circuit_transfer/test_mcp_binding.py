import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from teachers import prefix
from host import Controller,LEARN,SHADOW
from mcp_binding import Observer,TOOLS


class TestObserver(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.time=10
        self.app=Controller(Path(tmp.name)/"trial.sqlite","airline",create=True,clock=lambda:self.time)
        self.addCleanup(self.app.close)
        self.source=prefix.root(["simulation","test"])
        self.learn=self.app.grant(self.source,LEARN,until=30,approved=True)
        self.shadow=self.app.grant(self.source,SHADOW,until=20,approved=True)

    def observer(self,n,**auth):
        return Observer(self.app.start(self.source,prefix.root(["mock",n]),0,**auth))

    def empty(self):
        return not self.app._store._read()[2].any()

    def test_roles(self):
        with self.assertRaises(ValueError):
            self.observer(1)
        with self.assertRaises(ValueError):
            self.app.grant("b"*64,LEARN,until=20)
        with self.assertRaises(PermissionError):
            self.observer(2,learn=self.shadow)
        for args,status in (({"shadow":self.shadow},"observed"),({"learn":self.learn},"learned")):
            obs=self.observer(3,**args)
            self.assertIsNone(obs.begin())
            obs.issued(TOOLS[0])
            self.assertIsNone(obs.completed(verified=True))
            self.assertEqual(obs.finish(terminal_ok=True),status)
            self.assertEqual(self.empty(),status=="observed")
        self.assertEqual(self.app.withdraw(self.source),2)
        self.assertTrue(self.empty())

    def test_inflight(self):
        obs=self.observer(1,learn=self.learn,shadow=self.shadow)
        obs.begin()
        obs.issued(TOOLS[0])
        self.app.revoke(self.learn)
        with self.assertRaises(PermissionError):
            obs.completed(verified=True)
        with self.assertRaises(ValueError):
            obs.finish(terminal_ok=True)
        self.assertTrue(self.empty())

    def test_expiry(self):
        obs=self.observer(1,learn=self.learn,shadow=self.shadow)
        obs.begin()
        obs.issued(TOOLS[1])
        obs.completed(verified=True)
        self.time=20
        with self.assertRaises(PermissionError):
            obs.finish(terminal_ok=True)
        self.assertTrue(self.empty())

    def test_reject(self):
        for i,act in enumerate((lambda o:o.finish(terminal_ok=True),
                                lambda o:o.completed(verified=False),
                                lambda o:o.completed(verified=1),
                                lambda o:o.issued(TOOLS[1]))):
            o=self.observer(i,learn=self.learn)
            o.begin()
            o.issued(TOOLS[0])
            with self.assertRaises(ValueError):
                act(o)
            self.assertTrue(self.empty())
        obs=self.observer(10,learn=self.learn)
        obs.begin()
        with self.assertRaises(ValueError):
            obs.issued("unregistered")
        obs=self.observer(11,learn=self.learn)
        obs.begin()
        obs.issued(TOOLS[0])
        obs.completed(verified=True)
        with self.assertRaises(ValueError):
            obs.issued(TOOLS[0])
        self.assertTrue(self.empty())

    def test_failed(self):
        o=self.observer(1,learn=self.learn)
        o.begin()
        o.issued(TOOLS[1])
        o.completed(verified=True)
        self.assertEqual(o.finish(terminal_ok=False),"failed")
        self.assertTrue(self.empty())
        with self.assertRaises(ValueError):
            o.finish(terminal_ok=True)

    def test_cancel_and_outcome(self):
        from mcp_client_trial import LocalClient
        class Tool:
            async def call_tool(self,*args,**opts):
                raise asyncio.CancelledError()
        o=self.observer(2,learn=self.learn)
        o.begin()
        client=LocalClient(Tool(),None)
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(client.checked(("AAA","BBB","2024-05-20"),TOOLS[0],{},o))
        with self.assertRaises(ValueError):
            o.completed(verified=True)
        self.assertTrue(self.empty())

    def test_shape(self):
        from mcp_client_trial import validate
        d=SimpleNamespace(isError=False,structuredContent=dict(price=90),
                          content=[SimpleNamespace(type="text",text='{"price":90}')])
        self.assertEqual(validate(d),90)
        for extra in [dict(price=True),dict(price=1,extra=0),dict(price=10),dict(price=0)]:
            d.structuredContent=extra
            with self.assertRaises(ValueError):
                validate(d)

    def test_revoke_during_call(self):
        from mcp_client_trial import LocalClient
        owner=self
        class Tool:
            async def call_tool(self,*args,**opts):
                owner.app.withdraw(owner.source)
                return SimpleNamespace(isError=False,structuredContent=dict(price=None),
                        content=[SimpleNamespace(type="text",text='{"price":null}')])
        class Verify:
            def verify(self,*args):
                return True
        o=self.observer(7,learn=self.learn,shadow=self.shadow)
        o.begin()
        client=LocalClient(Tool(),Verify())
        with self.assertRaises(PermissionError):
            asyncio.run(client.checked(("AAA","BBB","2024-05-20"),TOOLS[0],{},o))
        with self.assertRaises(ValueError):
            o.finish(terminal_ok=True)
        self.assertTrue(self.empty())

    def test_input_boundary(self):
        events=[]
        class Session:
            def push(self,ev):
                events.append(ev)
            def cancel(self):
                raise AssertionError
            def finish(self,*,success):
                return success
        o=Observer(Session())
        o.begin()
        o.issued(TOOLS[0])
        o.completed(verified=True)
        self.assertTrue(o.finish(terminal_ok=True))
        self.assertEqual(events,[dict(kind="user",seq=0,cues=[]),
            dict(kind="assistant",seq=1,action=TOOLS[0],parallel=False),
            dict(kind="tool",seq=2),dict(kind="assistant",seq=3,action="reply",parallel=False)])

    def test_receipt(self):
        from hashlib import sha256
        import json
        folder=Path(__file__).parent
        record=json.loads((folder/"mcp_result.json").read_bytes())
        for file,expected in {**record["code"],"MCP_PLAN.md":record["plan"]}.items():
            self.assertEqual(sha256((folder/file).read_bytes()).hexdigest(),expected)
        requests=turns=native=0
        for row in record["students"].values():
            t,s,r=row["teacher"],row["student"],row["second_delivery"]
            self.assertEqual(t["train"],t["episodes"]+t["absent"]+t.get("unsupported",0))
            self.assertEqual(t["events"],2*(t["episodes"]+t["labels"]))
            self.assertEqual(t["episodes"],t["learned"]+t["failed"])
            self.assertEqual(t["learned"],t["success"])
            self.assertEqual(r["duplicate"],1)
            self.assertEqual(row["decisions"],record["controls"]["empty"]["decisions"])
            self.assertTrue(row["withdrawn"] and row["unchanged"])
            self.assertEqual(s["queries"],s["n"]+s["second_selected"]+s["forced"])
            self.assertEqual(s["fifths"],5*s["ok"]-s["queries"])
            requests+=t["labels"]+s["queries"]+r["labels"]
            turns+=t["episodes"]+s["n"]+r["episodes"]
            native+=t["native"]+s["native"]
        for row in record["controls"].values():
            turns+=row["outcomes"]["n"]
            requests+=row["outcomes"]["queries"]
        self.assertEqual((requests,turns,native),(2378,1338,2664))
        self.assertEqual(native,record["native_calls"])
        self.assertEqual(requests,sum(record["mcp"]["received"]["method_calls"]))
        self.assertEqual(turns+requests,record["mcp"]["verified"])
        self.assertTrue(record["mcp"]["received"]["unchanged"])
        self.assertFalse(record["passed"])
