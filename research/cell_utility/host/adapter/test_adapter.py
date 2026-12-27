from contextlib import closing
from importlib.metadata import PackageNotFoundError
import json
import os
from pathlib import Path
from secrets import token_hex
import sqlite3
import subprocess
import sys
import tempfile
from unittest import TestCase, mock, skipUnless

from host import Controller, LEARN, SHADOW
from prefix import encoded
from .demo import example, fixture
from .layout import verify
from .projection import Exporter
from .receiver import Endpoint


ALIAS = "local_private_operation_v2"
REGISTRY = {ALIAS: "get_flight_status", "other": "get_user_details"}


class AdapterTests(TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name)/"items.db"
        self.now = 10
        self.host = Controller(self.path, "airline", create=True, clock=lambda:self.now)
        self.addCleanup(self.host.close)
        self.source, self.agent = token_hex(32), object()
        self.endpoint = Endpoint(self.host, REGISTRY)
        self.learn = self.endpoint.grant(self.source, LEARN, until=50, approved=True)
        self.view = self.endpoint.grant(self.source, SHADOW, until=60, approved=True)

    def open(self, group=None, both=False):
        c = self.endpoint.start(self.source, group or token_hex(32), 0,
                                learn=self.learn, shadow=self.view if both else None)
        return Exporter(c, self.agent)

    def call(self, ident="i", name=ALIAS):
        return fixture(self.agent, "tool_called", ident, name)

    def result(self, ident="i"):
        return fixture(self.agent, "tool_output", ident)

    def reply(self):
        return fixture(self.agent, "message_output_created")

    def transcript(self, group=None):
        exp = self.open(group)
        exp.user(None, accepted=True)
        exp.turn(lambda:[self.call()], accepted=True)
        exp.result(self.result, accepted=True)
        exp.turn(lambda:[self.reply()], accepted=True)
        return exp.finish(success=True)

    def test_demo(self):
        self.assertEqual(example(), dict(training="learned", label="get_flight_status", withdrawn=2,
                                        active=0, actions_executed=0))

    def test_opt_in_is_profile_and_purpose_specific(self):
        ep = self.endpoint
        with self.assertRaises(ValueError):
            ep.grant(token_hex(32), LEARN, until=80)
        with self.assertRaises(ValueError):
            ep.grant(token_hex(32), LEARN, until=80, approved=1)
        with self.assertRaises(PermissionError):
            ep.start(self.source, token_hex(32), 0, shadow=self.learn)
        with self.assertRaises(PermissionError):
            ep.start(token_hex(32), token_hex(32), 0, learn=self.learn)
        more = Endpoint(self.host, REGISTRY, allow_cues=True)
        with self.assertRaises(ValueError):
            more.grant(token_hex(32), LEARN, until=80, approved=True)
        for other in (more, Endpoint(self.host, {ALIAS:"get_user_details"})):
            with self.assertRaises(PermissionError):
                other.start(self.source, token_hex(32), 0, learn=self.learn)
        src = token_hex(32)
        ordinary = self.host.grant(src, LEARN, until=60, approved=True)
        with self.assertRaises(PermissionError):
            ep.start(src, token_hex(32), 0, learn=ordinary)
        self.assertEqual(len(ep.ledger()), 2)
        with self.assertRaises(AttributeError):
            ep.cues = True
        with self.assertRaises(TypeError):
            ep.names[ALIAS] = 7

    def test_consent_and_core_grants_atomic(self):
        db = self.host._store.db
        db.execute("""CREATE TEMP TRIGGER fail_receipt BEFORE INSERT ON adapter_consent
                      BEGIN SELECT RAISE(ABORT,'receipt interrupted'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.endpoint.grant(token_hex(32), LEARN, until=70, approved=True)
        for table in ("grants", "leases", "adapter_consent"):
            self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone(), (2,))
        db.execute("DROP TRIGGER fail_receipt")
        self.endpoint.grant(token_hex(32), LEARN, until=70, approved=True)
        self.assertEqual(len(self.endpoint.ledger()), 3)

    def test_no_read_without_consent_or_acceptance(self):
        getter = mock.Mock(side_effect=AssertionError("private iterator touched"))
        s = self.open()
        with self.assertRaises(ValueError):
            s.turn(getter)
        with self.assertRaises(ValueError):
            self.open().user(getter, accepted=True)
        s = self.open()
        self.now = 50
        with self.assertRaises(PermissionError):
            s.turn(getter, accepted=True)
        getter.assert_not_called()
        self.assertEqual([row[-1] for row in self.endpoint.ledger()], [0, 1])

    def test_redaction_and_replay(self):
        marker = "private-response-content-must-never-be-read"
        class Private:
            def __getattribute__(self, name):
                raise AssertionError("unexpected payload access")
            def __str__(self):
                raise AssertionError("unexpected payload stringify")
        call = self.call(marker)
        call.item.raw_item.arguments = Private()
        call.item.title = Private()
        end = self.result(marker)
        end.item.output = Private()
        end.item.raw_item["output"] = Private()
        reply = self.reply()
        reply.item.raw_item.content = Private()
        group = token_hex(32)
        s = self.open(group)
        s.user(None, accepted=True)
        s.turn(lambda:[call], accepted=True)
        frame = s.channel._last
        self.assertEqual(json.loads(frame)["first"], 4)
        self.assertNotIn(ALIAS.encode(), frame)
        self.assertNotIn(marker.encode(), frame)
        self.assertIsNone(s.channel.accept(frame))
        self.assertEqual(s.channel.seq, 2)
        s.result(lambda:end, accepted=True)
        s.turn(lambda:[reply], accepted=True)
        self.assertEqual(s.finish(success=True), "learned")
        self.assertEqual(self.transcript(group), "duplicate")  # different raw call ID
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(), (1,))
        for value in (ALIAS, marker, self.source, group, self.learn, self.view):
            self.assertNotIn(value.encode(), self.path.read_bytes())

    def test_mixed_turn_and_spoofed_events(self):
        other = fixture(object(), "tool_called", "i", ALIAS)
        hidden = self.call()
        hidden.item.raw_item.namespace = "offline"
        named = self.call()
        named.item.tool_name = "other"
        streaming = self.call()
        streaming.item.raw_item.status = "in_progress"
        invalid = self.call()
        invalid.name = "reasoning_item_created"
        raw = self.call()
        raw.type = "raw_response_event"
        bad = self.call()
        bad.item.raw_item.type = "computer_call"
        examples = ([], [other], [hidden], [named], [streaming], [invalid], [raw], [bad],
                    [self.reply(), self.call()], [self.call(), self.call()],
                    [self.reply(), self.reply()], [self.call(name=ALIAS[:-1])],
                    [self.call("1"), self.call("2", "other_suffix")],
                    [self.call(str(i)) for i in range(17)])
        for items in examples:
            s = self.open()
            s.user(None, accepted=True)
            with self.assertRaises(ValueError):
                s.turn(lambda:items, accepted=True)
            self.assertEqual(s.channel.phase, "closed")
        self.assertFalse(self.host._store._read()[2].any())

    def test_parallel_waits_for_last_and_rejects_incomplete_group(self):
        self.transcript()
        s = self.open(both=True)
        s.user(None, accepted=True)
        s.turn(lambda:[self.call("a"), self.call("b", "other")], accepted=True)
        self.assertIsNone(s.result(lambda:self.result("b"), accepted=True))
        self.assertEqual(s.result(lambda:self.result("a"), accepted=True).after_seq, 3)
        s.abort()
        for way in ("finish", "orphan", "duplicate", "missing"):
            s = self.open()
            s.turn(lambda:[self.call("a"), self.call("b")], accepted=True)
            s.result(lambda:self.result("a"), accepted=True)
            with self.assertRaises(ValueError):
                if way == "finish":
                    s.finish(success=True)
                elif way == "missing":
                    s.turn(lambda:[self.reply()], accepted=True)
                else:
                    s.result(lambda:self.result("a" if way == "duplicate" else "c"), accepted=True)
            self.assertEqual(s.channel.phase, "closed")

    def test_noncanonical_frames_foreign_runs_and_stale_sequences(self):
        for kind in ("foreign", "extra", "gap", "wrong_turn", "duplicate_key", "bool", "mask",
                     "huge", "malformed", "noncanonical", "collision"):
            s = self.open()
            s.user(None, accepted=True)
            data = json.loads(s.channel._last)
            frame = {
                "foreign":encoded(dict(data, run="a"*32)),
                "extra":encoded(dict(data, content="forbidden")),
                "gap":encoded(dict(data, seq=2)),
                "wrong_turn":encoded(dict(v=1, run=s.channel.run, seq=1, turn=9, kind="reply")),
                "duplicate_key":b'{"v":1,'+s.channel._last[1:],
                "bool":encoded(dict(data, seq=False)),
                "mask":encoded(dict(data, mask=1)),
                "huge":b' '*513,
                "malformed":b'{',
                "noncanonical":s.channel._last+b' ',
                "collision":encoded(dict(v=1, kind="reply", run=s.channel.run, seq=0, turn=0)),
            }[kind]
            with self.assertRaises(ValueError):
                s.channel.accept(frame)
            self.assertEqual(s.channel.phase, "closed")

    def test_stale_model_and_callback_revoke(self):
        s = self.open()
        s.user(None, accepted=True)
        self.transcript()
        getter = mock.Mock()
        with self.assertRaisesRegex(ValueError, "stale model"):
            s.turn(getter, accepted=True)
        getter.assert_not_called()
        s = self.open()
        def changes():
            with closing(Controller(self.path, "airline", clock=lambda:10)) as other:
                other.revoke(self.learn)
            return [self.reply()]
        with self.assertRaises(PermissionError):
            s.turn(changes, accepted=True)
        self.assertFalse(self.host._store._read()[2].any())

    def test_prefix_loss_and_full_restart(self):
        group = token_hex(32)
        args = [str(self.path), self.source, group, self.learn]
        # Synthetic data only. The child receives its credentials via stdin.
        code = """
import json, os, sys
from host import Controller
from host.adapter.receiver import Endpoint
from host.adapter.projection import Exporter
from host.adapter.demo import fixture
path, source, group, token, aliases = json.loads(sys.stdin.read())
h = Controller(path, 'airline', clock=lambda:10)
e = Endpoint(h, aliases)
agent = object()
s = Exporter(e.start(source, group, 0, learn=token), agent)
s.user(None, accepted=True)
s.turn(lambda:[fixture(agent,'tool_called','i',next(iter(aliases)))], accepted=True)
os._exit(71)
"""
        r = subprocess.run([sys.executable, "-B", "-c", code], input=json.dumps([*args,REGISTRY]).encode(),
                           cwd=Path(__file__).parents[2], capture_output=True, timeout=30)
        self.assertEqual(r.returncode, 71)
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(self.transcript(group), "learned")
        self.assertEqual(self.transcript(group), "duplicate")
        self.assertEqual(self.host.withdraw(self.source), 2)
        self.learn = self.endpoint.grant(self.source, LEARN, until=70, approved=True)
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.open(group)

    def test_refuse_unpinned_release(self):
        for value in ("0.27.0", "0.28.1"):
            with mock.patch(__package__+".projection.version", return_value=value):
                with self.assertRaisesRegex(ValueError, "untested"):
                    Exporter.for_sdk(self.open().channel, self.agent)
        with mock.patch(__package__+".projection.version", side_effect=PackageNotFoundError):
            c = self.open().channel
            with self.assertRaises(PackageNotFoundError):
                Exporter.for_sdk(c, self.agent)
            self.assertEqual(c.phase, "closed")

    def test_registered_replay(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertFalse(r["sdk_runtime_invoked"])
        counts = [d["counts"] for d in r["domains"].values()]
        self.assertEqual(sum(d["episodes"] for d in counts), 1092)
        self.assertEqual(sum(d["matched"] for d in counts), 2530)
        self.assertEqual(sum(d["frames"] for d in counts), 30137)

    @skipUnless(os.environ.get("AGENTS_SDK_TREE"), "set AGENTS_SDK_TREE to the pinned checkout")
    def test_real_source_contract(self):
        actual = verify(Path(os.environ["AGENTS_SDK_TREE"]))
        self.assertEqual(actual, json.loads(Path(__file__).with_name("layout.json").read_bytes()))

    @skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES") == "1", "optional SDK 0.28.0 type fixture")
    def test_installed_sdk_types(self):
        # Explicitly opt-in only. No model, Runner, trace or session invocation.
        from types import SimpleNamespace
        import socket
        with mock.patch.dict(os.environ, OPENAI_AGENTS_DISABLE_TRACING="1"), \
                mock.patch.object(socket.socket, "connect", side_effect=AssertionError("network")):
            class LocalAgent:
                pass
            self.agent = LocalAgent()  # The real item classes hold a weak reference.
            s = Exporter.for_sdk(self.open().channel, self.agent)
            from agents.items import MessageOutputItem, ToolCallItem, ToolCallOutputItem
            from agents.stream_events import RunItemStreamEvent
            m = SimpleNamespace(type="message", role="assistant", status="completed")
            call = SimpleNamespace(type="function_call", name=ALIAS, status="completed", call_id="one")
            out = dict(type="function_call_output", call_id="one", output="")
            s.user(None, accepted=True)
            s.turn(lambda:[RunItemStreamEvent("tool_called", ToolCallItem(self.agent, call))],
                   accepted=True)
            s.result(lambda:RunItemStreamEvent("tool_output", ToolCallOutputItem(self.agent, out, "")),
                     accepted=True)
            s.turn(lambda:[RunItemStreamEvent("message_output_created", MessageOutputItem(self.agent, m))],
                   accepted=True)
            self.assertEqual(s.finish(success=True), "learned")
