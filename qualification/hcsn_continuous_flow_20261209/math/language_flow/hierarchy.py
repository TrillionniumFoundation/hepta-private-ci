"""Layerwise and coordinatewise scoring in the order of context length."""
import json,sys,tempfile,subprocess,time,ctypes as ct
from pathlib import Path
import numpy as np
import checks
from checks import BASE,hazard,sha
from verify import compile_f,phys
from scipy.special import xlogy
def arrays(root):
    s=(BASE/'lm.cpp').read_text().split('constexpr int N=5;')[0]
    s=s.replace('for(int k=1;k<=4;++k){','scores[13*i]=f;\n   for(int k=1;k<=4;++k){')
    s=s.replace('double n=z->second.n,nchild=z->second.k;','''double n=z->second.n,nchild=z->second.k;
         scores[13*i+3*k-2]=cnt/n;
         scores[13*i+3*k-1]=nchild/(n+nchild);
         scores[13*i+3*k]=std::min(int(std::log2(n/nchild)),7)+(nchild==1?8:0);''')
    s=s.split('     if(k>=2)')[0]+'''   }
 }
 info[3]=std::chrono::duration<double>(Clock::now()-start).count()-info[2];
}
'''
    tmp=tempfile.TemporaryDirectory()
    src=Path(tmp.name)/'new.cpp';src.write_text(s)
    out=Path(tmp.name)/'new.so'
    subprocess.run(['g++','-std=c++17','-shared','-fPIC','-O3','-ffp-contract=off',str(src),'-o',str(out)],check=True)
    lib=ct.CDLL(str(out))
    dbl=np.ctypeslib.ndpointer(dtype='f8',flags='C_CONTIGUOUS')
    byte=np.ctypeslib.ndpointer(dtype='u1',flags='C_CONTIGUOUS')
    lib.data.argtypes=[byte,ct.c_int,byte,ct.c_int,dbl,byte,dbl]
    lib.data.restype=None
    ids=json.loads((BASE/'INPUTS.json').read_bytes())
    data={}
    for k in ['train','valid','test']:
        raw=(root/(k+'.txt')).read_bytes()
        assert sha(raw)==ids[k]['sha256']
        data[k]=np.frombuffer(raw,'u1')
    n=int(len(data['train'])*9//10)
    a=data.pop('train')
    data['cal']=a[n:]
    def all_queries(p,keys):
        q=np.concatenate([np.lib.stride_tricks.sliding_window_view(data[k],65)[::64].ravel() for k in keys])
        length=len(q)//65*64
        t=np.zeros((length,13));stat=np.zeros(4)
        lib.data(p,len(p),q,length,t,np.empty(length,'u1'),stat)
        bank={};j=0
        for k in keys:
            size=(len(data[k])-1)//64*64
            sub=t[j:j+size];j+=size
            z,h,r=(np.ascontiguousarray(sub[:,i::3].T) for i in (1,2,3))
            bank[k]=(np.ascontiguousarray(sub[:,0]),z,h,r.astype('u1'))
        return bank,stat.tolist()
    whole,meta=all_queries(a,['valid','test'])
    baseline={k:float(-np.log2(cascade(v,None)[-1]).mean()) for k,v in whole.items()}
    del whole
    bank,m=all_queries(a[:n],['valid','test','cal'])
    return bank,dict(full=baseline,whole_stat=meta,subset_stat=m)
def cascade(case,w):
    base,z,h,r=case
    g=h*2*w[np.arange(4)[:,None],r] if w is not None else h
    g=np.where(h>0,g,1.)
    y=[base]
    for u,v in zip(g,z):y.append(v*(1-u)+u*y[-1])
    return y
def optimize(case,w,j,lo,hi,groups,joint):
    base,z,h,r=case
    prediction=cascade(case,w)
    prev=prediction[j]
    target=prediction[-1] if joint else prediction[j+1]
    slope=2*h[j]*(prev-z[j])
    if joint:
        for k in range(j+1,4):
            slope*=np.where(h[k]>0,2*h[k]*w[k,r[k]],1.)
    current=w[j,r[j]]
    active=(slope!=0)
    if not active.any():return
    # The derivative sign is determined by sum(1/(f+intercept/slope)).
    ratio=target[active]/slope[active]-current[active]
    gid=r[j,active] if groups==16 else np.zeros(len(ratio),'u1')
    for k in range(groups):
        v=ratio[gid==k]
        if not len(v):continue
        left,right=lo,hi
        if np.sum(1/(v+left))<=0:best=left
        elif np.sum(1/(v+right))>=0:best=right
        else:
            for _ in range(36):
                m=.5*(left+right)
                if np.sum(1/(v+m))>0:left=m
                else:right=m
            best=.5*(left+right)
        if groups==1:w[j,:]=best
        else:w[j,k]=best
def apply(bank,w):
    return {k:float(-np.log2(cascade(z,w)[-1]).mean()) for k,z in bank.items()}
def main(root,out):
    out.mkdir(exist_ok=False)
    data,meta=arrays(root)
    ref=json.loads((BASE/'RESULT.json').read_text())
    summary=dict(meta=meta,source=sha(Path(__file__).read_bytes()),models={})
    p=phys().cell
    for physical in [True,False]:
        lo,hi=(hazard(.146),hazard(.034)) if physical else (.0001,.9999)
        for groups in [1,16]:
            name=('physical' if physical else 'wide')+str(groups)
            w=np.full((4,16),.5)
            history=[apply(data,w)]
            for k in ('valid','test'):assert abs(history[0][k]-ref['metrics'][k]['WB_4']['bits_per_byte'])<1e-12
            t=time.perf_counter()
            for j in range(4):optimize(data['cal'],w,j,lo,hi,groups,False)
            spent=time.perf_counter()-t
            history.append(apply(data,w))
            for sweep in range(8):
                t=time.perf_counter()
                for j in reversed(range(4)):optimize(data['cal'],w,j,lo,hi,groups,True)
                spent+=time.perf_counter()-t
                history.append(apply(data,w))
                assert history[-1]['cal']<=history[-2]['cal']+1e-11
            direct=apply(data,w)
            inv=[]
            if physical:inv=[compile_f(v,p) for v in np.unique(w)]
            blocks=np.array_split(np.log2(cascade(data['test'],None)[-1]/cascade(data['test'],w)[-1]).reshape(-1,64).mean(1),40)
            row=dict(solve_s=spent,history=history,table=w.tolist(),delta40=[float(q.mean()) for q in blocks],physical=inv)
            summary['models'][name]=row
            (out/(name+'.json')).write_text(json.dumps(row,allow_nan=False))
            print(name,history[1],direct,spent,flush=True)
    (out/'RESULT.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
