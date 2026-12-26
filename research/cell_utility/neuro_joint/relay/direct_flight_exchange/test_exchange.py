from types import SimpleNamespace as Object
import unittest
from .provider import rotate
from .overlap import project, support
from .experiment import fixed
from ..direct_flight_period.observed import Observation
from ..direct_flight_stream.state import DAYS


class Exchange(unittest.TestCase):
    def test_split(self):
        world = Object(train=list(range(126)), held=list(range(126, 190)))
        train, old = rotate(world)
        self.assertEqual(world.held, list(range(64)))
        self.assertEqual(world.train, list(range(64, 190)))
        self.assertEqual(tuple(world.held), train[:64])
        self.assertFalse(set(old) & set(world.held))

    def test_visibility(self):
        day = DAYS[0]
        item = Object(date=day, flight_number="mock", origin="O", destination="D", status="available",
                      scheduled_departure_time_est="08:00:00", scheduled_arrival_time_est="10:00:00",
                      prices={"economy": 2, "business": 5}, available_seats={"economy": 2, "business": 1})
        signatures, conflicts = {}, set()
        direct = project([item], 0, day, signatures, conflicts)
        partial = project([[item]], 1, day, signatures, conflicts)
        self.assertEqual(direct, partial)
        self.assertFalse(conflicts)
        exposed = support({(day, "O", "D"): direct}, partial, signatures)
        self.assertEqual(exposed["exposed_profiles"], 2)
        self.assertEqual(exposed["mask_conflicts"], 0)
        self.assertEqual(support({(day, "O", "D"): set()}, partial, signatures)["mask_conflicts"], 1)
        self.assertEqual(support({(day, "O", "D"): direct}, set(), signatures)["missing_profiles"], 2)
        item.prices["economy"] += 1
        project([item], 0, day, signatures, conflicts)
        self.assertEqual(len(conflicts), 1)

    def test_fixed(self):
        class Source:
            initial = 0
            setup = {"scans": 0}

            def selected(self, q, arm):
                return Observation(None, {}, 0, 1, "fixture")
        batches = [[[(0, 0, i) for i in range(8)] for _ in range(48)] for _ in DAYS]
        obs, states, _, charges = fixed(Source(), batches, "k2_24", True)
        self.assertEqual(obs[0], [2]*12)
        self.assertEqual(obs[1], [24]*12)
        self.assertEqual(states, [0]*12)
        self.assertEqual(obs[2], 3080+12*13*70)
        self.assertEqual(charges, [13*70]*12)
