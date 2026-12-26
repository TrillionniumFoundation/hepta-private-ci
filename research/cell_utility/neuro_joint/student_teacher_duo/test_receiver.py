from unittest import TestCase

from . import receiver as r

np=r.np


class Actions(TestCase):
    def test_dump(self):
        x=np.arange(8,dtype=np.uint8)
        data,_=r.dump(dict(admit=x,duo=x[::-1]))
        self.assertEqual(list(data),[k for i in range(8) for k in (i,7-i)])

    def test_paired(self):
        commands=dict(admit=np.array([1]+[0]*63),duo=np.array([1,2]+[0]*62))
        rows=np.zeros((64,48,2,2),dtype=np.int64)
        rows[:,:,0,0]=100
        rows[:,:,0,1]=1
        gains=np.ones((64,48),dtype=np.int64)
        info,delta=r.scores(rows,gains,commands,512)
        self.assertEqual(info["pairs"]["duo_admit"]["up"],48)
        self.assertEqual(info["pairs"]["duo_four"]["down"],63*48)
        self.assertTrue((delta==412).all())
