"""Synthetic fixtures. No score-time task access."""
import asyncio
from contextlib import ExitStack
import os
import unittest

import numpy as np

from ..... import fit
from .....context.adapt import Answers
from .algebra import change, crossing, equations, rank, residual
from .train import examples
from .view import advance, permission, refresh


def truth():
    result = np.zeros((9, 18), bool)
    result[np.arange(9), [2, 11, 12, 5, 6, 16, 17, 15, 15]] = True
    return result


class Mock:
    def __init__(self):
        self.view = Answers(False, True, False, False, (True,)+fit.HEALTHY[1:])
        self.done = []
        self.checked = False

    def ask(self):
        return self.view

    def change(self, slot):
        self.done.append(slot)
        self.view = advance(self.view, slot)

    def verify(self):
        self.checked = True


class TestRetain(unittest.TestCase):
    def test_state_space(self):
        self.assertEqual(len(list(examples())), 256)
        sure = truth()
        self.assertEqual(rank(equations(sure)), 0)
        for b in (0, 1):
            partial = sure.copy()
            partial[0, b] = True
            rows = equations(partial)
            self.assertEqual(rank(rows), 1)
            self.assertEqual(crossing(rows, 1, 0), "gain" if b == 0 else "loss")
            self.assertEqual(sum(not residual(rows, i) for i in range(256)), 128)
        rows = [(3, 0), (6, 1), (5, 1)]
        self.assertEqual(rank(rows), 2)
        self.assertEqual(change(rows, 7), 0)
        self.assertEqual(crossing(rows, 4, 3), "both")
        self.assertEqual(crossing(rows, 0, 7), "neither")

    def test_single_group(self):
        from .....simulator import READS

        class NetworkReply:
            def __init__(self):
                self.calls = []

            def _call(self, name):
                self.calls.append(name)
                return ("Airplane Mode: OFF\nSIM Card Status: active\n"
                        "Mobile Data Enabled: Yes\nData Roaming Enabled: No")

        fixture = NetworkReply()
        initial = Mock().ask()
        self.assertEqual(refresh(fixture, initial, 0), advance(initial, 0))
        self.assertEqual(fixture.calls, [READS[0]])

    def test_permissions(self):
        self.assertEqual(permission("one", receipt=True, active=True,
                                    stable=False, retained=True), "six")
        self.assertEqual(permission("zero", receipt=True, active=True,
                                    stable=True, retained=False), "six")
        # A second actor's unobserved edit cannot be inferred from the same initial replies.
        mock = Mock()
        projected = advance(mock.ask(), 0)
        mock.change(0)
        self.assertEqual(projected, mock.ask())
        changed = list(mock.view.bits)
        changed[4] = not changed[4]
        self.assertNotEqual(fit.hand(changed), fit.hand(projected.bits))

    def test_unconfirmed(self):
        from .policy import renewed
        for active, receipt in ((True, False), (False, True)):
            # No receiver, answers or simulator are available. The branch must still stop.
            status = asyncio.run(renewed(None, None, None, "one", receipt=receipt, active=active,
                                         retained=True, stable=True))
            self.assertIsNone(status)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in local SDK")
    def test_both_paths(self):
        from host.native_cell.exercise import offline
        from ..adapter import trial
        from .policy import Initial, Progress, renewed
        binary = os.environ["HEPTA_MMS_BIN"]

        async def run():
            fixed = truth()
            for preserve in (True, False):
                live = fixed.copy()
                live[0, int(preserve)] = True
                for method in ("first", "two", "zero", "six"):
                    site = Mock()
                    progress = Progress(site)
                    with ExitStack() as stack:
                        origin = Initial(stack, binary, [], (fixed, live, fixed), "A", method)
                        old = await trial(origin, progress, "after_one")
                        self.assertEqual(site.done, [0])
                        self.assertEqual(origin.solo, method == "first" and preserve)
                        mode = ("original" if origin.solo else "zero") if method == "first" else method
                        cycle, fresh = await renewed(origin.renew(), progress, old.view, mode,
                                                     active=True, stable=True, retained=True, receipt=True)
                        success = not preserve or method in ("first", "two")
                        self.assertEqual(site.checked, success)
                        self.assertEqual(cycle.from_original, preserve and success)
                        self.assertEqual(fresh.status, "completed" if success else "uncertain")
                        self.assertEqual(fresh.stats["questions"], 6 if mode == "six" else 0)
                        self.assertEqual(site.done, [0, 9] if success else [0])
        with offline():
            asyncio.run(run())
