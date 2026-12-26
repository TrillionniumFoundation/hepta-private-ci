import json
import unittest

import numpy as np

from . import readout as r,train


class Selection(unittest.TestCase):
    def test_discrete_xor_and_minimality(self):
        z=np.zeros((4,68),int)
        z[:,1]=1
        z[:,4:7]=[[0,0,0],[1,0,1],[0,1,0],[1,1,1]]
        y=np.array([0,1,1,0])
        model,info=r.fit_table(z,y)
        self.assertEqual(info["tested"],[1,3,3,1])
        self.assertEqual(model[0],(0,1))
        self.assertEqual(r.final(z,r.MAIN,model).tolist(),y.tolist())
        z[:,[1,2]]=z[:,[2,1]]
        self.assertEqual(r.final(z,r.MAIN,model).tolist(),[-1]*4)

    def test_empty_subset_and_duplicate_tie(self):
        z=np.zeros((2,68),int)
        z[:,1]=1
        z[1,8]=1
        model,info=r.fit_table(z,np.array([3,3]))
        self.assertEqual(model[0],())
        z[1]=z[0]
        model,info=r.fit_table(z,np.array([3,5]))
        self.assertEqual(info["max_correct"],1)
        self.assertEqual(r.final(z,r.MAIN,model).tolist(),[-1,-1])
        with self.assertRaises(ArithmeticError):
            r.classes(z*0,())

    def test_support_rank_and_conflict(self):
        z=np.eye(2)[[0,1,1]]
        labels=np.array([1,3,3])
        result=r.linear_audit(z,labels,z[:1])
        self.assertEqual(result["covered_rows"],1)
        self.assertEqual(result["margin"],"witness")
        self.assertGreaterEqual(result["min_gap"],1-1e-7)
        labels[-1]=1
        result=r.linear_audit(z,labels,z)
        self.assertEqual(result["margin"],"conflict")
        self.assertEqual(result["max_correct"],2)

    def test_guard_reads_only_first_step(self):
        now=np.eye(64,dtype=int)[5]
        first=np.eye(64,dtype=int)[9]
        paths=[(tuple(x),tuple(first),tuple(now)) for x in
               (first,0*first,first+np.eye(64,dtype=int)[10])]
        counts=np.zeros((4,8),dtype=int)
        counts[:,3]=1
        student=r.Student("first_table",None,((),counts),[],True)
        self.assertEqual(student.next(paths,2)[0],[3,-1,-1])
        student.guarded=False
        self.assertEqual(student.next(paths,2)[0],[3,3,3])

    def test_scale_preserves_current_and_bias(self):
        x=np.zeros((1,64))
        mem=x.copy()
        x[0,6]=1
        mem[0,11]=.125
        mem[0,24]=.25
        original=r.design((x,mem),r.p.MAIN)
        up=r.design((x,mem),"scale8")
        binary=r.design((x,mem),"positive")
        self.assertTrue(np.array_equal(original[:,:64],up[:,:64]))
        self.assertTrue(np.array_equal(8*original[:,64:-1],up[:,64:-1]))
        self.assertEqual((binary[0,75],binary[0,88],binary[0,134],up[0,-1]),(1,.25,1,1))

    def test_record(self):
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(lock["sources"],train.identity())
        record=lock["training"]
        self.assertEqual(record["steps"],3234)
        self.assertEqual(set(record["models"]),set(r.MODES))
        old=json.loads((train.prior.HERE/"lock.json").read_bytes())
        for name in r.BASE:
            self.assertEqual(record["models"][name]["digest"],
                             old["training"]["conditions"]["handoff"]["models"][name]["digest"])
