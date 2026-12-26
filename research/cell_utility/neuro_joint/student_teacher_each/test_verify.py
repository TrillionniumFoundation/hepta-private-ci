from unittest import TestCase
from . import verify as v


class Serial(TestCase):
    def test_key(self):
        report={"prepare":{},"total":{}}
        for side in (75,95):
            report[str(side)]=v.c.clock(v.c.tick())
        self.assertEqual(v.json.loads(v.json.dumps(report,sort_keys=True)),report)
