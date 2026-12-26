from unittest import TestCase
from . import device as d
from ..student_teacher_survey.test_device import mock


class Service(TestCase):
    def test_routes(self):
        for name,result in (((True,True,True,True),90),((False,True,True,True),0),
                            ((True,False,True,True),None),((True,True,False,True),0),
                            ((True,True,True,False),None)):
            self.assertEqual(d.route(90,d.Grant(*name,0),4096),result)

    def test_disabled(self):
        def no_calls(ids):
            self.fail("unrequested input")
        self.assertTrue(all(not x.any() for x in d.stream(None,None,10,no_calls)))

    def test_incomplete(self):
        rank=d.np.zeros((3,48),dtype=d.np.uint16)
        tags=d.np.zeros((3,48),dtype=d.np.uint8)
        rank[1,2]=19600
        tags[2,5]=4
        self.assertEqual(d.valid_vectors(rank,tags).tolist(),[True,False,False])

    def test_cutoff(self):
        packet=mock()
        n=1625
        grid=d.struct.pack("<7H64h",0,30,60,90,120,150,2139,*([1]*64))
        record=d.g.HEADER.pack(12,2,n,4096,n,n+1)+grid
        fields=d.prior.observation([0,1]*n,[3]*2*n)
        with d.compiled() as (dll,_):
            self.assertEqual(d.prior.apply(dll,packet,record,fields,4096,2),(75,n))
            for invalid in (record[:-1],bytes([10])+record[1:],bytes([11])+record[1:]):
                self.assertEqual(d.prior.apply(dll,packet,invalid,fields,4096,2),(0,0))
            fields[5][-1]=0
            self.assertEqual(d.prior.apply(dll,packet,record,fields,4096,2),(0,0))
