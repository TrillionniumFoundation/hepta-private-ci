"""Wall and processor time on full label-to-model path with F32 replay."""
from pathlib import Path
import os,time,sys,math,json,itertools,platform
import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_info
from .run import (Cell,here,base,data,digest,GAIN,CENTER,SCALE,make_targets,normal,
                  lift,spectral,directions,hidden_design)
from label_boundary.study import phys

def read(p):return json.loads(p.read_text())
class Lean(Cell):
    def __init__(self):
        self.f=f=phys()
        p=f.cell
        self.L,self.d=f.cost_low,f.delta_cost
        self.s=.75/(self.d/4*f.bounds['N_max'])
        self.t=.75/(self.d/4*f.bounds['M_N'])
        self.x=np.array([.08])
        self.e=np.array([[p.extension(.08)[0]]])
        self.h=np.exp(-1.5*self.x[:,None])
        self.b=p.boundary
        self.D=p.positive_homogeneous
        self.T=math.exp(-p.r*p.tau-1.5*p.a)
        self.k0=p.matched_cost
        self.cut=self.threshold(CENTER)
        self.den=np.exp(-.004)*np.expm1(-.012)
        self.mid=math.exp(self.cut)/self.den

def clock():return time.perf_counter(),time.process_time()
def timed(x,y,fit,valid,mode):
    times={'begin':clock()}
    cell=Lean()
    targets=np.array([cell.physical_logit(expit(i),GAIN) for i in (-1.,1.)])
    times['initialization']=clock()
    raw=x[fit]/100.
    m=raw.mean(0);s=raw.std(0)
    X=np.c_[(raw-m)/s,np.ones(len(raw))]
    Y=make_targets(y[fit],targets)
    times['standardize_and_targets']=clock()
    Q=lift(X)
    times['lift']=clock()
    beta,_=normal(Q,Y)
    times['quad_solve']=clock()
    if mode!='quadratic':
        P=SCALE*directions(spectral(beta,17)[1],9)
        times['spectral']=clock()
        style='sigmoid' if mode=='sigmoid' else 'both'
        H,_=hidden_design(X,cell,P,style)
        times['hidden']=clock()
        mean,sd=H.mean(0),H.std(0)
        W,_=normal(np.c_[(H-mean)/sd,np.ones(len(H))],Y)
        U=W[:-1]/sd[:,None]
        b=W[-1]-mean@U
        times['head_solve_and_fold']=clock()
    train_end=clock()
    Xv=np.c_[(x[valid]/100.-m)/s,np.ones(int(valid.sum()))]
    if mode!='quadratic':
        Hv,_=hidden_design(Xv,cell,P,style)
        a=Hv@U+b
    else:a=lift(Xv)@beta
    v,_,_,_=cell.exact(a,GAIN)
    pred=v.argmax(1)
    times['validation']=clock()
    rows={}
    for j,label in enumerate(['wall_ms','process_ms']):
        last=times['begin'][j]
        r={}
        for k,vtime in list(times.items())[1:]:
            r[k]=(vtime[j]-last)*1000
            last=vtime[j]
        r.update(total=(last-times['begin'][j])*1000,
                 train=(train_end[j]-times['begin'][j])*1000,
                 train_without_init=(train_end[j]-times['initialization'][j])*1000)
        rows[label]=r
    return pred,rows

def bench(x,y,split,arrays):
    fit,valid=split==0,split==1
    order=['quadratic','sigmoid','direct']
    def check(m):
        p,r=timed(x,y,fit,valid,m)
        assert np.array_equal(p,arrays['pred_'+m][valid])
        return r
    for m in order:check(m)
    rounds=[{m:check(m) for m in q} for q in itertools.permutations(order)]
    summary={}
    for k in ('wall_ms','process_ms'):
        med={m:{name:float(np.median([r[m][k][name] for r in rounds]))
                for name in rounds[0][m][k]} for m in order}
        ratios={}
        for m in ('quadratic','sigmoid'):
            for phase in ('train','total','train_without_init'):
                z=np.array([r['direct'][k][phase]/r[m][k][phase] for r in rounds])
                ratios['direct_over_'+m+'_'+phase]=[float(np.median(z)),float(z.min()),float(z.max())]
        summary[k]=dict(medians=med,ratios=ratios)
    return dict(rounds=rounds,summary=summary)

def bin32(a):return np.frombuffer(np.asarray(a,dtype='<f4').tobytes(),dtype='<f4').reshape(a.shape)

def precision(x,y,split,arr,stats):
    cell=Lean()
    X=np.c_[(x/100.-arr['mean'])/arr['sd'],np.ones(len(x))]
    rec={}
    for key,row in stats['models'].items():
        if key in ['direct','full']:
            P,U,b=[arr[p+'_'+key] for p in ('P','U','b')]
        elif key.startswith('compiled'):
            r=row['rank'];step=row['step']
            P=step*directions(arr['vec'],r)
            tmp=np.zeros((10,r,10))
            tmp[np.arange(10),:,np.arange(10)]=arr['eig'][:,:r]/(stats['curvature']*step**2)
            U=np.tile(tmp.reshape(-1,10),(2,1))
            b=np.zeros(10)
        else:continue
        P32,U32,b32=map(bin32,[P,U,b])
        def hidden(Z):
            _,c,_,_=cell.exact(np.column_stack((Z,-Z)).astype(float)+stats['center_a'],GAIN)
            center_b=cell.b*math.exp(cell.cut)
            boundary=cell.b*np.exp(c)
            stable=cell.mid*np.expm1(c-cell.cut)
            transmitted=(bin32(boundary).astype(float)-center_b)/(cell.den*cell.b)
            return stable,transmitted
        # Keep only two large hidden arrays live across each measurement.
        H,_res=hidden_design(X,cell,P,'both')
        reference=H@U+b
        del H
        label=arr['pred_'+key]
        assert np.array_equal(reference.argmax(1),label)
        row_result=rec[key]=dict(peak_readout=float(abs(U).max()),interventions={})
        def test(name,logits):
            a=logits.astype(float)
            assert np.isfinite(a).all()
            p=cell.exact(a,GAIN)[0].argmax(1)
            z=dict(max_error=float(abs(a-reference).max()),mean_error=float(abs(a-reference).mean()),
                   disagreements=int((p!=label).sum()))
            for j,k in enumerate(('fit','validation','public')):
                mask=split==j
                z[k]=dict(correct=int((p[mask]==y[mask]).sum()),disagreements=int((p[mask]!=label[mask]).sum()))
            row_result['interventions'][name]=z
        def blocked(raw, dense):
            a=[];aa=[];ab=[]
            for i in range(0,len(raw),256):
                h,q=hidden(raw[i:i+256])
                if not dense:
                    a.append(h@U32.astype(float)+b32)
                    aa.append(bin32(h).astype(float)@U32.astype(float)+b32)
                    ab.append(q@U32.astype(float)+b32)
                else:
                    aa.append(bin32(h)@U32+b32)
                    ab.append(bin32(q)@U32+b32)
            if not dense:test('storage',np.vstack(a))
            test('centered_dense32' if dense else 'centered',np.vstack(aa))
            test('physical_dense32' if dense else 'physical',np.vstack(ab))
        blocked(X@P32.astype(float),False)
        blocked(bin32(X)@P32,True)
        print(key,{n:q['disagreements'] for n,q in row_result['interventions'].items()},flush=True)
    return rec

def entry(data_dir,output):
    assert not output.exists()
    manifest=here/'DEPLOY_MANIFEST.json'
    for rel,h in read(manifest)['files'].items():assert digest(base/rel)==h
    cpuid=max(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpuid})
    pools=threadpool_info()
    assert all(p['num_threads']==1 for p in pools)
    x,y,split=data(data_dir)
    arr=np.load(here/'WEIGHTS.npz',allow_pickle=False)
    stats=read(here/'RESULT.json')
    result=dict(manifest=digest(manifest),cpu=cpuid,platform=platform.platform(),
                pools=[{k:p.get(k) for k in ('num_threads','internal_api','version','architecture')} for p in pools])
    result['timing']=bench(x,y,split,arr)
    print(result['timing']['summary']['wall_ms'],flush=True)
    result['precision']=precision(x,y,split,arr,stats)
    with output.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
if __name__=='__main__':entry(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else here/'DEPLOY.json')


