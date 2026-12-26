import json
from pathlib import Path
from secrets import token_bytes
from unittest import TestCase
import numpy as np

from . import Answers, LEARN_ANSWER, SCORE_ANSWER
from .replay import conflict,matching,OPT
from generation.data import project
from generation.suffix import keys


class Replay(TestCase):
    def test_thread_outcomes(self):
        self.assertEqual(conflict(),json.loads(Path(__file__).with_name("results.json").read_bytes())['concurrent'])

    def test_retraction(self):
        x,y = token_bytes(32),token_bytes(32)
        records = {x:['wxzéabc','world'],y:['abc','ç世界','abc']}
        live,clean = Answers(),Answers()
        def submit(h,id_):
            token = h.grant(id_,LEARN_ANSWER,approved=True,ttl_seconds=60)
            for word in records[id_]:
                h.observe(id_,token_bytes(32),lambda:word,learn=token,**OPT)
        submit(live,x)
        submit(live,y)
        submit(clean,y)
        for srcs in ((x,y),(y,)):
            if len(srcs)==1:
                self.assertEqual(live.withdraw(x),1)
            rows = [[(1,s.encode()) for r in srcs for s in records[r]]]
            a = np.unique(keys(project([rows[0][:1],rows[0][1:]])),return_counts=True)
            self.assertEqual(matching(live,a)['mass'],sum(1+len(b) for _,b in rows[0]))
        self.assertEqual(live._tables,clean._tables)
        def read(h):
            t = h.grant(y,SCORE_ANSWER,approved=True,ttl_seconds=60)
            return h.observe(y,token_bytes(32),lambda:'abcde',score=t,**OPT).bits_per_symbol
        self.assertEqual(read(live),read(clean))

    def test_results(self):
        summary = json.loads(Path(__file__).with_name('results.json').read_bytes())
        self.assertEqual(sum(d['answers'] for d in summary['domains'].values()),4176)
        self.assertEqual(sum(d['combined']['symbols'] for d in summary['domains'].values()),1752996)
        for d in summary['domains'].values():
            self.assertEqual(d['after'],dict(sources=0,markers=d['answers']))
            self.assertEqual(d['answers'],d['combined']['replies'])
            self.assertEqual(d['source0']['mass']+d['remaining']['mass'],d['source1']['mass'])
            for k,m in [('combined','source1'),('counterfactual','remaining')]:
                self.assertEqual(d[k]['symbols'],d[m]['mass'])
                self.assertLess(d[k]['max_error'],1e-10)
