"""Count held decisions. The Rust program has no access to the public labels."""
import numpy as np,json,sys,hashlib
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def load(path):
    data=path.read_bytes()
    assert len(data)==637883
    off=0
    def take(n=1,dtype='u1'):
        nonlocal off
        x=np.frombuffer(data,dtype,offset=off,count=n)
        off+=x.nbytes
        return x
    baseline=take(4997*10,'<f4').reshape(4997,10)
    arms={}
    for seed in (123,456,789):
        pred=take(4997);step=float(take(1,'<f8')[0]);blend=take(4997)
        procedures={}
        for method in ['half','top','free']:
            records=[(take(5,'<f8'),take(4997)) for _ in range(9)]
            procedures[method]=records
        arms[seed]=(pred,step,blend,procedures)
    assert off==len(data)
    return baseline,arms
def main(root,path,out):
    baseline,arms=load(path)
    before=baseline.argmax(1)
    lab=(root/'inputs/public_test/labels.u8').read_bytes()
    assert sha(lab)=='d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1'
    y=np.frombuffer(lab,'u1')
    b=before[-len(y):]
    def summary(pred):
        p=pred[-len(y):]
        assert max(p)<10
        return [int((p==y).sum()),int(((b==y)&(p!=y)).sum()),int(((b!=y)&(p==y)).sum()),int((p!=b).sum())]
    result=dict(artifact=sha(path.read_bytes()),head=sha(baseline.tobytes()),base=summary(before),seeds={},n=len(y),fields=['correct','lost','gained','flips'])
    compact=np.load(root/'pulse_scan/compact/COMPACT.npz')
    for seed,(ex,f,bl,ps) in arms.items():
        old=compact[str(seed)+'_Exact_greedy_pred']
        assert np.array_equal(np.r_[old[:7494:5],old[7494:]],ex)
        a=dict(exact=summary(ex),blend=summary(bl),mix=f)
        for mode,arr in ps.items():
            z=np.concatenate([t for t,p in arr])
            assert min(z)>=0 and max(z)<=1
            a[mode]=dict(rounds=[summary(p) for t,p in arr],zero=int(sum(z==0)),one=int(sum(z==1)),interior=int(sum((z>0)&(z<1))))
        result['seeds'][seed]=a
    print('base',result['base'])
    for k,v in result['seeds'].items():
        print(k,v['exact'],v['mix'],*[v[t]['rounds'][-1] for t in ('half','top','free')])
    out.write_text(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
