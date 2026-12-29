"""Compare the independent C++ scorer against NumPy on the same saved features."""
from pathlib import Path
import sys,subprocess,json,tempfile
import numpy as np
src=Path(sys.argv[1])
out=Path(sys.argv[2])
sys.path.insert(0,str(src/'pack228'))
import members
from members import digest,signal
def require(x,k):
    if not x:raise ValueError(k)
def score(name,stem,pin):
    folder=src/'pack228'/name
    models=members.load(folder,pin)
    manifest=json.loads((folder/'manifest.json').read_bytes())
    ref=json.loads((src/'signal222'/(name+'.json')).read_bytes())
    with np.load(src/stem/'windows.npz',allow_pickle=False)as data:
        x,y,g=[data[k]for k in ('x','y','g')]
    result=[]
    for i,(u,s,head)in enumerate(models):
        f=manifest['frames'][i]
        n,k,c=f['length'],f['prototypes'],f['classes']
        test=(g-1)//2==i
        z=(np.clip((x[test].astype('float64')-u)/s,-5,5)/5).astype('<f4')
        old=ref['records'][i]
        require(digest(z.tobytes())==old['input'],'input')
        a=signal.descriptors(z).astype('<f8')
        with tempfile.TemporaryDirectory()as work:
            d=Path(work)
            off=f['offset']
            payload=(folder/'model.bin').read_bytes()[off:off+n]
            if len(sys.argv)>3:
                if (name,i)!=('sports',0):continue
                payload=Path(sys.argv[3]).read_bytes()
            require(digest(payload)==f['sha'],'body')
            (d/'fold').write_bytes(payload)
            x[test].astype('<f4').tofile(d/'raw')
            size=json.loads(subprocess.check_output([str(out/'describe_fold'),'fold','raw','features','normalized'],cwd=d))
            require(size==dict(rows=len(a),features=234),'features')
            native=np.fromfile(d/'features',dtype='<f8').reshape(a.shape)
            norm=(d/'normalized').read_bytes()
            norm_diff=int(np.count_nonzero(z.ravel().view('<u4')!=np.frombuffer(norm,'<u4')))
            detail=dict(norm=digest(norm),norm_changed=norm_diff,norm_size=len(norm)//4,values=a.size,
                        cpp_features=digest(native.tobytes()),diff=int(np.count_nonzero(native!=a)),
                        max=float(np.max(abs(native-a))))
            p=subprocess.check_output([str(out/'score_fold'),'fold','features',str(k),str(c),'scores'],cwd=d)
            meta=json.loads(p)
            require(meta==dict(rows=len(a),classes=c,prototypes=k),'counts')
            b=np.fromfile(d/'scores',dtype='<f8').reshape(len(a),c)
        v=signal.scores(a,head)
        pred=b.argmax(1).astype('<i8')
        q=v.argmax(1).astype('<i8')
        margin=np.sort(v,axis=1)[:,-2:]
        result.append(dict(i=i,detail=detail,input=old['input'],frame=f['sha'],features=digest(a.tobytes()),
                py=digest(v.astype('<f8').tobytes()),cpp=digest(b.tobytes()),
                py_pred=digest(q.tobytes()),cpp_pred=digest(pred.tobytes()),expected=old['output'],
                shape=meta,different=int(np.count_nonzero(b!=v)),max_error=float(np.max(abs(b-v))),
                gap=float(np.diff(margin,axis=1).min()),agreement=int(np.sum(pred==q)),hits=int((pred==y[test]).sum())))
        print(name,i,len(a),result[-1]['max_error'],result[-1]['agreement'],flush=True)
    return result

result={'sports':score('sports','sports159','54eab866d257e4938227fb97384d35bd9e966f1d314e990bf58265c949c1f5ce')}
if len(sys.argv)==3:
    result['motion']=score('motion','motion175','b768c292be21b4611d6f7f485056aefd5cab741a5092c1b2393f806cec289e88')
with (out/('real.json'if len(sys.argv)==3 else 'delivery.json')).open('x')as f:json.dump(result,f,sort_keys=True,indent=1)
