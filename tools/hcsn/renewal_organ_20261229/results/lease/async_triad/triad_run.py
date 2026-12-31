"""An exact ternary extension for a nonempty-first-pulse contract."""
import os,sys,tempfile,json,itertools
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from triad_hia import build,projection,bits,need,WEIGHTS
from async_limit import ab,real
from async_run import capture
from async_bound import certify
from patch_limit import barriers

def extract(old,tmp,m):
    class Tape(type(old)):
        def step(self,b,a,c):
            if self.phase==0:
                data=(bits(c['da'][61]),bits(c['ra'][61]))
                if self.record:self.c61[self.expected]=data
                need(data==self.c61[self.expected],'runtime row 61')
            return super().step(b,a,c)
    h=Tape(tmp);h.record=True;h.c61=[None]*3
    h.collect=h.capture=False;h.fixed=old.fixed;h.rows=old.rows
    for i in (0,1,None):h.pulse(m,None,i,1.)
    h.record=False
    return h

def proof(h,L):
    calls=0
    def f(v,c):
        nonlocal calls
        d,r=h.c61[int(c)]
        z=h.ready(v,d,r);calls+=1
        need(z==bits(float(F(float(F(real(v))*F(real(d))))+F(real(r)))),'dyadic parity')
        return z
    def run(s):
        x=bits(.5)
        for c in s:x=f(x,c)
        return x
    need(f(L,'2')==L and f(L+1,'2')>L,'stationary boundary')
    need(all(f(bits(.5),k)>=bits(.5)for k in range(3)),'lower invariant')
    need(run('0')<L,'lone event')
    # Any seven-symbol suffix ending on the second of two effective ones.
    tails=[''.join(p)+'1'for p in itertools.product('012',repeat=6)
           if ''.join(p).rstrip('2').endswith('1') or set(p)=={'2'}]
    least=min(map(run,tails))
    need(least>L,'late terminal 11')
    small=[''.join(p)+'1'for n in range(1,6)for p in itertools.product('012',repeat=n)
           if p[0]!='2' and ''.join(p).rstrip('2').endswith('1')]
    cases=[s for s in small if run(s)<=L]
    need((len(tails),len(small),len(cases))==(365,121,30),'grammar')
    return cases,dict(fence=real(L).hex(),suffixes=len(tails),minimum_end=real(least).hex(),
      early=len(small),early_exceptions=cases,scalar_HIA_calls=calls)
def get_series(m,h,w):
    s=m.initial()
    for c in w:
        s=h.pulse(m,s,None if c=='2'else int(c),1.5)[1]
    yield s
    for k in range(750):
        p=s;s=h.pulse(m,s,None,1.5)[1]
        yield s
        if ab(p)==ab(s):return
    raise ArithmeticError('A/B not stationary')
def check(m,h,tmp):
    bank=[m.initial(),*get_series(m,h,'0')]
    L=bits(bank[-1].ready[0,61])
    need(all(bits(s.ready[0,61])<=L for s in bank),'zero band')
    weights=dict(boundary=L,projection=sorted(set(map(projection,bank))))
    need(sum(WEIGHTS)*2**53<2**63,'accumulator')
    out=dict(weights=weights,zero_points=len(bank))
    private,out['envelope']=proof(h,L)
    read,out['triread']=build(weights,tmp,False)
    step,out['triadvance']=build(weights,tmp,True)
    need(all(read(s,3)==0 for s in bank),'zero ray')
    lengths=[]
    for w in private:
        r=0
        for state in get_series(m,h,w):
            need(read(state,3)==3 and projection(state) not in weights['projection'],'two ones')
            r+=1
        lengths.append(r)
    out['early_lengths']=lengths
    out['early_checks']=sum(lengths)
    out['classifier']=certify(h.rows)['classifier']
    out['barrier_63']=barriers(h)
    count=[0,0,0]
    def node(s,r,value,depth):
        for k in ((0,1) if depth==0 else(0,1,None)):
            t=h.pulse(m,s,k,.5+depth/8.)[1]
            v,answer=step(s,r,t)
            y=value if k is None else 2*(value%2)+k
            need(answer==read(t,v)==y and 1<=v<=3,'decision parity')
            count[v-1]+=1
            if depth<6:node(t,v,y,depth+1)
    node(bank[0],3,0,0)
    out['short_final_codes']=count
    # A leading idle violates the domain. The condition is material.
    u=bank[0];r=3
    answers=[]
    for c in [None,0]:
        v=h.pulse(m,u,c,1.5)[1]
        r,y=step(u,r,v)
        answers.append([y,read(v,r)])
        u=v
    need(answers[0][1]!=0 or answers[1][1]!=0,'out-of-domain')
    out['leading_idle_advance_and_query']=answers
    return out

def run(src,deps,lease,loop,slot):
    sys.path.insert(0,str(Path(slot).resolve()))
    from slot_trace import bootstrap
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h0,identity=bootstrap(src,deps,lease,loop,tmp)
        h1=capture(m,h0,tmp)
        h=extract(h1,tmp,m)
        report=check(m,h,tmp)
        report.update(protocol='hepta-ternary-triad-v1',identity=identity,V2=m.identity,
          files={n:sha256((HERE/n).read_bytes()).hexdigest()for n in ('triad_run.py','triad_hia.py')},
          A61=[[real(y).hex()for y in row]for row in h.c61],
          full_v8_scalars=h0.calls+h1.calls+h.calls,
          full_v8_ticks=(h0.calls+h1.calls+h.calls)//376)
    return report
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),ensure_ascii=False,indent=2))
