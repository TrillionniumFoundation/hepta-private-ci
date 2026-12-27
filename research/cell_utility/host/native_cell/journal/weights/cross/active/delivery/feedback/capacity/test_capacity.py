"""Exhaustive small alphabets, full-position preservation and actual denied collection."""
from itertools import product
import os
import unittest

from .policy import ARMS, one_step, policy, teardown
from .proof import bare, compact, positions, receipt, verify


class Codec(unittest.TestCase):
    def test_short_proofs(self):
        for m in (1, 2, 3):
            for n in range(6):
                seen = set()
                for prefix in product(range(2*m+1), repeat=n):
                    xs = (*prefix, 0)
                    try:
                        bare(xs, m)
                    except ValueError:
                        continue
                    code = compact(xs, m)
                    self.assertEqual(positions(code, len(xs), m), xs)
                    self.assertNotIn(code, seen)
                    seen.add(code)

    def test_parallel(self):
        for m in (14, 15):
            xs = (2,)+(m+1,)*15+(3, m+1, 2, m+2, 0, 0, 3, 0)
            for mode in ("F", "C"):
                code = receipt(mode, xs, m, 5, True)
                verify(mode, code, xs, m, 5, True)
                for cut in (code[:-1], code+b"\x00", code[:1]+b"\x7f"+code[2:]):
                    with self.assertRaises(ValueError):
                        verify(mode, cut, xs, m, 5, True)
                with self.assertRaises(ValueError):
                    verify(mode, code, xs, m, 5, False)
            with self.assertRaises(ValueError):
                compact((2,)+(m+1,)*16+(0,), m)

    def test_priors(self):
        for arm in ARMS:
            p, q = [policy("retail", arm) for _ in range(2)]
            x = (7, 22, 7, 0, 2, 17, 0)
            req, t = p.request(x)
            y, u = q.read(req)
            self.assertEqual(x, y)
            self.assertEqual(t.rows, u.rows)
            if arm in ("A", "B"):
                self.assertEqual(t.base[7], t.base[2]*4)
                self.assertEqual(p.flag(), 3)

    def test_fee(self):
        self.assertEqual(one_step(12, 17, True, True), 2*38+41+14+26)
        self.assertEqual(one_step(12, 17, False, False), 38+41+14)
        self.assertEqual(teardown(True), 80)
        self.assertEqual(teardown(False), 40)


@unittest.skipUnless("HEPTA_CELL_BIN" in os.environ, "local SDK + worker")
class Sdk(unittest.TestCase):
    def test_hard_stop(self):
        import asyncio
        from tempfile import gettempdir
        from host.native_cell.exercise import offline
        from .run import experiment
        worker = os.environ["HEPTA_CELL_BIN"]
        gettempdir()
        data = dict(early=[(((1, 1),),)], late=[((),), (((1, 3), (2,)),)], repeat=[((),)]*30)
        for case in (("C", 2000, True), ("F", 2200, False)):
            with offline():
                result, series = asyncio.run(experiment("airline", worker, data, case))
            for k in ARMS:
                r, fees = result["routes"][k], series[k]
                n = len(fees)
                self.assertGreater(n, 0)
                self.assertLessEqual(r["used"], case[1])
                self.assertEqual(r["used"], sum(c+d for _, c, d in r["wire"].values()))
                self.assertGreater(r["short"], 0)
                self.assertEqual(r["wire"]["D"][0], n)
                self.assertEqual(r["wire"]["V"][0], n)
                self.assertEqual(r["wire"]["R"][0], n if case[2] else 1)
                self.assertEqual(r["wire"]["T"][0], 4 if k in "SHX" else 2)
                self.assertEqual(r["stats"].get("flag0", 0), {"H": n, "S": 1, "X": 1}.get(k, 0))
            self.assertEqual(result["sdk"]["trials"], 1+max(map(len, series.values())))

    def test_refuse(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from host import Controller, LEARN, SHADOW
        from host.adapter.receiver import Endpoint
        from host.native_cell.utility.replay import enroll
        from ..frames.codec import grants
        from ..inventory.codec import PURPOSE, catalog
        from .endpoint import Client
        from .run import Metered, permit
        from contextlib import ExitStack
        worker = os.environ["HEPTA_CELL_BIN"]
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            path = Path(tmp)/"L"
            host = Controller(path, "airline", create=True)
            stack.callback(host.close)
            owner = Metered(Endpoint(host, catalog("airline")), worker)
            shadow = enroll(owner, SHADOW)
            permit(owner, shadow, True)
            info = dict(approve=True, purpose=PURPOSE, mode="C", retry=0, arm="H",
                        domain="airline", path=str(path), worker=worker, shadow=shadow)
            client = Client("receiver")
            client.attach(info)
            stack.callback(client.owner.host.close)
            grant = enroll(owner, LEARN)
            wire = client.state.request((0,))[0]
            with self.assertRaises(ValueError):
                client.message(b"D"+wire)
            with self.assertRaises(ValueError):
                client.message(b"G"+bytes([0])+grants(grant))
            client.message(b"G"+bytes([1])+grants(grant))
            for wrong in (1, 4):
                with self.assertRaises(ValueError):
                    client.message(b"D"+wire[:1]+bytes([wrong])+wire[2:])
            self.assertEqual(client.state.n, 0)
            self.assertIsNone(client.pending)
            owner.revoke(grant[2])
            with self.assertRaises(PermissionError):
                client.message(b"D"+wire)
            client.message(b"W")
            with self.assertRaises(ValueError):
                client.message(b"G"+bytes([1])+grants(grant))
            owner.revoke(shadow[2])
            with self.assertRaises(PermissionError):
                client.message(b"T")
            client.message(b"Z")
