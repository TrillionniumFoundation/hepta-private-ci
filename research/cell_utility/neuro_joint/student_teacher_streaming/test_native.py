from unittest import TestCase
from . import native as n
from ..student_teacher_survey.test_device import mock


class Native(TestCase):
    def test_disagreement_and_reset(self):
        packet=mock()
        ranks=n.np.zeros((128,48),dtype=n.np.uint16)
        own=n.np.full_like(ranks,3,dtype=n.np.uint8)
        ranks[0,47]=1
        with n.compiled() as (fn,_):
            for tag in n.r.TAGS:
                reference=None
                for width in (1,2):
                    for step in n.MODES:
                        report,times=n.execute(fn,packet,n.r.live.old.prior.policy(tag),ranks,own,width,step)
                        self.assertEqual(report[0].tolist(),[1,0,0])
                        self.assertFalse(report[1:64].any())
                        self.assertEqual(report[64].tolist(),[1,1,0])
                        self.assertEqual(times.shape,(2//width,2))
                        if reference is None:
                            reference=report.copy()
                        else:
                            self.assertTrue(n.np.array_equal(reference,report))

    def test_threshold(self):
        row=n.describe([48*64000-1,48*64000,48*64000+1],1)
        self.assertEqual((row["over"],row["median_ns_per_endpoint_period"]),(1,64000))

    def test_request_digest_schema(self):
        result=n.json.loads((n.HERE/"results.json").read_bytes())
        expected=n.r.live.old.read("../student_teacher_rollin/results")
        for tag in n.r.TAGS:
            digest=result["policies"][str(tag)]["digest"]
            self.assertEqual(digest,expected["policies"][str(tag)]["future"]["digest"])
