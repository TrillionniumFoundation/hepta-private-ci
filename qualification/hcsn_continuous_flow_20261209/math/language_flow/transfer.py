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
    return whole,meta
from hierarchy import cascade
from math import comb
def parts(case,w):
    truth=cascade(case,None)[-1]
    score={}
    for mask in range(16):
        z=w.copy()
        for j in range(4):
            if not (mask>>j)&1:z[j,:]=.5
        p=cascade(case,z)[-1]
        assert np.all((p>0)&(p<=1))
        score[mask]=float(-np.log2(p).mean())
    phi=[]
    for j in range(4):
        phi.append(sum((score[m]-score[m+(1<<j)])/(4*comb(3,m.bit_count())) for m in range(16) if not ((m>>j)&1)))
    assert abs(sum(phi)-score[0]+score[15])<5e-14
    d=np.log2(p/truth).reshape(-1,64).mean(1)
    groups=[float(x.mean()) for x in np.array_split(d,40)]
    return dict(bpb=score[15],wb=score[0],gain=score[0]-score[15],gain40=groups,regions=sum(x>0 for x in groups),
                attribution=phi,scores=score)
def main(root,out):
    bank,stats=arrays(root)
    ref=json.loads((BASE/'HIER_RESULT.json').read_text())
    result={'counts':stats[:2],'models':{},'input_table_hash':sha((BASE/'HIER_RESULT.json').read_bytes()),'source':sha(Path(__file__).read_bytes())}
    op=phys().cell
    for name,row in ref['models'].items():
        w=np.array(row['table'])
        if name.startswith('physical'):
            def recover(f):
                z=compile_f(f,op)
                return hazard(z['x']-z['c_hat'])
            original=w
            w=np.vectorize(recover)(original)
            assert np.max(abs(w-original))<2e-12
        r={k:parts(case,w) for k,case in bank.items()}
        for k,q in r.items():
            assert abs(ref['meta']['full'][k]-q['wb'])<1e-12
            print(name,k,q['bpb'],q['gain'],q['regions'],q['attribution'])
        result['models'][name]=r
    out.write_text(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
