"""Synthetic tests of observer invariants only. Does not load Torch or the training program."""
from pathlib import Path
import base64
import hashlib
import itertools
import json
import random
import runpy
import struct
import unittest
import zlib
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
r=runpy.run_path(str(HERE/"run442.py"))
E=list(itertools.accumulate(n-64 for n in r["SIZES"][:8]))
D={j:bytes((31*i+7*j)%256 for i in range(n)) for j,n in enumerate(r['SIZES'],1)}

def rows(place):
    x=[D[c][p:p+n] for c,p,n in place]
    y=[D[c][p+1:p+n+1] for c,p,n in place]
    return x,y

class Vector(list):
    def tolist(self):
        return list(self)

class Loss:
    def __init__(self,n,m):
        self.n=n
        self.m=m
    def sum(self):
        return self.n*self.m*2.0
    def mean(self,dim):
        return Vector([2.0]*self.n)

class Fixed:
    n=0
    mode=0
    def integers(self,bound,size):
        self.n+=1
        self.mode^=1
        self.value=([0]+E[:-1]) if self.mode else [x-1 for x in E]
        return self.value

def fixture():
    api=SimpleNamespace()
    def sample(data,ids,rng,batch,length):
        pos=rng.integers(103557,size=8)
        loc=[]
        for v in pos:
            for i,n in enumerate(r['SIZES'],1):
                if v<n-64:
                    loc.append((i,v,64))
                    break
                v-=n-64
        return rows(loc)
    def evaluation(model,data,ids,batch,length,beta):
        full,tails=[],[]
        for k in ids:
            n=r["SIZES"][k-1]-1
            for t in range(n//64):
                full.append((k,64*t,64))
            tails.append([(k,n-n%64,n%64)])
        seq=[full[j:j+8]for j in range(0,len(full),8)]+tails
        n=sum(r["SIZES"][k-1]-1 for k in ids)
        values=[api.token_losses(None,*rows(b)).sum() for b in seq]
        return dict(nll_nats_per_byte=sum(values)/n,target_bytes=n,chunks=len(full)+len(tails))
    api.sample_batch=sample
    api.evaluate=evaluation
    api.token_losses=lambda model,x,y:Loss(len(x),len(x[0]))
    return api

class Positive(unittest.TestCase):
    def test_unchanged_source_inventory(self):
        records=json.loads((HERE/"source442.json").read_bytes())
        self.assertEqual({v['name']:(v['bytes'],v['sha256']) for v in records},r['PINS'])
        self.assertEqual(sum(n for n,s in r['PINS'].values()),55046)

    def test_complete_address_path(self):
        m=fixture()
        refs=vars(m).copy()
        stream=Fixed()
        with r["Tap"](m,D) as tap:
            for step in range(401):
                if step:
                    x,y=m.sample_batch(D,range(1,9),stream,8,64)
                    m.token_losses(None,x,y)
                if step%100==0:
                    m.evaluate(None,D,[9,10],8,64,2.)
            m.evaluate(None,D,[11,12],8,64,2.)
        out=tap.result()
        self.assertEqual(vars(m),refs)
        self.assertEqual(stream.n,400)
        self.assertEqual(out['windows']['n'],3200)
        self.assertEqual(out['windows']['distinct'],16)
        self.assertEqual(out['windows']['exposure'][200],16*64)
        self.assertEqual(out['validation'],[[x,26149,410,2.] for x in range(0,401,100)])
        self.assertEqual(out['test'],[400,23638,370,2.])
        self.assertEqual(out['test_means'],[2.]*370)
        self.assertEqual(out['test_groups'],[1024.]*46+[66.,106.])
        self.assertFalse(out['windows']['same_stream'])

    def test_two_short_tails(self):
        # Independent round-trip test on a constant fake score, no receipt emitted.
        checker=runpy.run_path(str(HERE/"verify442.py"))
        source=checker["pinned"]("reference442.json",checker["REFERENCE"])
        q=dict(test_means=[2.]*370,test_groups=[1024.]*46+[66.,106.],test=[400,23638,370,2.],test_risk=2.)
        x=checker["compare_test"](q,source["historical"],source["chapter_bytes"])
        self.assertEqual(x["chapter_nll_from_rounded_means"],[2.,2.])
        self.assertEqual(x["nll_from_rounded_means_minus_batch_nll"],0.)
        self.assertEqual(x["tail_targets"],[33,53])

    def test_shape_and_encoding(self):
        # Use varying scalar values, not the low-entropy synthetic loss above.
        g=random.Random(442)
        block=dict(groups=[100*g.random() for _ in range(48)],chunks=[2*g.random() for _ in range(370)],
                   extra=[hashlib.sha256(struct.pack(">I",n)).hexdigest() for n in range(30)])
        packet=r['packed'](block)
        self.assertLess(len(packet),16000)
        self.assertEqual(json.loads(zlib.decompress(base64.b64decode(packet))),block)

    def test_synthetic_variable_draws(self):
        stream=random.Random(442)
        fixed=Fixed()
        sampler=r["Windows"]()
        sampler.random=fixed
        values=[]
        for i in range(400):
            draw=[stream.randrange(103557) for _ in range(8)]
            fixed.integers=lambda upper,size:draw
            self.assertIs(sampler.integers(103557,size=8),draw)
            values.extend(draw)
        record=sampler.record()
        self.assertEqual(record['starts'],hashlib.sha256(struct.pack(">3200I",*values)).hexdigest())
        self.assertEqual(sum(i*v for i,v in enumerate(record['exposure'])),204800)
        self.assertEqual(sum(record['exposure']),104061)

if __name__=="__main__":
    unittest.main()
