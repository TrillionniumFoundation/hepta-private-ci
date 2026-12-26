from types import SimpleNamespace as Object
import unittest
from .repair import actual


class ActualDate(unittest.TestCase):
    def test_overnight(self):
        leg = Object(date="2024-05-18", flight_number="mock", origin="A", destination="B",
                     scheduled_departure_time_est="08:00:00", scheduled_arrival_time_est="09:00:00",
                     status="available", prices={"economy": 2}, available_seats={"economy": 4, "business": 1})
        prior = actual(leg, "2024-05-17")
        today = actual(leg, "2024-05-18")
        self.assertEqual(prior[:2], today[:2])
        self.assertEqual((prior[2], today[2]), (0, 7))
        leg.date = None
        self.assertEqual(actual(leg, "2024-05-18"), today)
        self.assertNotEqual(actual(leg, "2024-05-17")[0], today[0])
