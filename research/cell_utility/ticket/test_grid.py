import unittest
import numpy as np
from . import test_entry as ex
from .grid import (sl,en,prepare_text,compile_table,situations,literal,mix,path,
                   qualify,choose,TAILS)


class Finite(unittest.TestCase):
    def test_replay(self):
        d = ex.Switch()
        d.setUp()
        x,y,o = d.data
        stats = en.counts(d.data,d.mat)
        cols = [sl.selected(a,8) for a in sl.dictionary(stats)]
        model = cols,sl.build([sl.contribution(d.data,d.mat,cols)])[0]
        nb = sl.learn(stats,"main")
        text = prepare_text(model,nb,d.mat)
        table = compile_table(d.base,model,nb,x,o,text)
        for q in (0,2,4):
            for t in (0,4):
                for norm in (0,1):
                    for cut in (-10,0,10):
                        p = [q,t,norm,4,cut]
                        u = literal(d.base,model,nb,x,o,text,p)
                        v,_ = path(table[2:],mix(*table[:2],q,t),situations(o),norm,cut)
                        np.testing.assert_array_equal(u,v)

    def test_selection(self):
        rows = [dict(policy=[q,t,n,r,0],accepted=False,whole=730,hit=900,new=90,false=20)
                for q in range(5) for t in range(5) for n in (0,1) for r in TAILS]
        self.assertEqual(choose(rows),dict(main=0,free=0,direct=160,fixed=98))
        rows[88].update(accepted=True,whole=1)
        self.assertEqual(choose(rows)["main"],88)
        self.assertEqual(choose(rows)["free"],0)
        row = dict(coverage=[1,1,3],legacy=80,new=5,false=9)
        ref,base = dict(new=4,false=10),dict(legacy=100)
        self.assertTrue(qualify(row,ref,base))
        for k,v in [("coverage",[1,1,0]),("legacy",79),("false",10),("new",4)]:
            self.assertFalse(qualify({**row,k:v},ref,base))
