import unittest

from .client import ALL, one, compare
from .pipe import local_program
from .stream import WINDOWS


class Timing(unittest.TestCase):
    def test_ends(self):
        stream = tuple(((((1, 1),),)*i, (), (((2, 1), (2, 1)),), ()) for i in range(11))
        with local_program(tuple(str(i) for i in range(13))) as pipe:
            for width in WINDOWS:
                rows = {k: one(stream, width, k, pipe, dict(wrong=0, events=77))[0] for k in ALL}
                compare(rows)
                self.assertEqual(rows["attached"]["trials"], 44)
