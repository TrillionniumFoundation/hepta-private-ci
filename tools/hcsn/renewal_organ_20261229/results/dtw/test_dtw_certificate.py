"""Pure synthetic finite tests. Optional local kernel comparison --basis PATH."""
from pathlib import Path
from tempfile import TemporaryDirectory
from random import Random
from fractions import Fraction as F
from hashlib import sha256
import ctypes as ct
import json
import sys
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
import dtw_certificate as d

PINS={
    'ctx598_native.py':'94348d0309c8e76d342d2402a5f4ba2967e47f735e048fde5e7bbc7f13f0cfb4',
    'film_context.c':'a598e6f528d358062bf981e16f83d0c17990578015e0ca14879f1db922c088e2',
    'film_context.py':'58870fa5320971eec035347931ba0ce039e5effc7d3cce0af175d1c45cccc15f',
    'film_ear.py':'4a2a41c154de5ad10d13e15892f52966b4f2eda1dfd2d0d1387ebfbdb1646faa',
    'film_enroll.py':'e0571ba0cdf2931935b578453a1230c50d688a5fa917b2931907f0dfa95549eb',
    'film_guard598.py':'1f9ab5788d8b67c3f0369e215f71e981dd7ee02ce124eb0bddcc5aac6b26cb65',
    'film_pseudowrite.py':'e6109314d94f1145c185baa740a45c0911aa0b21992ccd7d3c81b9343415b6ff',
    'film_seek.py':'a18ca3f740b303ab9cef8c11e7d642833bd8943e73eb567e88927760ca8dd2a8',
    'film_span_guard.py':'5a3b30572914104c4b1c0db268a43f3aef75d1a4069f216f0e2d2598e6a77656'}


def check(x):
    if not x:
        raise ArithmeticError('inconsistent synthetic result')


class Oracle:
    def __init__(self,path):
        self.calls = 0
        self.lib = None
        if path is None:
            return
        for name,pin in PINS.items():
            check(sha256((path/name).read_bytes()).hexdigest()==pin)
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            out = Path(tmp)/'dtw.so'
            subprocess.run(['gcc','-O3','-ffp-contract=off','-fopenmp','-shared',
                            '-fPIC','-std=c11',str(path/'film_context.c'),
                            '-o',str(out)],check=True)
            self.lib = ct.CDLL(str(out))
        self.call = self.lib.compare
        self.call.argtypes = [ct.c_void_p]*4+[ct.c_int]*2+[ct.c_float,ct.c_int,ct.c_void_p]
        self.call.restype = None

    def validate(self,x,y,v):
        self.calls += 1
        if self.lib is None:
            return
        def arrays(parts):
            a,b = map(len,parts)
            data = [float(t) for seq in parts for row in seq for t in row] or [0.0]*20
            return ((ct.c_float*len(data))(*data),(ct.c_int32*4)(0,a,a,a+b))
        a,i = arrays(x)
        b,j = arrays(y)
        r = ct.c_float()
        self.call(a,i,b,j,1,1,.14,1,ct.byref(r))
        n,m = r.value.as_integer_ratio()
        check(n*d.U == v*m)


def row(a,b=0):
    return (a,b)+(0,)*18


def quantize(pair):
    return tuple(tuple(d.encode(r) for r in y) for y in pair)


def dequantize(pair):
    return tuple(tuple(tuple(d._decode(z)[1]/d.U for z in r) for r in y) for y in pair)


def frame_norm(rows):
    return max((sum(d._f(x)**2 for x in r) for ys in rows for r in ys), default=0)


def all_codes():
    peak=0
    for q in range(-d.D,d.D+1):
        a,z,b=d._decode(q)
        for v in (a,z,b):
            check(d._rn(v)==v and d._even(max(-d.U,min(d.U,v))*d.D,d.U)==q)
        check(2*abs(a*d.D-d.U*q)<=d.U and 2*abs(b*d.D-d.U*q)<=d.U)
        peak=max(peak,z-a,b-z)
    eps=F(1,65534)+F(1,1<<25)
    check(F(peak,d.U)<=eps)
    check(d.encode(row(.5,-.5))[:2]==(16384,-16384))
    check(d._rn(1,2)==0 and d._rn(3,2)==2 and d._rn(-3,2)==-2)
    return dict(codes=65535,max_exact_coordinate_error=str(F(peak,d.U)),simple=str(eps))


def path_cost(query,reference,path):
    acc=0
    last=(-1,-1)
    for i,j in path:
        if last[0]==i or last[1]==j:
            acc=d._rn(acc+d.GAP)
        acc=d._rn(acc+d._cost(query[i],reference[j]))
        last=i,j
    return d._ticks(d._rn(2*acc,len(query)+len(reference)))


def reversals(oracle):
    eq = d.run_example()
    x=((row(.67,.67001),),())
    y=[((row(.5000153,0),),()),((row(0,.500002),),())]
    a=[d.reference_cost(x,v) for v in y]
    b=[d.context_box(x,quantize(v)) for v in y]
    check(a[0]<a[1] and b[0][1]>b[1][1])
    for v in y:
        for z in (v,dequantize(quantize(v))):
            oracle.validate(x,z,d._context(x,z,False)[0])
    records=[(0,j,0,0,z) for j,z in enumerate(b)]
    check(not d.stable_choice(records)['certified'])
    check(d.stable_choice(records,{(0,j):'shared' for j in (0,1)})['certified'])
    # The original winning path has zero change under quantization.
    # A different path becomes strictly better.
    E=d._decode(31129)[1]/d.U
    H=d._decode(16384)[1]/d.U
    u=([row(.95),row(0,.95002)],[])
    v=([row(E),row(H,.500002),row(0,E)],[])
    w=dequantize(quantize(v))
    judge=[]
    qf=[d._frame(r,False) for r in u[0]]
    for z in (v,w):
        oracle.validate(u,z,d._context(u,z,False)[0])
        key=[d._frame(r,False) for r in z[0]]
        _,path=d._path(qf,key,None,True)
        judge.append((path,d.reference_cost(u,z),key))
    old,c0,_=judge[0]
    new,c1,k=judge[1]
    fixed=path_cost(qf,k,old)
    check(old!=new and c0==fixed and c1<c0)
    # Strict and weak comparisons differ by one Q32 tick across rows.
    base=[(1,0,2,0,(8,8,8)),(0,1,0,0,(10,11,12)),(1,1,2,0,(8,9,10))]
    r=d.stable_choice(base)
    check(not r['certified'] and r['independent_patches']==[((0,1),1)])
    patched=[base[0],(0,1,0,1,(10,11,12)),base[2]]
    check(d.stable_choice(patched)['certified'])
    return dict(collapsed=eq,strict=dict(old=a,boxes=b),
                switched=dict(old=old,new=new,original_score=c0,
                    fixed_path_after=fixed,new_score=c1,box=d.context_box(u,quantize(v))),
                tie_guard=r)


def reassociate():
    # All three values below arise from actual one-frame coded keys.
    src=((row(.93),),())
    rng=Random(75312)
    for _ in range(1000):
        codes=[rng.randint(-d.D,d.D) for i in range(3)]
        r,v,t=[d._context(src,((row(q),),()),True)[1] for q in codes]
        a,b=d._ticks(d._mix(r,v,t)),d._ticks(d._mix(r,t,v))
        if a!=b:
            return dict(raw_renewal_theta=codes,as_frozen=a,swapped=b)
    raise ArithmeticError('no order witness')


def random_pair(rng,lengths):
    def frame():
        raw=[rng.randint(-1024,1024)/1024 for _ in range(20)]
        norm=sum(v*v for v in raw)**.5
        return tuple(d._f(.96*v/norm)/d.U for v in raw)
    return tuple(tuple(frame() for _ in range(n)) for n in lengths)


def jitter(rng,pair,multiplier=1):
    return tuple(tuple(tuple(d._f(v+multiplier*rng.randint(-100,100)/10_000_000)/d.U for v in frame)
                       for frame in side) for side in pair)


def comparisons(oracle):
    rng=Random(43822)
    results={}
    nchecks=0
    for regime in ('separate','near','middle','wide'):
        totals=dict(queries=0,changes=0,certified=0,coarse=0,universal=0,fast=0,geo=0,
                    unsound=0,max_observed_ticks=0,max_box_span=0)
        for i in range(64):
            shx=(rng.randrange(5),rng.randrange(5))
            shy=(rng.randrange(5),rng.randrange(5))
            x=[random_pair(rng,shx) for _ in range(3)]
            base=[random_pair(rng,shy) for _ in range(3)]
            refs=[base]
            for _ in range(3):
                if regime!='separate':
                    refs.append([jitter(rng,y,dict(near=1,middle=20,wide=100)[regime]) for y in base])
                else:
                    refs.append([random_pair(rng,shy) for _ in range(3)])
            exact,cheap,worst,fast,geo=[],[],[],[],[]
            original=[]
            lengths=(shx[0],shy[0],shx[1],shy[1])
            for j,ys in enumerate(refs):
                old,boxes=[],[]
                for q,z in zip(x,ys):
                    check(max(frame_norm(q),frame_norm(z))<=d.U**2)
                    c=quantize(z)
                    a=d._context(q,z,False)[0]
                    b=d._context(q,c,True)
                    check(b[0]<=a<=b[2] and b[0]<=b[1]<=b[2])
                    oracle.validate(q,z,a)
                    oracle.validate(q,dequantize(c),b[1])
                    old.append(a);boxes.append(b)
                a=d._ticks(d._mix(*old))
                b=tuple(d._ticks(d._mix(*z)) for z in zip(*boxes))
                c=d.coarse_box(b[1],lengths,unit_verified=True)
                w=d.coarse_radius(lengths,unit_verified=True)
                v=(max(0,b[1]-w),b[1],b[1]+w)
                f=d.fast_box(b[1],max(1,sum(lengths)),unit_verified=True)
                A,B,shift,cap=d.geometry_parameters(lengths,unit_verified=True)
                r=min(cap,A+((B*b[1])>>shift))
                gi=(max(0,b[1]-r),b[1],b[1]+r)
                for box in (b,c,v,f,gi,d.fast_box(b[1],unit_verified=True),d.coarse_box(b[1],lengths)):
                    check(box[0]<=a<=box[2] and box[0]<=box[1]<=box[2])
                check(abs(a-b[1])<=d.global_radius(unit_verified=True))
                nchecks+=1
                original.append(a)
                exact.append((0,j,0,0,b))
                cheap.append((0,j,0,0,c))
                worst.append((0,j,0,0,v))
                fast.append((0,j,0,0,f))
                geo.append((0,j,0,0,gi))
                totals['max_observed_ticks']=max(totals['max_observed_ticks'],abs(a-b[1]))
                totals['max_box_span']=max(totals['max_box_span'],b[2]-b[0])
            winner=min(range(4),key=original.__getitem__)
            results_row=d.stable_choice(exact)
            changed=int(winner!=results_row['nominal'][1])
            totals['queries']+=1
            totals['changes']+=changed
            for key,records in (('certified',exact),('coarse',cheap),('universal',worst),('fast',fast),('geo',geo)):
                ok=d.stable_choice(records)['certified']
                totals[key]+=ok
                totals['unsound']+=int(ok and changed)
            check(totals['unsound']==0)
        results[regime]=totals
    return dict(seed=43822,comparisons=nchecks,results=results)


def control(oracle):
    trials=0
    for n,m in ((0,0),(0,3),(4,0),(1,1),(1,3),(4,7)):
        for a,b in ((0.,0.),(1.,-1.),(1.,1.),(2.**-149,2.**-126),(.5,-.5)):
            p=([row(a)]*n,[])
            q=([row(b)]*m,[])
            z=quantize(q)
            v=d._context(p,q,False)[0]
            bounds=d._context(p,z,True)
            check(bounds[0]<=v<=bounds[2])
            oracle.validate(p,q,v)
            oracle.validate(p,dequantize(z),bounds[1])
            trials+=1
    failures=[
        lambda:d.encode(row(1.00008)),
        lambda:d.context_box(([row(.5)],[]),([row(32768)],[])),
        lambda:d.context_box(([row(.5)],[]),([row(-32768)],[])),
        lambda:d.context_box(([row(.5)],[]),([row(.01)],[])),
        lambda:d.context_box(([row(float('nan'))],[]),([row(2)],[])),
        lambda:d.coarse_box(3,(1,-1,0,0)),
        lambda:d.stable_choice([]),
        lambda:d.stable_choice([(0,0,0,0,(2,1,3))]),
        lambda:d.stable_choice([(0,0,0,0,(1,2,3))]*2),
        lambda:d.stable_choice([(0,0,d.OMIT,0,(1,2,3))])]
    for attempt in failures:
        try:
            attempt()
        except ValueError:
            continue
        raise ArithmeticError('invalid input accepted')
    return dict(extreme=trials,rejections=len(failures))


def staircase():
    query=([row(.95)],[])
    out=[]
    for gap in range(1,10):
        keys=[([row(q)],[]) for q in (16000,16000+gap)]
        bounds=[d.context_box(query,z) for z in keys]
        methods=dict(dp=bounds,
                     coarse=[d.coarse_box(c[1],(1,1,0,0),unit_verified=True) for c in bounds],
                     fast=[d.fast_box(c[1],2,unit_verified=True) for c in bounds],
                     flat=[d.fast_box(c[1],unit_verified=True) for c in bounds])
        ans={m:d.stable_choice([(0,k,0,0,v) for k,v in enumerate(items)])['certified']
             for m,items in methods.items()}
        out.append(dict(distance_in_codes=gap,**ans))
    return out


def main():
    check(len(sys.argv)==1 or (len(sys.argv)==3 and sys.argv[1]=='--basis'))
    oracle=Oracle(None if len(sys.argv)==1 else Path(sys.argv[2]))
    result=dict(synthetic_only=True,sources=PINS,codes=all_codes(),
                counterexamples=reversals(oracle),addition_order=reassociate(),
                controls=control(oracle),multi=comparisons(oracle),staircase=staircase(),
                source_comparisons_when_basis_supplied=oracle.calls)
    result['limits']={}
    for flag in (True,False):
        result['limits']['unit' if flag else 'coordinates']=dict(
            global_4096_ticks=d.global_radius(unit_verified=flag),
            global_8192_ticks=d.global_radius(8192,unit_verified=flag),
            affine_4096=d.fast_parameters(unit_verified=flag),
            panels=[dict(geometry=l,absolute=d.coarse_radius(l,unit_verified=flag),
                         affine=d.fast_parameters(sum(l),unit_verified=flag),
                         geometry_affine=d.geometry_parameters(l,unit_verified=flag),
                         observed_eighth=d.coarse_box(d.S//8,l,unit_verified=flag))
                    for l in ((1,1,0,0),(100,130,20,5),(2048,2048,0,0))])
    print(json.dumps(result,sort_keys=True,indent=1))


if __name__=='__main__':
    main()
