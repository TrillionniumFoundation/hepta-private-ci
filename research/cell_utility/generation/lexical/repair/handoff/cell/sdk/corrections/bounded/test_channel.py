from io import BytesIO
import unittest

from ...telemetry.model import requests, directory
from ..teaching import pooled
from .engine import RULES, SCHEDULE, Student, divide
from .channel import channel
from .run import panel


class Causal(unittest.TestCase):
    def test_boundaries(self):
        episode = ((((4, 2), (4, 5)), ((4, 1),)), (), (((13, 0),),), ())
        sample = (episode, ((),)*4, episode, episode, episode)
        shape = tuple(requests(directory(sample)))
        table = pooled(sample)
        for schedule in SCHEDULE:
            for mode in RULES:
                state = table if mode.endswith("LL") else None
                sender = Student(mode, state)
                packets = [sender.play(g) for g in divide(sample, schedule)]
                buffer = BytesIO(b"".join(packets)+b"never read")
                receiver = Student(mode, state)
                offset = 0
                for data, group in zip(packets, divide(shape, schedule), strict=True):
                    self.assertEqual(data, receiver.play(group, buffer.read))
                    offset += len(data)
                    self.assertEqual(offset, buffer.tell())
                self.assertEqual(receiver.check(), sender.check())
        with channel([str(i) for i in range(13)]) as pipe:
            cases, _ = panel(pipe, sample, table)
        self.assertEqual(cases["batch"]["KT"]["packets"], 12)
        self.assertEqual(cases["task"]["KT"]["packets"], 5)
        self.assertEqual(cases["trial"]["KT"]["packets"], 20)
        self.assertEqual(cases["archive"]["KT"]["packets"], 1)

    def test_all_empty(self):
        stream = (((), (), (), ()),)
        with channel([str(i) for i in range(13)]) as pipe:
            cases, _ = panel(pipe, stream, pooled(stream))
        self.assertEqual(cases["batch"]["D"]["payload"], 0)
        self.assertEqual(cases["task"]["aKT"]["payload"], 1)
