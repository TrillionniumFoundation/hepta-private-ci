"""Image-only source transfer under the original frozen direct Q24 rule."""
from pathlib import Path
import sys,hashlib,gzip,struct,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rehearsal import edit as E
from rehearsal_path import child
from knowledge_distill.compress import D,compress,need,sha,quant


def fixtures(folder,images):
    k,md,n,h=(('t10k-images-idx3-ubyte.gz','9fb629c4189551a2d022fa330f9573f3',7840016,(2051,10000,28,28))
            if images else ('t10k-labels-idx1-ubyte.gz','ec29112dd5afa0611ce80d1b7f02629c',10008,(2049,10000)))
    raw=(folder/k).read_bytes()
    need(hashlib.md5(raw).hexdigest()==md)
    data=gzip.decompress(raw)
    need(len(data)==n and struct.unpack_from('>'+len(h)*'I',data)==h)
    return np.frombuffer(data,'u1',offset=4*len(h)).reshape(h[1:]),sha(raw)


def reduce(image):
    i=np.arange(8)[:,None]
    j=np.arange(28)[None,:]
    a=np.maximum(0,np.minimum((i+1)*7,(j+1)*2)-np.maximum(i*7,j*2))
    need(np.all(a.sum(1)==7) and np.all(a.sum(0)==2))
    q=(a@image.astype(np.int64)@a.T)*16
    den=49*255
    # No halfway cases since 49*255 is odd.
    out=(q+den//2)//den
    need(np.array_equal(np.rint(q/den),out) and 0<=out.min() and out.max()<=16)
    need(np.array_equal(q.sum((1,2)),64*image.astype('i8').sum((1,2))))
    return out.astype('u1')


def choices(weights):
    p=(HERE.parent/'rehearsal/PATH.json').read_bytes()
    need(sha(p)=='f7717c6b6e91e6a695356ce58b339c55d368f3cd76d43417c7c590af1b973d3d')
    path=json.loads(p)['detail']
    original=json.loads((HERE.parent/'rehearsal/CHILDREN.json').read_bytes())
    need(original==E.run(weights))
    full,ids,_,_=compress(weights)
    bank=full['optical']
    labels=ids['optical']
    key=lambda rows:E.table(bank,labels,rows)
    rebuilt,_=child.build(weights)
    w,y=rebuilt['optical']
    return dict(parent=key([]),path=key(path['path']['models']['optical']['add']),
        path_optical=key(path['path_optical']['models']['optical']['add']),
        greedy=key(original['result']['guarded']['optical']['add']),
        helper_13=(w.astype('i8'),y),complete=bank)


def main(folder,weights):
    models=choices(weights)
    raw,s1=fixtures(folder,True)
    need(s1=='8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6')
    image=reduce(raw)
    x=np.vstack([quant(D.field(D.optical(batch),'full')) for batch in np.array_split(image,25)])
    z={k:E.scores(x,*v) for k,v in models.items()}
    need(np.array_equal(z['parent'],z['path']))
    predictions={k:E.leaders(v) for k,v in z.items()}
    # Open labels only after all candidate scores and predictions exist.
    y,s2=fixtures(folder,False)
    need(s2=='f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6')
    report={}
    p=predictions['parent']
    for name,t in predictions.items():
        gain=(p!=y)&(t==y)
        loss=(p==y)&(t!=y)
        diff=np.bincount(y[gain],minlength=10)-np.bincount(y[loss],minlength=10)
        conf=np.zeros((10,11),dtype=int)
        np.add.at(conf,(y,t),1)
        need(conf.sum()==10000 and np.trace(conf)==np.sum(t==y))
        report[name]=dict(correct=int(np.sum(t==y)),confusion=conf.tolist(),
            accepted=int(np.sum(t!=-1)),changed=int(np.sum(t!=p)),gain=int(gain.sum()),
            loss=int(loss.sum()),delta=diff.tolist(),score_digest=E.digest(z[name]),
            passed=bool(diff.min()>=0 and diff.sum()>0))
    return dict(results=report,source=[s1,s2],grid=sha(image.tobytes()),queries=E.digest(x),
                n=len(y),labels=np.bincount(y).tolist(),authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
