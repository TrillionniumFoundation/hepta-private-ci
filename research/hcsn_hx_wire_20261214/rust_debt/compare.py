"""Cross-language checks for the two-endpoint debt-put network. No raw samples saved."""
import os
import sys
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
sys.dont_write_bytecode=True
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from time import perf_counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'debt_put'))
import arc
import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

ORDER=('audio_win','audio_b','audio_w','digits_win','digits_b','digits_w',
       'win','b','w','out','bias')
TASKS=('audio','digits')
SEED=13
N=1786


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def maxabs(a):
    return float(np.max(np.abs(a)))


def pack(p):
    v=np.concatenate([p[k].ravel() for k in ORDER]).astype('<f8')
    assert len(v)==N
    return v


def unpack(z):
    p=arc.init('dual',SEED)
    i=0
    for k in ORDER:
        n=p[k].size
        p[k]=z[i:i+n].reshape(p[k].shape).copy()
        i+=n
    assert len(z)==i
    return p


def encode(batch):
    parts=[]
    for k in TASKS:
        x,y=batch[k]
        parts.extend([np.array(x.shape[:2]),np.column_stack((y,x.reshape(len(x),-1))).ravel()])
    return np.concatenate(parts).astype('<f8')


def compiler(kind,exe,tmp):
    if kind=='cpp':
        src=HERE/'arc.cpp'
        flags=['-std=c++17','-O3','-Wall','-Wextra','-Werror','-ffp-contract=off']
    else:
        src=HERE/'arc.rs'
        flags=['--edition=2021','-O','-Dwarnings','-Cstrip=symbols']
        if 'linux-gnu' in subprocess.check_output([exe,'-vV'],text=True):
            flags.append('-Clink-arg=-fuse-ld=bfd')
    version=subprocess.check_output([exe,'--version'],text=True).splitlines()[0]
    report=dict(backend=kind,compiler=version,flags=flags,
                source_sha256=digest(src),script_sha256=digest(Path(__file__)),
                reference_sha256=digest(ROOT/'debt_put'/'arc.py'))
    report["edit_sha256"]=digest(HERE/("edit.rs" if kind=="rust" else "edit.hpp"))
    report["editing_script_sha256"]=digest(HERE/"editing.py")
    if kind=='rust':
        tests=tmp/'test'
        subprocess.run([exe,*flags,'--test',src,'-o',tests],check=True)
        log=subprocess.check_output([tests,'--test-threads=1'],text=True)
        report['tests']=[s for s in log.splitlines() if s.endswith(' ... ok')]
        assert len(report['tests'])>=4
    subprocess.run([exe,*flags,src,'-o',tmp/'arc'],check=True)
    return report


class Native:
    def __init__(self,tmp):
        self.tmp=tmp
        const=np.array([arc.B0,arc.DB,arc.C0,arc.P0,arc.lo.C,arc.hi.C,
                        arc.lo.alpha*arc.lo.B,arc.hi.alpha*arc.hi.B])
        c=arc.table.c.transpose(1,2,0)
        np.concatenate((const,c.ravel())).astype('<f8').tofile(tmp/'table')
        self.table_sha=digest(tmp/'table')

    def run(self,mode,p,data):
        pack(p).tofile(self.tmp/'weights')
        if data is not None:
            np.asarray(data,dtype='<f8').tofile(self.tmp/'data')
        args=[self.tmp/'arc',mode,self.tmp/'table',self.tmp/'weights',self.tmp/'data']
        buf=subprocess.check_output(args)
        z=np.frombuffer(buf,dtype='<f8')
        assert np.isfinite(z).all()
        return z


def probe(native,p):
    grid=np.r_[-.8,-1.e-12,0.,1.e-10,np.linspace(.00021,4.99,513),5.]
    m=np.repeat([-1.,-.5,0.,.5,1.],len(grid))
    x=np.tile(grid,5)
    a=native.run('probe',p,np.column_stack((x,m))).reshape(-1,8)
    expected=np.column_stack((*arc.decode(m),*arc.channels(x,m)))
    oracle=np.column_stack((*arc.decode(m),*arc.channels(x,m,True)))
    assert maxabs(a-expected)<1.e-10
    return dict(n=len(x),columns=['B','C','alpha','call','put','call_x','put_x','call_m'],
                implementation=np.abs(a-expected).max(0).tolist(),
                formula=np.abs(a-oracle).max(0).tolist())


def raw_layers(p,k,x):
    low={a:p[k+'_'+a] for a in ('win','w','b')}
    m,c1,_=arc.layer(x,low,'arc')
    b1=arc.B0+arc.DB*m
    y=(b1-arc.B0)/arc.DB
    r,c2,_=arc.layer(y,p,'arc')
    b2=arc.B0+arc.DB*r
    return b1,b2,c1,c2,low,y


def derivative(p,k,x,target):
    b1,b2,c1,c2,low,u=raw_layers(p,k,x)
    z=arc.network(p,k,x,'arc')[0]
    dz=softmax(z,axis=1)
    dz[np.arange(len(x)),target]-=1.
    dz*=.5/len(x)
    mean,last=np.split(dz@p['out'].T,2,axis=1)
    up=np.repeat((mean/x.shape[1])[:,None,:],x.shape[1],axis=1)
    up[:,-1]+=last
    dm,_=arc.reverse(u,p,c2,up)
    dx,_=arc.reverse(x,low,c1,dm)
    return dx,dm/arc.DB,b1


def loss(p,batch):
    return sum(.5*arc.ce(arc.network(p,k,batch[k][0],'arc')[0],batch[k][1]) for k in TASKS)


def barrier_loss(p,b1,target):
    decoded=(b1-arc.B0)/arc.DB
    f=arc.layer(decoded,p,'arc')[0]
    w=(arc.B0+arc.DB*f-arc.B0)/arc.DB
    z=np.column_stack((w.mean(1),w[:,-1]))@p['out']+p['bias']
    return .5*arc.ce(z,target)


def gradient(p,batch):
    g={k:np.zeros_like(a) for k,a in p.items()}
    for k in TASKS:
        x,y=batch[k]
        for tag,v in arc.network(p,k,x,'arc',y).items():
            g[tag]+=.5*v
    return g


def step(native,p,batch):
    z=native.run('step',p,np.r_[1.,encode(batch)])
    at=0
    out={}
    rng=np.random.default_rng(1337)
    eps=2.e-6
    for k in TASKS:
        x,y=batch[k]
        n,t,d=x.shape
        count=n*t*(d+16)
        actual=z[at:at+count].reshape(n,t,-1)
        at+=count
        dx,db,b1=derivative(p,k,x,y)
        xv,bv=actual[:,:,:d],actual[:,:,d:]
        u=rng.normal(size=x.shape)
        v=rng.normal(size=b1.shape)
        fx=lambda s:.5*arc.ce(arc.network(p,k,x+s*u,'arc')[0],y)
        fb=lambda s:barrier_loss(p,b1+s*v,y)
        out[k]=dict(dx=maxabs(dx-xv),db=maxabs(db-bv),
                    x_direction=float(abs((fx(eps)-fx(-eps))/(2*eps)-(xv*u).sum())),
                    b_direction=float(abs((fb(eps)-fb(-eps))/(2*eps)-(bv*v).sum())))
        assert max(out[k]['dx'],out[k]['db'])<1.e-9
        assert max(out[k]['x_direction'],out[k]['b_direction'])<2.e-6
    assert len(z)==at+2*N
    w=z[at:at+N]
    updated=unpack(z[at+N:])
    g=gradient(p,batch)
    native_g=unpack(w)
    err={k:maxabs(g[k]-native_g[k]) for k in ORDER}
    assert max(err.values())<1.e-9
    directions=[]
    for _ in range(4):
        v=rng.normal(size=N)
        v/=np.linalg.norm(v)
        fn=lambda h:loss(unpack(pack(p)+h*v),batch)
        directions.append(float(abs((fn(eps)-fn(-eps))/(2*eps)-w@v)))
    assert max(directions)<2.e-7
    q={k:a.copy() for k,a in p.items()}
    mom,vel=[{k:np.zeros_like(a) for k,a in p.items()} for _ in range(2)]
    arc.adam(q,g,mom,vel,1)
    out.update(parameter_max=err,direction=directions,
               updated_max=maxabs(pack(q)-pack(updated)),max_change=maxabs(pack(p)-pack(updated)),
               loss_before=loss(p,batch),loss_after=loss(updated,batch),
               changed=int((pack(updated)!=pack(p)).sum()))
    assert out['updated_max']<1.e-8 and out['changed']>0
    return out,updated


def evaluate(native,p,batch,strict=True):
    actual=native.run('eval',p,np.r_[1.,encode(batch)])
    report={}
    at=0
    for k in TASKS:
        x,y=batch[k]
        n,t,_=x.shape
        count=n*(32*t+22)
        raw=actual[at:at+count].reshape(n,-1)
        at+=count
        wire=raw[:,:32*t].reshape(n,t,32)
        logits=raw[:,-22:-12]
        muted=raw[:,-12:-2]
        counts=raw[:,-2:].sum(0)
        truth,rates,lo,hi=arc.network(p,k,x,'arc')
        quiet=arc.network(p,k,x,'arc',mute=True)[0]
        b1,b2,*_=raw_layers(p,k,x)
        delta=np.abs(wire-np.concatenate((b1,b2),axis=-1))
        result=dict(count=n,frames=t,correct=int((logits.argmax(1)==y).sum()),ce=arc.ce(logits,y),
                    barrier_lower_max=float(delta[:,:,:16].max()),barrier_upper_max=float(delta[:,:,16:].max()),
                    barrier_min=float(wire.min()),barrier_max=float(wire.max()),
                    actual_down=counts.astype(int).tolist(),expected_down=np.rint(np.array(rates)*n*t*16).astype(int).tolist(),
                    logits=maxabs(logits-truth),disagree=int((logits.argmax(1)!=truth.argmax(1)).sum()),
                    muted=maxabs(muted-quiet),muted_span=maxabs(np.ptp(muted,axis=0)))
        assert result['barrier_min']>=arc.hi.B-1.e-15 and result['barrier_max']<=arc.lo.B+1.e-15
        assert result['muted_span']<1.e-11
        if strict:
            assert max(result['logits'],result['muted'],float(delta.max()))<1.e-8
            assert result['actual_down']==result['expected_down'] and result['disagree']==0
        else:
            result['prefix_max_at']={str(i):float(delta[:,:i].max()) for i in (8,32,128,t)}
        report[k]=result
    assert at==len(actual)
    return report


def plan(sets,epochs):
    rng=np.random.default_rng(SEED+900)
    for _ in range(epochs):
        splits={k:np.array_split(rng.permutation(len(sets[k][0][1])),10) for k in TASKS}
        for i in range(10):
            yield {k:(sets[k][0][0][splits[k][i]],sets[k][0][1][splits[k][i]]) for k in TASKS}


def main(args,tmp):
    report=compiler(args.backend,args.compiler,tmp)
    native=Native(tmp)
    report['table_sha256']=native.table_sha
    sets={k:arc.load_data(k,args.audio) for k in TASKS}
    p=arc.init('dual',SEED)
    report['probe']=probe(native,p)
    first=next(plan(sets,1))
    report['initial']=evaluate(native,p,first)
    report['step'],after=step(native,p,first)
    report['updated']=evaluate(native,after,first)
    if args.epochs:
        q={k:a.copy() for k,a in p.items()}
        mom,vel=[{k:np.zeros_like(a) for k,a in p.items()} for _ in range(2)]
        with (tmp/'data').open('wb') as file:
            np.array([10*args.epochs],dtype='<f8').tofile(file)
            for i,batch in enumerate(plan(sets,args.epochs),1):
                encode(batch).tofile(file)
                arc.adam(q,gradient(q,batch),mom,vel,i)
        start=perf_counter()
        trained=unpack(native.run('fit',p,None))
        elapsed=perf_counter()-start
        final=evaluate(native,trained,{k:sets[k][2][:2] for k in TASKS})
        for k in TASKS:
            x,y,_=sets[k][2]
            ref=arc.network(q,k,x,'arc')[0]
            native_result=arc.network(trained,k,x,'arc')[0]
            formula=arc.network(trained,k,x,'arc',exact=True)[0]
            final[k].update(independent_fit_logits=maxabs(ref-native_result),
                            fit_disagreements=int((ref.argmax(1)!=native_result.argmax(1)).sum()),
                            formula_max=maxabs(formula-native_result))
            if args.epochs==30:
                archived=json_from(ROOT/'debt_put'/'stack_arc.json')[0][k]
                final[k]['archived_accuracy']=archived['acc']
                assert abs(float((ref.argmax(1)==y).mean())-archived['acc'])<1.e-8
        report['fit']=dict(steps=10*args.epochs,max_parameter_difference=maxabs(pack(trained)-pack(q)),
                           native_run_s=elapsed,holdout=final)
        if args.epochs==30:
            from editing import patch
            report["edit"]=patch(native,trained,sets)
        after=trained
    # Long horizon comparison is reported independently, not used to select weights.
    repeated={k:(np.resize(sets[k][0][0][0],(1,2048,sets[k][0][0].shape[-1])),
                 sets[k][0][1][:1]) for k in TASKS}
    report['long']=evaluate(native,after,repeated,False)
    return report


def json_from(path):
    return json.loads(path.read_text())


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    ap.add_argument('--backend',choices=('rust','cpp'),default='rust')
    ap.add_argument('--compiler')
    ap.add_argument('--epochs',type=int,default=30)
    args=ap.parse_args()
    args.compiler=args.compiler or ('rustc' if args.backend=='rust' else 'c++')
    with threadpool_limits(1),TemporaryDirectory(dir=HERE) as tmp:
        print(json.dumps(main(args,Path(tmp)),allow_nan=False,indent=2))
