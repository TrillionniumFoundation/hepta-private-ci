from tempfile import TemporaryDirectory
import unittest

from .durable import initialize, open_db, Refused
from .engine import Pair
from .replay import compare


class ExtraCases(unittest.TestCase):
    def test_compound_pending(self):
        # First batch changes the host's top class. The next announcement triggers a
        # flush AND then a method reply, with a crash before the latter is received.
        tasks = (((((2, 5),), ((2, 5),)),),)
        outcomes, _ = compare(tasks, ("preview",))
        restart = outcomes["preview"]["restart"]
        self.assertEqual(restart["before"]["confirmed"], 1)
        self.assertEqual(restart["cached_replies"], 2)
        self.assertEqual(restart["duplicate_rpc"], 1)
        self.assertEqual(outcomes["preview"]["final"]["confirmed"], 2)

    def test_incompatible_record(self):
        with TemporaryDirectory() as folder:
            initialize(folder)
            db = open_db(folder, "reader")
            with db:
                db.execute("UPDATE meta SET version='legacy-symbols'")
            db.close()
            with self.assertRaises(Refused):
                Pair(folder)
