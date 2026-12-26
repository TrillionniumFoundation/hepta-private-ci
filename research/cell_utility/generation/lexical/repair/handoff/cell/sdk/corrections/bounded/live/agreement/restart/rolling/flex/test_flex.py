"""No public schedules needed for synthetic acceptance."""
import asyncio
from tempfile import gettempdir
import os
import unittest

from host.native_cell.exercise import offline
from .agent import run_panel
from .market import cases


class Online(unittest.TestCase):
    def test_panels(self):
        a,b = cases(0),cases(1)
        self.assertEqual(len(a),280)
        self.assertFalse({q[0] for c in a for q in c} & {q[0] for c in b for q in c})

    def test_run(self):
        gettempdir()
        with offline():
            route = lambda tag,i:"D" if tag=="E" else "S"
            with self.assertRaises(ValueError):
                asyncio.run(run_panel("--synthetic",0,route))
            result, rows = asyncio.run(run_panel("--synthetic",0,route,approved=True))
        self.assertEqual(len(rows),16)
        self.assertEqual(result["wire"]["service"]["requests"],sum(len(log) for _,log in rows))

    @unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST")=="1","explicit SDK opt-in")
    def test_native_consumer(self):
        from .study import experiment
        worker = os.environ["HEPTA_CELL_BIN"]
        gettempdir()
        with offline():
            data = asyncio.run(experiment("--synthetic",worker,0))
        self.assertEqual(data["training"]["actions"],data["service"]["choice"])
        self.assertEqual(data["service"]["audit"]["all_options"],48)
        self.assertEqual(data["service"]["results"]["withdraw"]["usage"]["revocations"],1)
        from .summary import fold
        self.assertEqual(fold(data)["learned"],data["training"]["actions"])
