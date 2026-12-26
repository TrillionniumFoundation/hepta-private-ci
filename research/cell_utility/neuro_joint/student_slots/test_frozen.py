import json
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock

from . import freeze, learner as l, device as d, panel

env = l.env


class Fields(unittest.TestCase):
    def test_nonunique_or_bad_shape(self):
        selector = {env.EMAIL: {"email": "contact"}}
        for fields in ({}, {"contact": ["mail", "mail"]}, {"contact": [0]}, {"contact": [""]}):
            self.assertIsNone(l.bind(selector, env.EMAIL, fields))
        self.assertEqual(l.bind(selector, env.EMAIL, {"contact": ["ok"]}), {"email": "ok"})
        self.assertIsNone(l.bind({env.EMAIL: {"email": None}}, env.EMAIL, {"contact": ["ok"]}))
        self.assertFalse(l.shape("item_ids", ()))
        self.assertFalse(l.shape("item_ids", ("a", None)))

    def test_explicit_host_denial(self):
        db = Obj(users={"A": Obj(orders=["Z"])}, orders={"Z": Obj(user_id="A", order_id="Z",
                                                                   status="pending")})
        tools = Mock(side_effect=AssertionError("must not create write client"))
        host = d.Host(tools, db)
        self.assertIsNone(host.read("A", {"order_id": "outside"}))
        self.assertEqual(host.reads, 0)
        grant = d.Grant("A", "Z")
        task = Obj(uid="A", order="Z", goal=env.CANCEL, reason="ordered by mistake", consent=True)
        for payload in (dict(order_id="outside", reason=task.reason),
                        dict(order_id="Z", reason="no longer needed"),
                        dict(order_id="Z", reason=task.reason, extra=3)):
            self.assertEqual(host.commit(grant, env.CANCEL, payload, task), (False, False))

    def test_conflict_blocks_read(self):
        form = l.Form("request", env.EMAIL, True,
                      (("contact.mail", "one@example.invalid"), ("contact.given", "Two"),
                       ("contact.family", "Family"), ("contact.postcode", "00000")))
        host = Mock()
        host.lookup.side_effect = ["one", "two"]
        stop, active = panel.start(host, form, (env.EMAIL, env.LOOK, (0,)*4),
                                   {}, "fixed", "conflict", panel.Trace())
        self.assertEqual(stop, "identity_conflict")
        self.assertIsNone(active)
        host.read.assert_not_called()

    def test_refusal_is_final(self):
        host = Mock()
        out = panel.branch(host, d.Grant("A", "Z"), Obj(), env.CANCEL, None, 2, False)
        self.assertEqual(out[11], 1)
        self.assertEqual(out[1], 0)
        host.commit.assert_not_called()

    def test_intervention(self):
        lock = json.loads((freeze.HERE/"lock.json").read_bytes())
        for k, v in freeze.assumptions().items():
            self.assertEqual(lock[k], v)
        fit = lock["fit"]
        self.assertEqual((fit["example_count"], fit["added"]), (131, 5))
        self.assertTrue(fit["withdrawal"])
        self.assertIsNone(fit["before"]["1"]["last_name"])
        self.assertIsNone(fit["before"]["6"]["country"])
        self.assertEqual(fit["selectors"]["1"]["last_name"], "contact.family")
        self.assertEqual(fit["selectors"]["6"]["country"], "new.country")
        self.assertEqual(sum(map(len, fit["selectors"].values())), 17)
        self.assertTrue(lock["development"]["gate"]["checks"]["parameters"])
