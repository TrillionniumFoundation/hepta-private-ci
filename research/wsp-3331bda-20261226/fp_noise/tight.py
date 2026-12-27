"""Refine unresolved actions by signed rewards, combining units before taking extrema."""
from study import (np, N, g, meta, WORLD_SEED, HERE, digest, sha256, json, actor, BASE,
                   quotient, cells, population, solve, plan, direct_observe, box, certify)
from check import (Bound, S, exact, measurements, coefficients, poisson_weights,
                   ct, subprocess, contextmanager, tempfile)
from ranges import quantized, physical_witness, contains
import sys

assert digest(HERE/'study.json')=='aa81eaa2d5433545e5e5e536a92139df64454da9cff0a6b8a5b3a9f743ed1fd6'
assert digest(HERE/'witness.json')=='3e458226f248c6a1389a5e002219f6b610cbc377ad6b2ad9350588799ffafef0'
assert digest(HERE/'TIGHT.md')=='79f8d861145dce11d40bd48b16260ac2d04616c4a9cc2b18ad9ab32d779da341'


@contextmanager
def compiled(trap=False):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        path=tmp+'/tight.so'
        subprocess.run(['g++','-O3','-std=c++20','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        '-ftrapv' if trap else '-fno-strict-overflow',str(HERE/'tight.cpp'),'-o',path],
                        check=True)
        lib=ct.CDLL(path)
        arr=np.ctypeslib.ndpointer(dtype='i8',flags='C_CONTIGUOUS')
        lib.kernels.argtypes=[arr]*3
        lib.kernels.restype=None
        lib.policy.argtypes=[arr]*10
        lib.policy.restype=ct.c_int
        lib.refined.argtypes=[arr]*12+[ct.c_int]
        lib.refined.restype=ct.c_int
        lib.enclose_tanh.argtypes=[arr,arr,ct.c_int]
        lib.enclose_tanh.restype=None
        yield lib


def winner(a,legal):
    if a is None:
        return None
    ids=np.flatnonzero(legal)
    j=int(ids[np.argmax(a[ids,0])])
    if all(i==j or int(a[j,0])>=int(a[i,1])+int(i<j) for i in ids):
        return j
    return None


class Sharper(Bound):
    def __init__(self,lib,outer,candidate,sharp=True):
        super().__init__(lib,outer,candidate,g.CTX)
        self.coef=coefficients(outer)
        self.sharp=sharp
        self.passes=[0,0]
        for k,limit in ((0,18),(2,8)):
            assert (np.max(abs(self.params[k]),axis=-1).sum(1)<limit*S).all()
        for k in (1,3):
            assert (abs(self.params[k])<S).all()

    def improve(self,p,s,deep):
        mass,bank,pub=self.actor.represent(p,s)
        shift=np.rint(S*(self.actor.network['w1'][:,43:]@np.r_[mass,bank])).astype('i8')
        assert abs(shift).max()<20*S and pub.shape==(43,)
        ix=[(.25,.5,.75,1.5).index(t)*3+1+d
            for t,d in zip(p['duration'],p['drive'],strict=True)]
        assert len(ix)==6 and min(ix)>=0 and max(ix)<=11
        schedule=np.array(ix+[s['tick'],int(p['prior_distance']*16)],dtype='i8')
        assert schedule[7] in (2,6,12) and 0<=s['tick']<=6
        rec=measurements(s,self.confusion)
        out=np.empty((6,2),dtype='i8')
        ok=self.lib.refined(self.tables,*self.params,schedule,exact(pub),rec,shift,out,
                            self.coef,poisson_weights(),int(deep))
        self.passes[int(deep)]+=1
        if ok:
            assert (out[:,0]<=out[:,1]).all()
            return out
        return None

    def choose(self,p,s):
        prior=self.enclose(p,s)
        legal=g.CTX.legal(p,s)
        a=winner(prior,legal)
        if a is not None:
            return a
        for deep in range(2 if self.sharp else 1):
            new=self.improve(p,s,deep)
            if new is None:
                continue
            if prior is not None:
                new[:,0]=np.maximum(prior[:,0],new[:,0])
                new[:,1]=np.minimum(prior[:,1],new[:,1])
                assert (new[:,0]<=new[:,1]).all()
            prior=new
            a=winner(prior,legal)
            if a is not None:
                return a
        return None


def trials(lib,cases,name,cell,original,prior):
    x=solve(cell.mean(1))
    assert physical_witness(x) and contains(cell,direct_observe(x))
    owner=actor(x)
    verifier=Sharper(lib,box(cell),owner,name not in ('b8','b10','n16','n20'))
    accepted=int(prior.get('accepted_bits','0'),16)
    roots=int(prior.get('root_bits','0'),16)
    for i,p in enumerate(cases):
        if (accepted>>i)&1:
            continue
        tree=plan(p,owner)
        root,full=certify(verifier,p,tree)
        if root:
            assert tree[next(iter(tree))]==original[i][next(iter(original[i]))]
            roots|=1<<i
        if full:
            assert tree==original[i]
            accepted|=1<<i
    return dict(root_count=roots.bit_count(),full_count=accepted.bit_count(),root_bits=hex(roots),
                full_bits=hex(accepted),coarse=verifier.checks,passes=verifier.passes)


def run():
    previous=json.loads((HERE/'study.json').read_bytes())
    witnesses=json.loads((HERE/'witness.json').read_bytes())['results']
    cases=population(N)
    original=[plan(p,g.BASE) for p in cases]
    readings=direct_observe(quotient(BASE['core']['raw']))
    levels={name:c for name,c,_ in cells(readings) if previous['cells'][name]['full_accept']!=N}
    levels.update({'b'+str(k):quantized(readings,k) for k in (11,13,15,17)})
    result={}
    with compiled() as lib:
        for name,cell in levels.items():
            row=trials(lib,cases,name,cell,original,previous['cells'].get(name,{}))
            if name in witnesses:
                assert not int(row['full_bits'],16)&int(witnesses[name]['full_bits'],16)
                assert not int(row['root_bits'],16)&int(witnesses[name]['root_bits'],16)
            result[name]=row
            print(name,row['root_count'],row['full_count'],row['passes'],file=sys.stderr,flush=True)
    return dict(**meta('tight.cpp','tight.py','TIGHT.md','study.json','witness.json'),worlds=N,
                seed=WORLD_SEED,results=result)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
