from unittest import TestCase
from .report import read
from .run import lock,digest


class Trial(TestCase):
    def test_archive(self):
        old = read("../direct_flight_links/results")
        current = read()
        self.assertEqual(current["study"],digest(old))
        self.assertEqual(current["source"],lock())
        for name in ("original","exchanged"):
            self.assertEqual(current[name]["physical"],old[name]["physical"])
            before = old[name]["observed"]
            now = current[name]["observed"]
            for v,p in zip(now["rows"],before["rows"],strict=True):
                d = dict(zip(now["fields"],v,strict=True))
                prior = dict(zip(before["fields"],p["values"]["all"],strict=True))
                self.assertEqual(d["copies"],prior["trials"])
                self.assertEqual(d["answered"],prior["answers_unique"])
                self.assertEqual(d["answered"],d["required"]+d["optional"])
                self.assertLessEqual(d["required"],prior["response_updates"])
                self.assertLessEqual(d["lower"],d["best"])
                self.assertLessEqual(d["best"],sum(v[10:14]))
                self.assertLessEqual(d["extra"],d["optional"])
                self.assertEqual(sum(v[6:10]),prior["wire"]-prior["controls"])
                self.assertEqual(1000*prior["hit"]-sum(v[6:10])-prior["controls"],prior["net"])
                if d["open"]==0:
                    self.assertLessEqual(d["peak_optional"],12)
                    self.assertLessEqual(d["best"],sum(v[6:10]))
                    self.assertEqual(d["best"],d["lower"])
