import json
from unittest import TestCase
from .verify import replay_all,HERE


class DeviceExchange(TestCase):
    def test_independent_replay(self):
        observed=replay_all()
        saved=json.loads((HERE/"summary.json").read_text())
        self.assertEqual(observed,{k:v for k,v in saved.items() if k not in ("core","probes")})
        self.assertEqual(observed["transitions"],84)
        self.assertEqual(observed["choices"],[[x]*6 for x in (1,-1,0,0,1)])
        self.assertEqual([t[3] for t in observed["totals"]],[40960]*2+[0]*3)
        self.assertEqual(sum(t[0] for t in observed["totals"]),636190)
        self.assertEqual(observed["totals"][1][4]+observed["totals"][1][5],40960)
