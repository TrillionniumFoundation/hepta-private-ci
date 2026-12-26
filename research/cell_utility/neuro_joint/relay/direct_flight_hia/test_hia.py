from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..direct_flight.simulator import check
from .build import EXPORTS, build
from .kernel import (FREEZE, MEMBERS, Native, ROWS, SHARED, SIZE, WORD,
                     fixtures, make_events, packed, reference, unpacked)


def verify(calls, program):
    from hepta.hia_agent_buffers import reference_observation
    interpreted = []
    cases = 0
    for i, (frame, members, before, status) in enumerate(fixtures()):
        cases += 1
        if len(members) == len(MEMBERS) and len(before) == SIZE:
            rows = unpacked(before)
            check(reference(rows, frame) == status, "Python status")
            wanted = packed(rows)
        else:
            wanted = before
        check(not status or wanted == before, "reject before write")
        for name in ("hia", "c"):
            model = Native(calls[name], before)
            check(model.invoke(frame, members) == status and model.buf.raw == wanted,
                  "native output "+name+" "+str(i))
        if i in (0, 1, 2, 12, 14):
            item = dict(function="advance", arguments=[dict(bytes_hex=v.hex()) for v in (frame, members, before)])
            report = reference_observation(program, item, EXPORTS, steps=1000000, heap=16*1024*1024)
            check(report["status"] == "returned" and report["values"] == [status]
                  and [v["sha256"] for v in report["buffers"]] ==
                  [sha256(v).hexdigest() for v in (frame, members, wanted)], "Core reference")
            interpreted.append([i, status, report["ledger"]["steps"]])
    return dict(cases=cases, interpreted=interpreted)


class NativeTests(unittest.TestCase):
    def test_native(self):
        with TemporaryDirectory() as tmp:
            program, calls, _, _ = build(Path(tmp))
            check(verify(calls, program)["cases"] == 18, "fixture count")
            rows = [0]*(ROWS+8)
            rows[383] = SHARED
            frames = [FREEZE.pack(0, *([383]*8)), make_events([(7, 0, 127, 8)])]
            sequence = b"".join(WORD.pack(len(b))+b for b in frames)
            for name in ("hia", "c"):
                a = Native(calls[name], packed(rows))
                b = Native(calls[name], packed(rows))
                a.replay(frames)
                b.batch(calls["repeat"], sequence)
                self.assertEqual(a.buf.raw, b.buf.raw)
                result = unpacked(a.buf.raw)
                self.assertEqual(result[383], (1 << 128)-1)
                self.assertEqual(result[-1], SHARED)


class DriverTests(unittest.TestCase):
    def test_multi(self):
        from .driver import Engine, check_history
        from .warm import warm
        from ..direct_flight_audit.bitset import EVERY
        with TemporaryDirectory() as tmp:
            _, calls, _, _ = build(Path(tmp))
            models = [Engine(bytes(48), entry, {}) for entry in (None, calls["c"], calls["hia"])]
            for j in range(10):
                for m in models:
                    choices = m.freeze([383, 0, 1, 3, 8, 9, 44, 45])
                    if j:
                        self.assertGreater(choices[0], 0)
                    m.finish_round([(7, EVERY ^ choices[7], {127: 4}), (3, EVERY ^ choices[3], {2: 1})],
                                   bool(j % 2))
            for m in models:
                check_history(m, models[0])
            self.assertEqual(warm(models[0], calls, False)[0]["frames"], 20)
