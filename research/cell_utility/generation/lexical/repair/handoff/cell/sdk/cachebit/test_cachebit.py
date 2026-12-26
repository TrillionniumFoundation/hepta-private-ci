"""Synthetic tariff validity, exhaustive encoders and SDK rejection tests."""
import asyncio
import os
from types import SimpleNamespace
import unittest

from ..observation.model import BIND, USAGE, DETAILS, MISSING, MENU, points
from .meter import Cache, projection
from .model import fit_group, bit


class CodecTest(unittest.TestCase):
    def test_exhaustive(self):
        source = [(0, 0), (1, 3), (2, 1), (0, 2), (6, 17), (7, 29)]
        best = fit_group(source)
        # Compare to all 256 codes and 1,024 ordered decoder pairs, including complements.
        all_scores = []
        for code in range(256):
            table = [[(0, 0) for _ in MENU] for _ in range(2)]
            for x, y in source:
                b = code >> x & 1
                for z in MENU:
                    h, u = table[b][z]
                    p, _, v = points(y, z)
                    table[b][z] = h+p, u+v
            for h, u in table[0]:
                for i, v in table[1]:
                    all_scores.append((h+i, u+v))
        for key in ("joint", "exact"):
            item = best[key]
            score = item.hits, item.utility
            self.assertEqual(score, max(all_scores, key=lambda p: p if key == "exact" else p[::-1]))
            self.assertEqual(bit(item.code, 0), 0)

    def test_cache_validity(self):
        cache = Cache("owner", "line", "plan", ("purpose", 1), 10)
        self.assertTrue(cache.valid("owner", "line", "plan", ("purpose", 1)))
        self.assertFalse(cache.valid("owner", "line", "plan", ("purpose", 2)))
        self.assertFalse(cache.valid("owner", "line", "other", ("purpose", 1)))
        self.assertFalse(cache.valid("other", "line", "plan", ("purpose", 1)))
        self.assertFalse(cache.valid("owner", "other", "plan", ("purpose", 1)))
        line = SimpleNamespace(data_used_gb=12, data_refueling_gb=2, roaming_enabled=False,
                               status=SimpleNamespace(value="active"))
        self.assertEqual(projection(line, cache.limit), 1)
        # If the provider changes limits without changing its plan ID or issuing a new version,
        # equality of the stale identifiers is insufficient even for this one bit.
        self.assertEqual(projection(line, 11), 0)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "offline SDK only")
    def test_approval(self):
        from host.native_cell.exercise import offline
        from .runner import observe, MISS, PLAN

        async def run():
            for arm, expected, value in (("setup", [BIND, DETAILS, PLAN], 0),
                                         ("full", [BIND, DETAILS], 5),
                                         ("two", [BIND, USAGE, DETAILS], 5),
                                         ("expired", [BIND, DETAILS, USAGE], 5),
                                         ("no_store", [BIND, DETAILS, USAGE], 5),
                                         ("mismatch", [BIND, DETAILS, USAGE], 5),
                                         ("limited", [BIND, DETAILS], MISSING),
                                         ("deny", [], MISSING)):
                trace = []
                def callback(step):
                    trace.append(step)
                    if step == DETAILS and arm in ("expired", "no_store", "mismatch", "limited"):
                        return MISS
                    return 0 if arm == "setup" or len(trace) < len(expected) else value
                reply, stats = await observe(arm, "none", callback)
                self.assertEqual(trace, expected)
                self.assertEqual(reply, value)
                self.assertEqual(stats["approved"], len(expected))
                self.assertEqual(stats["denied"], int(arm == "deny"))
        with offline():
            asyncio.run(run())
