import random
import socket
import unittest
from ..direct_flight_defer.test_defer import Fake, batches
from ..direct_flight_factor.rollout import deploy
from ..direct_flight_delta.codec import combine
from .bucket import ORDERED, CODES, END
from .workers import Stream, launch
from .replay import evaluate, trace
from .run import verify


class StreamTest(unittest.TestCase):
    def test_faults(self):
        for mode in ORDERED:
            code = CODES[mode]
            for raw in (code.encode(1, 0), code.encode(3, 1), code.encode(2, 1)[:-1], END):
                a, b = socket.socketpair()
                with a, b:
                    root = Stream(a, 0, 1, {}, mode)
                    root.path.accept(1)
                    root.path.propose(1)
                    root.next_receive = 2
                    b.sendall(raw)
                    b.shutdown(socket.SHUT_WR)
                    self.assertRaises((EOFError, ValueError), root.accept, 2, None)
                    self.assertEqual(root.path.summary(), [1, 1, 0, 1, 1])
            for last in (b"", END[:1], code.encode(144, 0), code.encode(144, 1), b"FS02"):
                a, b = socket.socketpair()
                with a, b:
                    root = Stream(a, 0, 1, {}, mode)
                    for n in range(1, 145):
                        root.path.accept(n)
                        root.path.propose(n)
                    b.sendall(last)
                    b.shutdown(socket.SHUT_WR)
                    self.assertRaises((EOFError, ValueError), root.finish)
                    self.assertEqual(root.path.summary(), [144, 144, 143, 1, 1])

    def test_schedule(self):
        src = Fake()
        daily, schedule = [], []
        rng = random.Random(875)
        state = src.initial
        for n in range(12):
            slots = list(range(384))
            rng.shuffle(slots)
            tasks = batches(slots, [rng.randrange(8) for _ in range(128)], rng)
            day = deploy(src, tasks, n, state, "11", False, None, None)
            schedule.append(tasks)
            daily.append(day)
            state = day.end
        states, changes = trace(src, daily, schedule)
        clocks = {k: [0, 0] for k in CODES}
        totals = evaluate(states, changes, False, clocks)
        self.assertEqual(totals, evaluate(states, changes, True, clocks))
        for kind in ORDERED:
            reports, _ = launch([1]+[0]*7, changes, kind, False, combine, "synthetic")
            ledger = verify(reports, states, totals[kind])
            self.assertEqual(ledger["confirmed"], 2044)
