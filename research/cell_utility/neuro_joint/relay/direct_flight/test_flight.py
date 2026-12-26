from types import SimpleNamespace
import unittest

from .gate import active, exact, fit, paired, score
from .run import labels
from .simulator import (Request, extract_flights, groups, independent, quote,
                        requests, seconds, usable)


def leg(num, u, v, depart, arrival, seats=4, fare=100):
    return SimpleNamespace(flight_number=num, origin=u, destination=v,
                           scheduled_departure_time_est=depart,
                           scheduled_arrival_time_est=arrival, status="available",
                           prices={"economy": fare}, available_seats={"economy": seats},
                           date="2024-05-10")


def inventory(*flights):
    data = {}
    for flight in flights:
        obj = vars(flight).copy()
        obj["dates"] = {obj.pop("date"): {k: obj.pop(k) for k in ("prices", "available_seats", "status")}}
        data[obj["flight_number"]] = obj
    return data


class TestFlight(unittest.TestCase):
    def setUp(self):
        self.a = leg("A", "U", "W", "10:00:00", "12:00:00")
        self.b = leg("B", "W", "V", "12:45:00", "14:45:00")
        self.c = leg("C", "U", "V", "10:00:00", "14:00:00", fare=200)
        self.q = Request("U", "V", "2024-05-10", 1)

    def test_inventory_join(self):
        legs = [self.a, self.b]
        records = inventory(*legs, self.c)
        self.c.date = None
        direct = usable(self.q, 0, [self.c])
        connect = usable(self.q, 1, [legs])
        self.assertEqual(direct, [(800, ("C",))])
        self.assertEqual(connect, [(800, ("A", "B"))])
        self.assertEqual(independent(records, self.q), [direct, connect])
        self.assertEqual(labels([direct, connect]), [1, 1])
        self.assertEqual(labels([direct, []]), [1, 0])
        self.assertEqual(labels([[], []]), [0, 0])

    def test_boundary(self):
        self.b.scheduled_departure_time_est = "12:44:59"
        self.assertIsNone(quote(self.q, [self.a, self.b]))
        self.assertEqual(independent(inventory(self.a, self.b), self.q), [[], []])
        self.b.scheduled_departure_time_est = "12:45:01"
        self.assertTrue(quote(self.q, [self.a, self.b]))
        self.b.available_seats["economy"] = 3
        self.assertIsNone(quote(self.q, [self.a, self.b]))

    def test_overnight_and_loop(self):
        self.c.scheduled_arrival_time_est = "11:00:00+1"
        self.assertIsNone(quote(self.q, [self.c]))
        self.c.scheduled_arrival_time_est = "10:00:00"
        self.assertIsNone(quote(self.q, [self.c]))
        self.a.destination = self.b.origin = "U"
        self.assertIsNone(quote(self.q, [self.a, self.b]))
        # Removing the loop leaves B itself a valid direct flight.
        self.assertEqual(independent(inventory(self.a, self.b, self.c), self.q), [[(400, ("B",))], []])
        with self.assertRaises(ValueError):
            seconds("13:75:00")

    def test_extract(self):
        blob = b'{"x":[{"flights":[]}],"flights": {"A": 4},"ignored":"abc"}'
        self.assertEqual(extract_flights(blob), {"A": 4})
        with self.assertRaises(ValueError):
            extract_flights(b'{"flights":{},"flights":{}}')

    def test_solution(self):
        codes = ["U", "V"]
        a = active(self.q, codes, [self.q.date])
        self.assertEqual(a, (0, 1, 22, 41, 45))
        ref = fit([a, a], [1, -1])
        self.assertEqual(score(a, ref), 0)
        self.assertEqual(exact([[4, 1], [1, 2]], [3, 1]), dict(numerators=[5, 1], denominator=7))
        with self.assertRaises(ValueError):
            exact([[0]], [0])

    def test_roster_and_pairs(self):
        codes = [str(i) for i in range(20)]
        train, held = groups(codes)
        self.assertEqual((len(train), len(held)), (126, 64))
        self.assertFalse(set(train) & set(held))
        self.assertEqual(groups(codes[::-1]), (train, held))
        qs = list(requests(held, ["a", "b", "c"]))
        self.assertEqual(len(qs), 1152)
        self.assertEqual(len(set(qs)), len(qs))
        rows = [dict(cheap=[1, 0])]*18+[dict(cheap=[0, 1])]*18
        modes = [dict(direct=0, transfer=1, intercept=1, shifted=1, trained=i//18)
                 for i in range(36)]
        summary = paired(rows, modes)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["against"]["transfer"]["low"], 0)
        self.assertEqual(summary["against"]["coin"]["low"], .5)
