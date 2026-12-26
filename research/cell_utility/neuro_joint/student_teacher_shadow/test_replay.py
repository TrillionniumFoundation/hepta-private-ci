from hashlib import sha256
import json
from unittest import TestCase

from . import replay as r


class Archive(TestCase):
    def test_evidence(self):
        report = json.loads((r.HERE/"results.json").read_bytes())
        self.assertEqual(set(report["files"]),set(r.FILES))
        for name,digest in report["files"].items():
            self.assertEqual(sha256((r.HERE/name).read_bytes()).hexdigest(),digest)
        self.assertTrue(report["archive_match"])
        self.assertTrue(report["unchanged"])
        self.assertEqual(report["stored_episodes"],0)
        self.assertEqual(report["active_leases"],0)
        self.assertEqual(report["withdrawn"],23)

    def test_coverage(self):
        report = json.loads((r.HERE/"results.json").read_bytes())
        counts = report["counts"]
        self.assertEqual(counts["episodes"],396)
        self.assertEqual(counts["predictions"],counts["assistant"])
        self.assertEqual(sum(report["reasons"].values()),5420)
        self.assertEqual(counts["after_event"],counts["user"]+counts["tool"]-counts["suppressed"])
        self.assertEqual(counts["callbacks"],counts["user"]+counts["tool"]+counts["assistant"])
        self.assertGreater(counts["retries"],0)
        self.assertGreater(counts["suppressed"],0)
        old = json.loads((r.t.HERE/"results.json").read_bytes())
        self.assertEqual(report["reasons"],old["reasons"][r.c.MAIN])
        for k in ("hit","missing","extra","proposed"):
            self.assertEqual(counts[k],old["results"][r.c.MAIN]["all"][k])
