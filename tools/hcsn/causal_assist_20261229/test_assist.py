"""Portable synthetic tests, no compiler, repository or downloaded source required."""
from io import BytesIO
from itertools import product
import json
from unittest import TestCase,main

import assist as a
from local_hia import Invalid,parse,event
from posterior import OPS

MASK = 'block b(x:u64,y:u64)\n  r:bool = compare.?(x,y)'
OPEN = dict(op='open',snippet=MASK)
DOMAIN = dict(type='u32',context=7)


def run(req):
    return a.Session().accept(req)


class Language(TestCase):
    def test_context(self):
        self.assertEqual(parse(MASK).context,7)
        self.assertEqual(parse(MASK.replace('u64','usize')).context,5)
        for value,key in [(0,18),(1,20),(48,21),(57,22),(10,23),(33,24),(3,25),(255,26),
                          (2**31,27),(1024,29)]:
            site=parse('block b(x:u64)\n y:u64 = const() {"value":'+str(value)+'}\n r:bool = compare.?(x,y)')
            self.assertEqual(site.context,key)
            self.assertEqual(site.right,(value,value))

    def test_cast(self):
        site=parse('block b(x:u64)\n a:u64 = const() {"value":257}\n'
                   ' b:u8 = int.cast(a) {"mode":"wrap"}\n y:u64 = int.cast(b) {"mode":"wrap"}\n'
                   ' r:bool = compare.?(x,y)')
        self.assertEqual(site.right,(1,1))
        self.assertEqual(site.context,29)
        self.assertEqual(parse(MASK.replace('(x,y)','(x,x)')).tests(),((0,0),))
        with self.assertRaises(Invalid):
            parse('block b(x:u64)\n a:u64 = const() {"value":257}\n'
                  ' b:u8 = int.cast(a) {"mode":"checked"}\n r:bool = compare.?(x,x)')

    def test_input_grammar(self):
        for raw in (MASK.replace('.?(','.lt('),MASK+'\nret(r)',MASK.replace('y:u64','x:u64'),
                    MASK.replace('x:u64','x:u32'),MASK.replace('x,y','x,z'),MASK+'\0',
                    MASK.replace('r:bool','__hia_private:bool'),MASK.replace('compare.?','call'),
                    MASK.replace('u64','i64'),MASK.replace('u64','bool'),MASK+' '*8200):
            with self.assertRaises(Invalid):
                parse(raw)

    def test_witnesses(self):
        spans = [[x,y] for x in range(4) for y in range(x,4)]
        for left,right in product(spans,repeat=2):
            s=event(DOMAIN|dict(left=left,right=right))
            actual={(x>y)-(x<y) for x in range(left[0],left[1]+1)
                    for y in range(right[0],right[1]+1)}
            self.assertEqual(actual,{(x>y)-(x<y) for x,y in s.tests()})


class Evidence(TestCase):
    def test_full(self):
        for i,op in enumerate(OPS):
            tests=[[x,y,a.PREDICATES[i](x,y)] for x,y in ((0,0),(0,1),(1,0))]
            r=run(OPEN|dict(receipts=tests))
            self.assertEqual((r['status'],r['symbol'],r['next']),('unique','compare.'+op,None))
            self.assertEqual(len(r['counterexamples']),5)
            for k,v in r['counterexamples'].items():
                x,y,b=tests[v['receipt']-1]
                self.assertIs(a.PREDICATES[OPS.index(k)](x,y),v['candidate_value'])
                self.assertIsNot(b,v['candidate_value'])

    def test_all_finite_traces(self):
        # Compare every possible three-way binary truth table including contradictions.
        points=((0,0),(0,1),(1,0))
        for mask in product((False,True),repeat=3):
            out=run(OPEN|dict(receipts=[[x,y,v] for (x,y),v in zip(points,mask)]))
            expected=[k for k,fn in zip(OPS,a.PREDICATES) if all(fn(x,y)==v for (x,y),v in zip(points,mask))]
            self.assertEqual(out['possible'],expected)
            self.assertEqual(out['status'],'unique' if expected else 'contradiction')
        self.assertEqual(run(OPEN|dict(receipts=[[0,1,True],[0,2,False]]))['status'],'contradiction')

    def test_adaptive_bound(self):
        for context,truth,budget in product(range(32),range(6),range(3)):
            sess = a.Session()
            reply = sess.accept(dict(op='open',event=DOMAIN|dict(context=context),budget=budget))
            seen = set()
            while reply['next']:
                question = reply['next']
                x,y = question['x'],question['y']
                self.assertNotIn((x,y),seen)
                seen.add((x,y))
                self.assertLessEqual(len(seen),budget)
                reply=sess.accept(question|dict(value=a.PREDICATES[truth](x,y)))
            self.assertIn(OPS[truth],reply['possible'])
            if reply['status']=='unique':
                self.assertEqual(reply['symbol'],'compare.'+OPS[truth])
            else:
                self.assertIsNone(reply['symbol'])
                self.assertEqual(reply['status'],'ambiguous')

    def test_ambiguity(self):
        s=run(dict(op='open',event=DOMAIN|dict(right=[0,0]),receipts=[[0,0,True],[1,0,False]]))
        self.assertEqual(set(s['possible']),{'eq','le'})
        self.assertEqual(s['reason'],'same_behavior_in_local_domain')
        self.assertIsNone(s['next'])
        self.assertIsNone(s['symbol'])
        q=run(OPEN|dict(budget=0,history=[[j,7,2] for j in range(1,513)]))
        self.assertIsNone(q['symbol'])
        self.assertEqual(q['reason'],'query_budget_exhausted')

    def test_binding_and_reset(self):
        sess = a.Session()
        out = sess.accept(OPEN)
        question = out['next']
        valid = question|dict(value=True)
        for bad in (question,valid|dict(value=1),valid|dict(ticket='no'),valid|dict(step=True),
                    valid|dict(y=-1),valid|dict(x=True),valid|dict(step=2),valid|dict(extra='x')):
            with self.assertRaises(Invalid):
                sess.accept(bad)
            self.assertEqual(a.analyze(sess.state),out)
        sess.accept(valid)
        with self.assertRaises(Invalid):
            sess.accept(valid)
        sess.accept(OPEN|dict(history=[[1,7,4]]))
        with self.assertRaises(Invalid):
            sess.accept(valid)
        self.assertEqual(sess.accept(OPEN),out)

    def test_untrusted_values(self):
        for bad in [dict(history=[[1,0,0],[1,1,2]]),dict(history=[[1,3,False]]),
                    dict(history=[[j+1,7,2] for j in range(513)]),dict(budget=3),dict(budget=True),
                    dict(receipts=[[1,-1,True]]),dict(receipts=[[1,2,0]]),dict(receipts=[[0,1,True]]*4),
                    dict(receipts=[[0,1<<64,True]]),dict(event=DOMAIN),dict(answer='eq')]:
            with self.assertRaises(Invalid):
                run(OPEN|bad)
        for extra in (dict(type='uint'),dict(context=True),dict(context=32),dict(left=[1,0]),
                      dict(left=[0,2**32]),dict(left=[0,3],same=True),dict(right=[False,0])):
            with self.assertRaises(Invalid):
                run(dict(op='open',event=DOMAIN|extra))

    def test_jsonl(self):
        raw = (b'{"op":"open","op":"bad"}\n{"op":"open","budget":NaN}\n'+
               b'x'*(a.LIMIT+1)+b'\n'+b'\xff\n'+a.canonical(OPEN)+b'\n')
        stream = BytesIO()
        self.assertEqual(a.process(BytesIO(raw),stream),1)
        states = [json.loads(x)['status'] for x in stream.getvalue().splitlines()]
        self.assertEqual(states,['invalid']*4+['need_test'])
        self.assertNotIn(b'block b',stream.getvalue())

    def test_replay(self):
        expected = (a.HERE/'demo.sha256').read_text().strip()
        raw = (a.HERE/'demo.jsonl').read_bytes()
        self.assertEqual(a.process(BytesIO(raw),BytesIO(),True,expected),0)
        self.assertEqual(a.process(BytesIO(raw),BytesIO(),True,'0'*64),1)
        self.assertEqual(a.process(BytesIO(raw.splitlines(keepends=True)[0]),BytesIO(),True,expected),1)


if __name__=='__main__':
    main()
