"""Exact cost envelopes on prior archived data. No training packages imported."""
from collections import Counter, defaultdict
import ctypes as C
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT/'PLAN.json').read_bytes())
SCALE = 1 << 57
TAPES = 200**3
ORIG = F(1, 1_000_000)
U64, U8 = C.c_uint64, C.c_ubyte
lib = C.CDLL(str(ROOT/'masses.so'))
lib.compute.argtypes = [C.POINTER(t) for t in (U64,U64,U64,U8,U8,U64)]
lib.compute.restype = None


def raw(name):
    data = (ROOT/name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PLAN['sources'][name]
    return json.loads(gzip.decompress(data))


def scaled(v):
    n = F(v)*SCALE
    assert n.denominator == 1 and 0 <= n < 2**63
    return n.numerator


def legal(i,j):
    a,b=abs(i//5-j//5),abs(i%5-j%5)
    return min(a,b)==0 and max(a,b) in (1,2)


EDGES=[(x,y) for x in range(25) for y in range(25) if legal(x,y)]


class Case:
    def __init__(self, tab):
        self.tab=tab
        self.inner=[F(r[2]) for r in tab]
        self.work=[r[0]+r[1] for r in tab]
        self.mse=[scaled(r[3]) for r in tab]
        self.breaks=set()
        for x,y in EDGES:
            if self.work[x] != self.work[y]:
                cross=(self.inner[y]-self.inner[x])/(self.work[x]-self.work[y])
                if cross>=0:self.breaks.add(cross)
        assert len(tab)==25 and max(self.work)<1_000_000
        # Max weighted terminal MSE+work fit safely within Wide and Count in C++.
        assert 2*TAPES*max(self.mse)<1<<128
        assert 2*TAPES*(5*max(self.work)+9)<1<<64
        exact = self.mask(ORIG)
        self.original_matches = exact == self.mask(None)

    def mask(self, price):
        values=([r[2]+1.e-6*self.work[k] for k,r in enumerate(self.tab)] if price is None
                else [v+price*w for v,w in zip(self.inner,self.work)])
        out=bytearray(625)
        for x,y in EDGES:out[x*25+y]=values[y]<values[x]
        return bytes(out)

    @lru_cache(maxsize=None)
    def backward(self,mask):
        m=(U64*25)(*self.mse)
        a=(U64*25)(*(r[0] for r in self.tab))
        f=(U64*25)(*(r[1] for r in self.tab))
        b=(U8*25)(*(r[4] for r in self.tab))
        p=(U8*625).from_buffer_copy(mask)
        res=(U64*(1700*3))()
        lib.compute(m,a,f,b,p,res)
        return tuple((res[i]+(res[i+1]<<64),res[i+2]) for i in range(0,len(res),3))


@lru_cache(maxsize=None)
def counts(editor, cell):
    ci,cj=divmod(cell,5)
    counts=Counter()
    for a,aa in enumerate((1+2*(editor//5),9-2*(editor//5))):
        for d,bb in enumerate((1+2*(editor%5),9-2*(editor%5)),1):
            coord=(ci,cj)[a]
            choices=[v for v in range(5) if abs(v-coord)==d]
            for v in (min(choices),max(choices)):
                counts[(ci*5+v) if a else (v*5+cj)]+=aa*bb
    assert sum(counts.values())==200
    return tuple(counts.items())


@lru_cache(maxsize=None)
def forward(case,mask,index):
    # Integer probability flow, disjoint stopped trajectories, no backward values.
    editor,rule=divmod(index,68)
    table=case.tab
    mass=Counter((x,table[x][4]) for x in PLAN['starts'])
    m=0;w=sum(table[x][0] for x in PLAN['starts'])*TAPES
    for depth in range(4):
        future=Counter(); multiplicity=200**(3-depth)
        for (x,last),n in mass.items():
            active=False
            if depth<3:
                if rule<4:active=depth<rule
                else:
                    w+=2*n*multiplicity
                    active=bool((rule-4)&(1<<(depth*2+last)))
            if not active:
                m+=n*multiplicity*case.mse[x]
                continue
            if depth==0:w+=n*multiplicity*table[x][1]
            w+=n*multiplicity
            for y,v in counts(editor,x):
                take=mask[25*x+y]
                future[(y if take else x,take)]+=n*v
                w+=n*v*(multiplicity//200)*(table[y][0]+table[y][1])
        mass=future
    return m,w


def hull(lines):
    # A smaller slope wins a tie, so switch to the new line precisely at its crossing.
    best={}
    for i,(m,w) in enumerate(lines):
        if w not in best or (m,i)<best[w]:best[w]=(m,i)
    stack=[]
    for w,(m,i) in sorted(best.items(),reverse=True):
        lo=None
        while stack:
            _,last=stack[-1]
            lm,lw=lines[last]
            lo=F(m-lm,(lw-w)*SCALE)
            if len(stack)==1 or lo>stack[-1][0]:break
            stack.pop()
        stack.append((lo if stack else None,i))
    return stack


def parse_id(idx):
    e,k=divmod(idx,68)
    return [e,'fixed',k] if k<4 else [e,'dynamic',k-4]


def bound(q):return None if q is None else str(q)


class Panel:
    def __init__(self,tables):
        self.cases=[Case(t) for _,t in tables]
        self.massden=TAPES*2*len(tables)
        self.cache={}
        self.verified=0

    def state(self,price):
        masks=tuple(c.mask(price) for c in self.cases)
        if masks not in self.cache:
            vals=[c.backward(mask) for c,mask in zip(self.cases,masks)]
            self.cache[masks]=tuple((sum(m for m,w in row),sum(w for m,w in row)) for row in zip(*vals))
        return masks,self.cache[masks]

    def certify(self,index,masks,lines):
        vals=[forward(c,k,index) for c,k in zip(self.cases,masks)]
        assert lines[index]==tuple(map(sum,zip(*vals)))
        self.verified+=1

    def line(self,lines,i):
        m,w=lines[i]
        return {'id':parse_id(i),'M':str(F(m,self.massden*SCALE)),'W':str(F(w,self.massden))}

    def point(self,p,inner):
        masks,lines=self.state(inner)
        data=lambda v:v[0]*p.denominator+v[1]*SCALE*p.numerator
        index=min(range(len(lines)),key=lambda i:(data(lines[i]),lines[i][1],i))
        self.certify(index,masks,lines)
        return dict(type='point',price=str(p),winner=self.line(lines,index),strict=data(lines[index])<data(lines[0]))

    def segment(self,lo,hi,inner):
        masks,lines=self.state(inner)
        stack=hull(lines);out=[]
        for k,(lb,i) in enumerate(stack):
            ub=stack[k+1][0] if k+1<len(stack) else None
            a=max(lo,lb) if lb is not None else lo
            b=min(hi,ub) if hi is not None and ub is not None else (hi if ub is None else ub)
            if b is not None and a>=b:continue
            m,w=lines[i]
            def score_num(mm,ww,p):return mm*p.denominator+ww*SCALE*p.numerator
            # Independent exact all-lines dominance certificates on BOTH endpoints.
            for mm,ww in lines:
                assert score_num(m,w,a)<=score_num(mm,ww,a)
                if b is None:assert w<=ww
                else:assert score_num(m,w,b)<=score_num(mm,ww,b)
            self.certify(i,masks,lines)
            middle=a+1 if b is None else (a+b)/2
            gain=score_num(m,w,middle)<score_num(*lines[0],middle)
            out.append(dict(type='open',lo=bound(a),hi=bound(b),winner=self.line(lines,i),strict=gain))
            if ub is not None and ub==b and b>lo and (hi is None or b<hi):out.append(self.point(b,inner))
        return out

    def run(self,old_matrix):
        masks,lines=self.state(None)
        assert all(c.original_matches for c in self.cases)
        # Outer-only threshold for any strict improvement. W>=W0 for every policy.
        m0,w0=lines[0]
        assert all(w>=w0 and (w!=w0 or m>=m0) for m,w in lines)
        ratios=[(F(m0-m,SCALE*(w-w0)),i) for i,(m,w) in enumerate(lines) if w>w0]
        top=max(ratios)[0]
        witnesses=[i for q,i in ratios if q==top]
        mismatch=None
        if old_matrix is not None:
            mismatch=max(abs(float(F(m,self.massden*SCALE)+ORIG*F(w,self.massden))-v) for (m,w),v in zip(lines,[x for row in old_matrix for x in row],strict=True))
            assert mismatch<1.e-12
        orig=self.point(ORIG,None)
        fixed=[self.point(F(0),None),*self.segment(F(0),None,None)]
        breaks=sorted({F(0)}|set.union(*(c.breaks for c in self.cases)))
        moving=[]
        for k,x in enumerate(breaks):
            y=breaks[k+1] if k+1<len(breaks) else None
            moving.append(self.point(x,x))
            moving+=self.segment(x,y,x+1 if y is None else (x+y)/2)
        assert self.point(ORIG,ORIG)==orig
        index=12*68+4+43
        self.certify(index,masks,lines)
        return dict(base=self.line(lines,0),first_rejection_original=self.line(lines,index),
                    original_tariff_optimum=orig,outer_only_break_even=str(top),break_even_tied_policy_count=len(witnesses),
                    example_break_even_policy=parse_id(min(witnesses)),original_calibration_max_error=mismatch,
                    n_cases=len(self.cases),edge_comparisons_at_original=len(EDGES)*len(self.cases),
                    rational_matching_original_inner=True,outer_only=fixed,joint=moving,
                    exact_inner_crossings=len(breaks)-int(all(F(0) not in c.breaks for c in self.cases)),
                    global_states_computed=len(self.cache),forward_winner_checks=self.verified)


if __name__=='__main__':
    start=time.monotonic();cpu=time.process_time()
    dev=raw('stop-development.json.gz');con=raw('stop-confirmation.json.gz')
    out={'calibration':Panel(dev['calibration_tables']).run(dev['calibration_score_matrix']),
         'previous_confirmation':Panel(con['tables']).run(None)}
    first=out['previous_confirmation']['first_rejection_original']
    prior=json.loads((ROOT/'origin_review.json').read_bytes())['expected']['first_rejection_gate']
    assert abs(float(F(first['M']))-prior['mse'])<1e-13
    assert abs(float(F(first['W']))-prior['dense_mac']-2*prior['state_reads']-prior['proposals'])<1e-8
    out['validation']={'independent_forward_unique_case_mask_policy':forward.cache_info().misses,
                       'all_policy_unique_case_mask_DP':Case.backward.cache_info().misses,
                       'model_calls':0,'fits':0,'new_tasks':0,'new_confirmation':False,
                       'wall_s':time.monotonic()-start,'cpu_s':time.process_time()-cpu}
    (ROOT/'RESULT.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(out['validation'],sort_keys=True))
