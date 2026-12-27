import unittest
from io import BytesIO
from unittest.mock import patch
from . import replay


class Feedback(unittest.TestCase):
    def run_three(self,second):
        episodes={t:{i:{0:i} for i in range(3)} for t in replay.TEACHERS}
        order=[(frozenset([a]),[i]) for i,a in enumerate("ABC")]
        def live(i,mode):
            for _ in range(24):
                yield "query",(0,b"p")
                yield "outcome",second if i==1 else 2
        out=BytesIO(),BytesIO()
        with patch.object(replay,"live",live):
            data,_=replay.sequence(episodes,order,"service_lookup",out)
        self.assertEqual(data["students"]["prior/R/7"]["labels"],6)
        self.assertEqual(data["students"]["prior/R/7"]["calls"],6)
        self.assertEqual(data["students"]["prior/R/7"]["bytes"],78)
        return [stream.getvalue() for stream in out]

    def test_embargo(self):
        n=1+24*3*12
        yes,no=self.run_three(2),self.run_three(0)
        for a,b in zip(yes,no):
            self.assertEqual(a[:2*n],b[:2*n])
        self.assertNotEqual(yes[0][2*n:],no[0][2*n:])
        self.assertEqual(yes[1][2*n:],no[1][2*n:])
