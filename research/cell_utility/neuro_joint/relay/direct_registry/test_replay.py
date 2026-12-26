from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from prefix import task_root
from ..direct_observe.run import study as former
from ..direct_observe.test_measures import transcript
from .run import study


class ReplayTests(TestCase):
    def test_bridge(self):
        def synthetic(archive,domain,teacher):
            keys = sorted((task_root(domain,i),i) for i in range(15))
            data = [transcript(i,t,domain,unknown=(j>=10 and t==2))
                    for j,(_,i) in enumerate(keys) for t in range(4)]
            return [k for k,i in keys],data
        d = "airline"
        with patch(former.__module__+".read",synthetic), TemporaryDirectory() as tmp:
            old,_ = former(tmp,None,d,0)
        with patch(study.__module__+".read",synthetic), TemporaryDirectory() as tmp:
            record,_ = study(None,d,tmp,old,1)
        self.assertEqual(record["manifest"]["cal_count"],2)
        self.assertEqual(record["manifest"]["primary"],7)
        self.assertEqual(len(record["choices"]),14)
        for panel in record["panels"].values():
            self.assertEqual(panel["streams"]["full"]["observed"],20)
            self.assertAlmostEqual(panel["prior"]["rows"],.75)
            self.assertAlmostEqual(panel["policies"][7]["policies"]["chosen"]["rows"],1.)
