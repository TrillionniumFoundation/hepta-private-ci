"""Opt-in local integration and direct cross-check of every small numerical transcript."""
from contextlib import closing
from itertools import product
import json
import os
from pathlib import Path
from secrets import token_hex
import subprocess
from tempfile import TemporaryDirectory
import unittest

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from prefix import encoded
from .exercise import CATALOG, run
from .owner import Native, expected, independent

WORKER = os.environ.get("HEPTA_CELL_BIN")


@unittest.skipUnless(WORKER, "set HEPTA_CELL_BIN to the local study worker")
class Numeric(unittest.TestCase):
    def test_all_short_transitions(self):
        for n in range(6):
            for actions in product((1, 2), repeat=n):
                turns = [*actions, 0]
                result = subprocess.check_output([WORKER], input=encoded({"Learn": turns}), env={})
                counts = independent(turns)
                self.assertEqual(json.loads(result), dict(counts=counts, q24=expected(counts)))
                restored = subprocess.check_output([WORKER], input=encoded({"Score": counts}), env={})
                self.assertEqual(restored, result)

    def test_invalid(self):
        for req in ({"Learn": []}, {"Learn": [1]}, {"Learn": [0, 0]}, {"Learn": [3, 0]},
                    {"Learn": [1]*511+[0]}, {"Score": [[0, 0]]*5}, {"Score": [[1, 2]]*4}):
            r = subprocess.run([WORKER], input=encoded(req), capture_output=True, env={})
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(r.stdout, b"")

    def test_policy_and_approval(self):
        with TemporaryDirectory() as tmp, closing(Controller(
                Path(tmp)/"private", "airline", create=True, clock=lambda: 1)) as host:
            endpoint = Endpoint(host, CATALOG)
            cell = Native(endpoint, WORKER)
            source = token_hex(32)
            token = host.grant(source, LEARN, approved=True, until=100)
            with self.assertRaises(PermissionError):
                cell.approve(source, token, LEARN, approved=True)
            host.revoke(token)
            lease = endpoint.grant(source, LEARN, approved=True, until=100)
            with self.assertRaises(PermissionError):
                cell.approve(source, lease, SHADOW, approved=True)
            with self.assertRaises(ValueError):
                Native(Endpoint(host, {"synthetic_other": "get_flight_status"}), WORKER)
            permit = cell.approve(source, lease, LEARN, approved=True)
            self.assertEqual(cell.revoke(permit), 1)
            self.assertEqual(cell.revoke(permit), 0)
            with self.assertRaises(PermissionError):
                cell.start(source, token_hex(32), 0, object(), learn=lease, approval=permit)

    @unittest.skipUnless(os.environ.get("TEST_LOCAL_AGENT_TYPES") == "1", "explicit SDK opt-in")
    def test_sdk(self):
        self.assertEqual(run(WORKER), json.loads(Path(__file__).with_name("result.json").read_bytes()))
