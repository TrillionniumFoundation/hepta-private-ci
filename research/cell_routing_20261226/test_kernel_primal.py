import json
from pathlib import Path
from unittest import TestCase,main
import numpy as np

from kernel_primal import SETTINGS,aggregate,apply,collect,partition,verify
from kernel_trial import setup
from massive_cell import Demos
from cell_kernel import fit


class TestPrimal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=np.column_stack([np.eye(4,63),np.ones(4)])
        cls.p=np.zeros((64,60))
        cls.demo=Demos(np.array([1,2,3,4]),np.array([7,5,1,2]),np.array([1,1,2,4]))
        cls.groups=partition(cls.demo,cls.x,cls.p)

    def test_duplication(self):
        for source,n in [(7,4),(1,3),(2,2),(4,2),(0,0)]:
            state=aggregate(self.groups,15,source)
            self.assertEqual(int(state.counts.sum()),n)
        for source in (4,6,7):
            self.assertEqual(aggregate(self.groups,1,source).counts[1],1)

    def test_revoke(self):
        full=aggregate(self.groups,15,7)
        part=aggregate(self.groups,2,7)
        changed=full.combine(part,-1)
        keep,y=self.demo.admit(13,7)
        ref=fit(self.x[keep],y,self.p,SETTINGS)
        np.testing.assert_allclose(apply(self.x,self.p,changed.solve()),ref.scores(self.x),atol=1e-12)
        with self.assertRaises(ValueError):
            changed.combine(part,-1)
        with self.assertRaises(ValueError):
            full.combine(part,True)

    def test_invalid(self):
        for peers,sources in ((-1,7),(8,8),(False,1),(1,0.)):
            with self.assertRaises(ValueError):
                aggregate(self.groups,peers,sources)

    def test_zero(self):
        z=aggregate(self.groups,0,7)
        np.testing.assert_array_equal(z.solve(),np.zeros((63,60)))
        m=collect(self.x,np.arange(4),self.p)
        np.testing.assert_allclose(m.rhs.sum(axis=1),np.zeros(63),atol=1e-14)

    def test_all_subsets(self):
        task,data,demo,_,_,_,_,args=setup()
        r=verify(data,demo,args[3],task.owner)
        expected=json.loads(Path(__file__).with_name("kernel_masks.json").read_bytes())
        for key in ("status","buckets","masks","nonempty","total_bytes","deployed_bytes"):
            self.assertEqual(r[key],expected[key])


if __name__=="__main__":
    main()
