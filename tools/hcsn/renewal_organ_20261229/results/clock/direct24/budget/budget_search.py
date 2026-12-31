"""Budget reachability across ALL 4-pair targets on fixed R2 TRAIN rows only."""
from fractions import Fraction as F
import hashlib, gzip, json, io, sys, types, itertools, math
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

HERE=Path(__file__).resolve().parent
def require(ok,reason):
    if not ok: raise ValueError(reason)
LOCK={"guard.py":"659271be82a7ffb67e86a9c332b2a18900e68e75233b1192e484e3db4cc82563","lp.py":"cbd7846103b65d5b4708de1fc4caeb870f5c5e4af2dfb8d29451fa4c8cf74d0e","reachability.py":"65577c435df183f2c4cc1339ccf059066a62dae419c9333a33c65e1a412f968f","linear_feasibility.py":"8130ce5686efa0442a7172d28512a5b9e6adf5ffd04d8636025738281228089e"}
def checked(p,h):
    b=p.read_bytes()
    require(hashlib.sha256(b).hexdigest()==h,p.name)
    return b
for k,h in LOCK.items():checked(HERE/k,h)
p=types.ModuleType('frozen_r3')
p.__path__=[str(HERE)]
sys.modules['frozen_r3']=p
from frozen_r3.guard import score,materialize,certify
from frozen_r3.lp import SOLVER_OPTIONS
from frozen_r3.reachability import exact_dual_bound
from frozen_r3.linear_feasibility import verify_linear_infeasibility
TRAIN='4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea'
FIELDS='4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06'

class System:
    def __init__(self,path,rep):
        raw=checked(path/'TRAIN_EPISODES.jsonl.gz',TRAIN)
        rows=[json.loads(line) for line in gzip.decompress(raw).splitlines()]
        require(len(rows)==384 and all(r['split']=='train' for r in rows),'TRAIN')
        with np.load(io.BytesIO(checked(path/'FIELDS.npz',FIELDS)),allow_pickle=False)as src:
            prior=src[rep+'_prior']
        self.h=h=np.array([r['features'][rep]for r in rows],dtype='<f8')
        self.prior=prior
        self.w=prior[1].astype(float)-prior[0].astype(float)
        self.y=y=np.array([r['label']for r in rows])
        self.st=st=np.array([r['kind']=='static'for r in rows])
        s=score(prior,h)
        self.old=old=np.where(s>0,1,-1)
        self.protected=prot=~st|(old==y)
        seeds=np.array([r['seed']for r in rows])
        self.pairs=pairs=sorted(set(map(int,seeds[~prot])))
        require((len(pairs),int(prot.sum()),int(st.sum()))==(19,346,128),'pair frame')
        self.ids={}
        for k in pairs:
            ix=np.flatnonzero(~prot&(seeds==k))
            require(len(ix)==2 and {rows[i]['mirror']for i in ix}=={-1,1},'pair')
            self.ids[k]=tuple(map(int,ix))
        self.sign=np.where(prot,old,y)
        self.raw=h*self.sign[:,None]
        self.mu=np.where(prot,np.maximum(.05*abs(s),1e-4),1.e-4)
        self.r=np.sqrt(np.maximum(np.mean(h*h,axis=0),1e-12))
        self.beta=self.r*self.w
        self.x=self.raw/self.r
    def active(self,keys):
        mask=self.protected.copy()
        for k in keys: mask[list(self.ids[k])]=True
        return np.flatnonzero(mask)
    def solve(self,ix,factor):
        a=self.x[ix]
        return linprog(np.ones(48),A_ub=np.c_[-a,a], b_ub=a@self.beta-factor*self.mu[ix],
            bounds=(0,None),method='highs-ds',options=SOLVER_OPTIONS)
    def check(self,ix,field):
        return certify(field,self.prior,self.h[ix],self.sign[ix],self.mu[ix],self.r,4.)
    def proof(self,ix,m):
        # Sparse subset of nonnegative multipliers. Zero multipliers need no rows.
        require(len(ix)>0 and np.isfinite(m).all()and min(m)>0,'support')
        a=self.raw[ix];b=self.mu[ix]
        dual=exact_dual_bound(a,b,self.prior,self.r,m)
        bound=F(dual['lower_bound_exact'])
        if bound<=4:return None
        factor=F(dual['normalization_exact'])
        lam=[F(float(z))/factor for z in m]
        u=[sum(l*F(float(q)) for l,q in zip(lam,col))for col in a.T]
        plus=[(F(float(s))+v)/2 for s,v in zip(self.r,u)]
        minus=[(F(float(s))-v)/2 for s,v in zip(self.r,u)]
        # Variables w,v. Append -w+v >= -w0, w+v >= w0, -r.v >= -4.
        I=np.eye(24)
        B=np.block([[a,np.zeros_like(a)],[-I,I],[I,I],[np.zeros((1,24)),-self.r[None]]])
        rhs=np.r_[b,-self.w,self.w,-4.]
        check=verify_linear_infeasibility(B,rhs,lam+plus+minus+[1])
        z=check['weighted_rhs']
        require(check['verified'] and F(int(z['numerator']),int(z['denominator']))==bound-4,'PFT')
        return dict(rows=ix.tolist(),m=m.tolist(),exact=str(bound),lo=dual['lower_bound_rounded_down'],
                    pft=check['argument_sha256'])
    def search(self):
        proofs={};possible={};unknown=[];counts={};calls=0;best=None
        for width in range(1,5):
            c=dict(pruned=0,blocked=0,inside=0,unknown=0,undecided=0)
            for keys in itertools.combinations(self.pairs,width):
                if any(q in proofs for n in range(1,width) for q in itertools.combinations(keys,n)):
                    c['pruned']+=1;continue
                ix=self.active(keys)
                for fac in (1.1,1.01,1.001,1.0001,1.000001,1.0):
                    r=self.solve(ix,fac);calls+=1
                    if not r.success:continue
                    if r.fun>3.99999:
                        m=-r.ineqlin.marginals
                        keep=m>0
                        proof=self.proof(ix[keep],m[keep])
                        if proof is not None:
                            proofs[keys]=proof;c['blocked']+=1;break
                        continue
                    if width<4:
                        c['undecided']+=1;break
                    field=materialize(self.beta+r.x[:24]-r.x[24:],self.r)
                    z=self.check(ix,field)
                    if z['accepted']:
                        cost=z['stored_rms_coordinate_l1_update']
                        c['inside']+=1
                        possible[keys]=dict(cost=cost,hex=field[1].tobytes().hex(),solver_ratio=fac)
                        if best is None or cost<best['cost']:
                            pred=np.where(score(field,self.h)>0,1,-1)
                            require((pred[self.protected]==self.old[self.protected]).all(),'protected')
                            best=dict(keys=keys,cost=cost,certificate=z,field=field.tolist(),
                                static_hits=int((pred[self.st]==self.y[self.st]).sum()),
                                original_hits=int((self.old[self.st]==self.y[self.st]).sum()))
                        break
                else:
                    c['unknown']+=1
                    if width==4:unknown.append(keys)
            counts[str(width)]=c
            require(sum(c.values())==math.comb(19,width),'partition')
            print(width,c,flush=True)
        return dict(calls=calls,counts=counts,best=best,unknown=unknown,
            rejected=[dict(keys=k,**v)for k,v in proofs.items()],
            feasible=[dict(keys=k,**v)for k,v in possible.items()])
def run(root,out):
    z={k:System(root,k).search()for k in ('hcsn','ewma')}
    raw=(json.dumps(dict(results=z,inputs=[TRAIN,FIELDS],dependencies=LOCK),sort_keys=True,
            separators=(',',':'),allow_nan=False)+chr(10)).encode()
    out.open('xb').write(raw)
    print(out.name,hashlib.sha256(raw).hexdigest(),len(raw),flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
