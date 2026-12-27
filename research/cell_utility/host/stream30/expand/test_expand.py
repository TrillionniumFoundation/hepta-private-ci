"""No public archives. A positive synthetic route, a blank and a forced overflow."""
import asyncio
from dataclasses import replace
import os
from unittest import TestCase, skipUnless

from ..connection.public import DIRECT, CONNECTION, answer
from .model import teachers, selected, preliminary
from .runner import approve
from .service import compact, build, locations, Service
from .worker import Reader, handle

KEY = (DIRECT, "QZZ", "ZZQ", "2024-05-12")


def row(n, a, b, dep="11", arrive="12"):
    return dict(flight_number=str(n), origin=a, destination=b,
                scheduled_departure_time_est=dep, scheduled_arrival_time_est=arrive,
                dates={KEY[-1]: dict(status="available", prices={}, available_seats={})})


def demo():
    return {i: row(i, "QZZ", "ZZQ") for i in range(9)} | {
        9: row(9, "QZZ", "XXQ"), 10: row(10, "XXQ", "ZZQ", "13", "14")}


class Cases(TestCase):
    def test_reference(self):
        raw = demo()
        bank = tuple(raw.values())
        self.assertEqual(compact(bank, KEY), (9, None))
        for method in (DIRECT, CONNECTION):
            key = method, *KEY[1:]
            self.assertEqual(build(bank, key, locations(bank, key)),
                             answer(raw, key[1:], connect=method == CONNECTION))
        key = CONNECTION, *KEY[1:]
        self.assertEqual(compact(bank, key), (1, [(9, 10)]))

    def test_registration(self):
        for source in range(3):
            for mode, cap in zip("HTUX", (66, 98, 2, 2)):
                links = teachers(source, 49, mode)
                self.assertEqual(len(links), cap)
                self.assertTrue(all(t != source and (i == 49) == (mode == "U")
                                    for t, i, _ in links))
        self.assertEqual(selected([3, 1, 0, 1], "min"), [1])
        self.assertEqual(selected([0], "min"), [])
        self.assertEqual(preliminary("U", [KEY], {}), ["R"])

    def test_once(self):
        service = Service(None, demo(), lambda: 0)
        lease = approve(1)
        service.request(lease, [KEY], ["I"])
        details, charges = service.more(lease, [0])
        self.assertEqual((len(details[0][1]), charges[0]), (9, 1))
        with self.assertRaises(PermissionError):
            service.more(lease, [0])

    def test_retired(self):
        for reason in ("stage", "expired", "snapshot", "batch"):
            clock = [0]
            server = Service(None, demo(), lambda: clock[0])
            lease = approve(1)
            server.request(lease, [(CONNECTION, *KEY[1:])], ["I"])
            if reason == "stage":
                lease = replace(lease, stage=2)
            elif reason == "expired":
                clock[0] = lease.expires
            elif reason == "snapshot":
                server.bank = tuple(demo().values())
            else:
                server.request(approve(2), [KEY], ["R"])
            with self.assertRaises(PermissionError):
                server.more(lease, [0])
            self.assertIsNone(server.entries)


@skipUnless(os.getenv("TEST_LOCAL_AGENT_TYPES") == "1", "offline SDK only")
class Processing(TestCase):
    def test_sdk(self):
        from ..trial import offline
        from .runner import episode
        from .study import guard

        class Port:
            def __init__(self, worker):
                self.worker = worker

            def call(self, *cmd):
                try:
                    return handle(self.worker, cmd)
                except PermissionError:
                    return "denied"
        raw = demo()
        first, second = Port(Service(None, raw)), Port(Reader())
        with offline():
            self.assertTrue(all(guard(first, second, raw)))
            for ticket, arm in enumerate("LRIU", 10):
                outcome, chose = asyncio.run(episode(first, second, raw,
                    [KEY, (CONNECTION, *KEY[1:])], approve(ticket), arm, {}, "min", 1))
                self.assertEqual((outcome["rows"], chose), (1, [1]))
                self.assertEqual(outcome["expanded"], int(arm == "I"))
