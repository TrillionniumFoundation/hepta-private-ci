"""Independent scoring checks and deterministic split invariants."""
import json,os,unittest
from pathlib import Path
from .source import pinned,bind,PAIR,REPORT,inventory,requests,OOV,UNKNOWN,load
from .judge import gold,grade,summarize
from ..multihop_20261229.facts import direct


class Inputs(unittest.TestCase):
    def test_conflict(self):
        sym,rel,db,amb,base,info=inventory(['A\tx\tB','A\tx\tC','A\ty\tB','A\ty\tB'])
        self.assertEqual((len(amb),len(db),info['unique_triples']),(1,1,3))
        self.assertEqual(db[(sym['A'],rel['y'])],sym['B'])

    def test_query_isolation(self):
        items=['foo\tbar\tA#x#ignored#y#omitted',
               'new question\tnew answer\tA#x#wrong#y#wrong',
               'q\tu\tU#x#u#missing#u','bad']
        groups,samples,meta=requests(items,'PQL-2H',{'A':1},{'x':1,'y':2})
        self.assertEqual(samples[0][1:],samples[1][1:])
        self.assertEqual(samples[2][2:],(OOV,(1,UNKNOWN)))
        self.assertEqual(sum(map(len,groups)),1)
        self.assertEqual(meta['invalid'],[4])

    def test_parentheses(self):
        self.assertEqual(gold(['Q\tname_(movie)(other/name_(movie)/)\tpath']),[{'name_(movie)','other'}])
        self.assertRaises(ValueError,gold,['Q\tA(B/)\tpath'])
        self.assertRaises(ValueError,gold,['Q\tA(B/A)\tpath'])

    def test_score(self):
        samples=[(1,55,1,(2,)),(2,55,1,(2,)),(3,57,4,(2,3))]
        scores=grade(samples,[{'B','C'},{'A'},{'A'}],{2:'B'},{(1,(2,)):[2],(4,(2,3)):[2]})
        self.assertEqual(scores,[1,-1,0])
        c=summarize(scores,[0]*3,samples)
        self.assertEqual((c['net'],c['improved_roots'],c['worse_roots']),(0,0,0))

    @unittest.skipUnless('PQ_SOURCE' in os.environ,'fixed external data')
    def test_release(self):
        # Independently use the published final answer in the path to determine
        # the label prefix. No input from this check is used by the model.
        source=Path(os.environ['PQ_SOURCE'])
        results=json.loads((REPORT/'SCORES.json').read_bytes())
        count=0
        for name in PAIR:
            lines=pinned(source,name)
            expected=[]
            for row in lines:
                text,answer,chain=row.split('\t')
                chosen=chain.split('#')[-1].strip()
                self.assertTrue(answer.startswith(chosen+'('))
                self.assertTrue(answer.endswith('/)'))
                expected.append(set(answer[len(chosen)+1:-2].split('/')))
            self.assertEqual(gold(lines),expected)
            count+=len(lines)
            sym,db,amb,original,groups,examples,meta=load(source,name)
            reverse={n:k for k,n in sym.items()}
            self.assertTrue(all(labels<=set(sym) for labels in expected))
            self.assertFalse(set(groups[0])&set(groups[1]))
            queries=groups[1]
            y=direct(db,queries)
            record=json.loads((REPORT/(name+'.json')).read_bytes())
            self.assertEqual(bind(y),record['max_direct'])
            examples=[q for q in examples if q[1]%2]
            scores=grade(examples,expected,reverse,dict(zip(queries,y)))
            self.assertEqual(bind(scores),results['results'][name]['transfer'][-1]['scores'])
        self.assertEqual(count,9731)
