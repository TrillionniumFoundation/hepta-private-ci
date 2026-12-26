from pathlib import Path
from unittest.mock import patch
import unittest

import numpy as np

from argument_fields import features,WIDTH
from argument_lex import Field,parse,field
from argument_model import (eligible,expand,loss,minibatch,pick,all_true,assess,
                            sufficient,direct,decode,score)
from argument_stage import choose,reconstruct,MISS,UNPAIRED


def example(question="From Rosa to Lima tomorrow at noon",response="no",answer="Lima",pred=0):
    action = dict(name="Book",required_slots=["city","date"],optional_slots={"size":"1"})
    def slot(k,choices=()):
        return dict(name=k,description=k,is_categorical=bool(choices),possible_values=choices)
    directory = [dict(service_name="A",slots=[slot("city"),slot("date"),slot("size",["1","2","3"])],
                      intents=[action,dict(name="Wait",required_slots=[],optional_slots={})])]
    f = dict(service="A",service_call=dict(method="Book",parameters={"city":answer,"date":"2019-03-02"}))
    turns = [dict(speaker="USER",utterance=question,frames=[{"state":answer}]),
             dict(speaker="SYSTEM",utterance=response,frames=[f],service_results=[answer])]
    def read(root,spec):
        return directory if spec[0].endswith("schema.json") else [dict(dialogue_id="0",turns=turns)]
    with patch("argument_stage.jobs",return_value=[("q/schema.json",),("q/dialogue.json",)]), \
         patch("argument_stage.read",side_effect=read):
        return reconstruct(Path(), "train", np.asarray([pred]))


class Arguments(unittest.TestCase):
    def test_visibility(self):
        a,s = example()
        b,t = example(response="Book completely different thing tomorrow",answer="NotIncluded")
        self.assertEqual(s,t)
        np.testing.assert_array_equal(a.x,b.x)
        self.assertTrue(np.all(a.target>=0))
        self.assertEqual(int(b.target[0]),MISS)
        c,r = example(question="At home all day")
        self.assertNotEqual(s,r)
        self.assertEqual(c.target[0],MISS)
        d,u = example(pred=1)
        self.assertEqual(d.field_end[-1],d.field_end[-2])
        np.testing.assert_array_equal(a.x,d.x)
        np.testing.assert_array_equal(d.call,[0,0])
        np.testing.assert_array_equal(d.chosen,[0,1])
        self.assertEqual(d.target[-1],d.bound[-2])

    def test_grammar(self):
        def vals(sentence,k):
            return [t.value for t in parse(sentence).spans[k]]
        self.assertIn("2019-03-03",vals("the day after tomorrow","date"))
        self.assertIn("2019-03-08",vals("March 8th","date"))
        self.assertIn("2019-03-05",vals("Tuesday morning","date"))
        self.assertIn("00:00",vals("at 12 am","clock"))
        self.assertIn("12:00",vals("at noon","clock"))
        self.assertIn("16:30",vals("4:30 p.m.","clock"))
        self.assertIn("18:00",vals("six in the evening","clock"))
        self.assertEqual(vals("at 24:10","clock"),[])
        self.assertEqual(vals("half past 33 pm","clock"),[])
        self.assertIn("2",vals("two seats","count"))
        f = Field("origin","open",None,(),-1,frozenset(),False)
        lines = [parse("From New York to Lake View")]
        values,x,p,dropped = features(lines,f)
        self.assertEqual(choose(lines,[f],[values.index("New York")]),{"origin":"New York"})
        self.assertEqual(choose(lines,[f],[0]),{})
        self.assertEqual(choose(lines,[],[]),{})
        self.assertEqual(x[WIDTH*values.index("New York")+46],1)
        self.assertEqual(x[WIDTH*values.index("Lake View")+47],1)
        with self.assertRaises(ValueError):
            choose(lines,[f],[-1])
        with self.assertRaises(ValueError):
            features(lines*2,f)

    def test_limit_and_defaults(self):
        f = Field("name","open","abc",("xyz",),0,frozenset(),False)
        lines = [parse(" ".join("Place"+chr(65+i//26)+chr(65+i%26) for i in range(140)))]
        v,x,d,n = features(lines,f)
        self.assertGreater(n,0)
        self.assertEqual(len(v),64)
        self.assertEqual(v[d],"abc")
        self.assertIn("xyz",v)
        self.assertEqual(v[0],None)
        self.assertEqual(len(x),WIDTH*64)
        g = Field("type","enum","dontcare",("2","4"),0,frozenset(),True)
        v,x,d,n = features([parse("I need two")],g)
        self.assertIsNone(v[d])
        self.assertEqual(x[v.index("2")*WIDTH+18],1)

    def test_equations(self):
        d,_ = example()
        ix = eligible(d)
        g,b,n = sufficient(d,ix)
        direct_rows = []
        for k in ix:
            for j in range(d.bound[k],d.bound[k+1]):
                if j!=d.target[k]:
                    direct_rows.append(d.x[d.target[k]].astype(float)-d.x[j])
        a = np.asarray(direct_rows)
        self.assertEqual(len(a),n)
        np.testing.assert_array_equal(a.T@a,g)
        np.testing.assert_array_equal(a.sum(axis=0),b)
        for j in range(len(ix)+1):
            u = sufficient(d,ix[:j])
            v = sufficient(d,ix[j:])
            for p,q,r in zip(u,v,(g,b,n),strict=True):
                np.testing.assert_array_equal(p+q,r)
        w = direct(g,b,1)
        np.testing.assert_allclose((g+np.eye(WIDTH))@w[0],b,rtol=0,atol=1e-12)
        self.assertEqual(assess(d,w)["objects"],1)

    def test_derivative(self):
        d,_ = example()
        rng = np.random.default_rng(509)
        data = minibatch(d,eligible(d)[::-1])
        for shapes in ([(WIDTH,)],[(WIDTH,),(WIDTH,16),(16,)]):
            p = [rng.normal(size=s)/5 for s in shapes]
            f,grad = loss(*data,p)
            x,start,seg,y = data
            z = x@p[0]
            if len(p)>1:
                z += np.tanh(x@p[1])@p[2]
            ref = np.mean([np.log(np.exp(z[seg==j]).sum())-z[k] for j,k in enumerate(y)])
            self.assertAlmostEqual(f,ref+0.00005*sum((a*a).sum() for a in p))
            for q,g in zip(p,grad,strict=True):
                delta = rng.normal(size=q.shape)
                orig = q.copy()
                q[:] = orig+delta*1e-6
                a = loss(*data,p)[0]
                q[:] = orig-delta*1e-6
                b = loss(*data,p)[0]
                q[:] = orig
                self.assertAlmostEqual((a-b)*5e5,np.sum(g*delta),places=6)

    def test_ties_and_empty(self):
        selected,t = pick(np.array([2,2,1,1,3,3,0]),np.array([0,3,4,7]))
        self.assertEqual(t,2)
        np.testing.assert_array_equal(selected,[0,3,4])
        np.testing.assert_array_equal(all_true(np.array([False,True]),np.array([0,0,1,2,2])),
                                      [True,False,True,True])


if __name__=="__main__":
    unittest.main()
