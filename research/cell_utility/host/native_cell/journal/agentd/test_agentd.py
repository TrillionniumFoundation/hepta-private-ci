import os
import unittest


@unittest.skipUnless(all(os.getenv(k) for k in
                         ["HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_AGENTD_PROBE"]),
                     "export all three synthetic workers")
class Module(unittest.TestCase):
    def test_link(self):
        from .demo import main
        data = main(os.environ["HEPTA_CELL_BIN"], os.environ["HEPTA_JOURNAL_BIN"],
                    os.environ["HEPTA_AGENTD_PROBE"])
        self.assertEqual(data["main"]["module"]["ticks"], 6)
        self.assertEqual(data["main"]["module"]["recoveries"], 6)
        self.assertEqual(data["main"]["reads"], [2, 1, 2, 1])
        self.assertTrue(data["main"]["old_files_retained"])
        self.assertEqual(data["mid_request"]["started"], 1)
        self.assertEqual(data["mid_request"]["second"], 0)
        self.assertEqual(data["mid_request"]["retry"], 0)
        for key in ("opposite", "interrupted"):
            self.assertEqual(data[key]["module"]["refused"], 1)
            self.assertEqual(data[key]["applied"], 0)
            self.assertEqual(data[key]["retry_ticks"], 0)


if __name__ == "__main__":
    unittest.main()
