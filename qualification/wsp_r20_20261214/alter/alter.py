"""Reproduce ALTER-R on a shared readout and derive its fixed-column analogue.
No devices, model persistence, tokenization or deployment access.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import sys
import json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'identify'))
from circuit import load, np, law, replay, effective, parse, gelu, sha, DIGESTS, Pairs, softmax
from scipy.linalg import solve, eigvalsh
from scipy.special import log_softmax

S=(.01,.03,.1,.3,1.,3.,10.,30.,100.)
KINDS=('alter','diagonal','uniform','scalar','scrambled')
norm=np.linalg.norm
def center(x):
    return x-x.mean(axis=1,keepdims=True)
def d2(z,w,mask):
    return np.sum(center(z[mask]-w[mask])**2)

class Layer:
    def __init__(self,a,k,fit,reset,swap,joint):
        self.k=k
        self.diagnostics=[]
        self.A=a.cur[str(k)+'.A']
        self.B=a.cur[str(k)+'.B']
        self.P=effective(a.par,k)
        self.L=effective(a.cur,k)
        self.D=self.L-self.P
        self.base=np.linalg.pinv(self.B)@self.P
        self.U=self.A-self.base
        self.T=self.B@self.U
        self.residual=self.B@self.base-self.P
        assert np.allclose(self.T+self.residual,self.D,atol=1e-15,rtol=0.)
        assert np.max(abs(self.B.T@self.residual))<1e-14
        X=(a.Z if k==1 else a.H if joint else a.Hcur)
        self.fit=X[fit].copy()
        self.C=self.stats(reset[fit])
        self.Cs=self.stats(swap[fit])
    def stats(self,flag):
        def matrix(mask):
            v=self.fit[mask].reshape(-1,768)
            return v.T@v/len(v)
        N,G=matrix(flag),matrix(~flag)
        mu=1.e-3*np.trace(G)/768
        return N,G,mu
    def info(self):
        N,G,mu=self.C
        details={}
        for key,C in [('new',N),('guard',G),('both',N+G)]:
            e=eigvalsh(C)
            details[key]=dict(directions_above_mu=int(np.sum(e>mu)),trace=float(e.sum()),participation=float(e.sum()**2/(e@e)))
        return dict(mu=mu,delta_rank=int(np.linalg.matrix_rank(self.D)),B_rank=int(np.linalg.matrix_rank(self.B)),
                    norm_delta=float(norm(self.D)),fixed_B_residual=float(norm(self.residual)),
                    projection_checks=dict(A_abs=float(np.max(self.diagnostics,axis=0)[0]),effective_frobenius=float(np.max(self.diagnostics,axis=0)[1])),
                    covariance_cosine=float(np.sum(N*G)/(norm(N)*norm(G))),spectra=details)
    def calculate(self,s,method,C=None,verify=False):
        N,G,mu=(self.Cs if method=='scrambled' else self.C) if C is None else C
        if method=='uniform':return self.base+self.U/(1+s)
        if method=='scalar':
            nums=np.sum((self.T@N)*self.T)
            denom=nums+s*np.sum((self.T@G)*self.T)+mu*np.sum(self.T**2)
            return self.base+self.U*(nums/denom)
        if method=='diagonal':
            return self.base+self.U*(N.diagonal()/(N.diagonal()+s*G.diagonal()+mu))
        M=N+s*G
        M.flat[::769]+=mu
        Anew=self.base+solve(M,(self.U@N).T,assume_a='pos',check_finite=False).T
        if verify:
            # Solve independent dense equation then project. Never written.
            target=self.P+np.linalg.solve(M,(self.D@N).T).T
            proj=np.linalg.pinv(self.B)@target
            self.diagnostics.append([np.max(abs(Anew-proj)),norm(self.B@(Anew-proj))])
            assert np.max(abs(Anew-proj))<1.e-8 and norm(self.B@(Anew-proj))<1.e-10
            K=self.B@Anew-self.P
            assert np.max(abs(self.B.T@(K@M-self.D@N)))<1.e-12
            if self.k==3:
                assert norm(target-self.B@Anew)<1e-10
            def loss(A):
                W=self.B@A-self.P
                return (np.sum(((W-self.D)@N)*(W-self.D))+mu*np.sum(W**2),np.sum((W@G)*W))
            val=loss(Anew)
            other=loss(self.calculate(s,'scalar'))
            assert val[0]+s*val[1]<=other[0]+s*other[1]+1.e-15
            return Anew,val
        return Anew

class Protocol:
    def __init__(self,path,joint):
        a,d=load(path)
        self.a,self.d=a,d
        self.flag=d['Y_code']>=2
        assert np.isin(d['Y_code'],[0,1,2,3]).all()
        self.fit=a.day<a.days[2]
        self.dev=a.day==a.days[2]
        self.test=a.day>a.days[2]
        self.rng=np.random.default_rng(510932)
        swap=self.permute()
        self.layers=[Layer(a,j,self.fit,self.flag,swap,joint) for j in ((1,3) if joint else (3,))]
        self.zold=a.zp if joint else a.Hcur@a.w+a.bias
        self.znew=a.z0
        self.undone=0
        self.global_act=self.control(a.z0)[0]
        self.act=norm(a.cur['model.act_head.2.B']@a.cur['model.act_head.2.A'])
    def permute(self):
        u=self.flag.copy()
        for i in self.a.days[:2]:
            m=self.a.day==i
            u[m]=self.rng.permutation(u[m])
        return u
    def preview(self,updates,abort=False):
        a=self.a
        image=bytearray(a.raw)
        keys=[str(k)+'.A' for k in updates]
        try:
            for k,x in updates.items():
                image[a.spans[str(k)+'.A']]=x.astype('<f4').tobytes()
            obj,sp=parse(image)
            assert sp==a.spans
            for name in sp:
                if name not in keys: assert a.raw[sp[name]]==image[sp[name]]
            for key in keys:
                assert np.array_equal(obj[key],updates[int(key[0])].astype('<f4'))
            delta1=effective(obj,1)-a.P
            delta3=effective(obj,3)[0]-a.p
            if abort: raise RuntimeError('injected')
            H=a.H.copy()
            H[:,:,:4]=gelu(a.S+a.Z@delta1.T)
            z=H@(a.w+delta3)+a.bias
            assert np.all(np.isfinite(z))
            changed=np.count_nonzero(np.frombuffer(image,'<u4')!=np.frombuffer(a.raw,'<u4'))
            raw=float(np.sqrt(sum(np.sum((obj[k]-a.cur[k])**2) for k in keys)))
            combined=float(np.sqrt(norm(delta1)**2+norm(delta3)**2+self.act**2))
            info=dict(hash=sha(image),changed=int(changed),raw=raw,
                      r1=float(norm(delta1)),r3=float(norm(delta3)),total=combined,
                      budget=bool(changed<=1024 and raw<=1 and combined<=a.r1 and norm(delta3)<=a.r3))
            return z,info
        finally:
            for key in keys:image[a.spans[key]]=a.raw[a.spans[key]]
            assert image==a.raw and sha(image)==DIGESTS['latest.safetensors']
            self.undone+=1
    def error(self,z,mask):
        q=[]
        for b,ref in [(False,self.zold),(True,self.znew)]:
            m=mask&(self.flag==b)
            q.append(float(d2(z,ref,m)/d2(self.znew,self.zold,m)))
        return [*q,sum(q)/2]
    def control(self,z):
        p=law.panel({**self.d,'Y_z':z},'Y')
        actions=[]
        rows=[]
        for idx in np.arange(360).reshape(9,40):
            x=law.decide(p,idx,None,'v8')
            actions.append(x)
            rows.append([replay.score(x,p.y[idx],lag,fee) for lag,fee in replay.SC])
        return np.concatenate(actions),{name:replay.aggregate(np.array(rows)[s]) for name,s in [('C',slice(3,6)),('F',slice(6,9))]}
    def evaluate(self,z):
        a=self.a
        acts,pay=self.control(z)
        res=dict(test=self.error(z,self.test),action_changes=int(np.sum(acts!=self.global_act)),
                 changes_vs_latest=int((z.argmax(1)!=a.z0.argmax(1)).sum()),
                 passes=[pay[n]['passes'] for n in ('C','F')])
        keep=self.test&(a.y>=0)
        p=self.d['beta']+self.d['alpha']*softmax(z,axis=1)
        for name,mask in [('guard',~self.flag),('new',self.flag),('both',np.ones_like(self.test))]:
            m=keep&mask
            y=a.y[m]
            i=np.arange(len(y))
            res[name]=dict(n=len(y),nll=float(-log_softmax(z[m],axis=1)[i,y].mean()),
                    calibrated_nll=float(-np.log(p[m][i,y]).mean()),hits=int(np.sum(z[m].argmax(1)==y)))
        res['pair']=float(Pairs(a.day[keep],a.y[keep]).loss(z[keep]))
        return res
    def nominate(self):
        menu={}
        rows={}
        for method in KINDS:
            frontier=[]
            trace=[]
            for s in S:
                params={}
                if method=='alter':
                    val=[]
                    for layer in self.layers:
                        A,v=layer.calculate(s,method,verify=True)
                        params[layer.k]=A
                        val.append(v)
                    trace.append(val)
                else:
                    params={layer.k:layer.calculate(s,method) for layer in self.layers}
                z,info=self.preview(params)
                key=method+'_'+str(s)
                err=self.error(z,self.dev)
                rows[key]=dict(s=s,image=info,fit=self.error(z,self.fit),dev=err)
                frontier.append((err[-1],s,key))
            if method=='alter':
                diff=np.diff(np.array(trace),axis=0)
                assert np.all(diff[:,:,0]>=-1e-14) and np.all(diff[:,:,1]<=1e-14)
            menu[method]=min(frontier)[-1]
        return menu,rows
    def main(self):
        menu,rows=self.nominate()
        count=self.undone
        assert count==45
        # No held evidence enters nomination. Regenerate images after choosing.
        for key,row in rows.items():
            s=row['s']
            method=key.split('_')[0]
            z,info=self.preview({m.k:m.calculate(s,method) for m in self.layers})
            assert row['image']==info
            row.update(self.evaluate(z))
        try:self.preview({m.k:m.base for m in self.layers},abort=True)
        except RuntimeError as exc:
            assert str(exc)=='injected'
        else:raise AssertionError('injection')
        assert self.undone==2*count+1
        select={k:rows[v]['test'] for k,v in menu.items()}
        return dict(layers={str(m.k):m.info() for m in self.layers},
               counts={n:[int((mask&~self.flag).sum()),int((mask&self.flag).sum())]
                for n,mask in [('fit',self.fit),('dev',self.dev),('test',self.test)]},
               parent=self.evaluate(self.zold),current=self.evaluate(self.znew),
               restored=self.undone,selection=menu,selected=select,
               source_payment=self.control(self.znew)[1],rows=rows)

def run(path):
    return {k:Protocol(path,joint).main() for k,joint in [('readout',False),('joint',True)]}

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
