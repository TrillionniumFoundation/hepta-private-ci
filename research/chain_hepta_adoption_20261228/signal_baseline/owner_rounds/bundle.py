"""Build two immutable bundles of actual public activity heads from owner-local contributions."""
import hashlib
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from aggregate import features,contribution,decode,combine,reduce_rows,solve,transform,scores,need,digest
from ordered import ordered_normalization


def sha(b):
    return hashlib.sha256(b).hexdigest()


def frames(task,source,reference):
    folds,c=(4,19)if task==1 else(5,12)
    data=np.load(Path(source)/'windows.npz',allow_pickle=False)
    x,y,g=[data[k]for k in ('x','y','g')]
    ref=json.loads(Path(reference).read_bytes())
    need(all(digest(data[k])==ref[k] for k in ('x','y','g','k')),'source')
    for i in range(folds):
        test=(g-1)//2==i
        val=(g-1)//2==(i+1)%folds
        train=~(test|val)
        moments,_=ordered_normalization(x[train],g[train])
        parts=[]
        for j in sorted(set(g[train])):
            mask=g==j
            a=features(transform(x[mask],moments))['spectrum']
            parts.append(decode(contribution(a,y[mask],c),c))
        summary=reduce_rows(parts,combine,'tree')
        par,residual=solve(summary)
        n,u,ss=moments
        sd=np.sqrt(ss/n)
        target=ref['measurements'][i]
        xt=transform(x[test],moments)
        pred=scores(features(xt)['spectrum'],par).argmax(1)
        need(digest(xt)==target['input']and digest(pred.astype('<i8'))==target['spectrum']['out'],'predictions')
        fields=[u,sd,*par]
        payload=b''.join(v.astype('<f8').tobytes(order='C')for v in fields)
        frame=struct.pack('<4sBBBBII',b'SHR1',task,i,folds,c,144,len(payload))+payload
        meta=dict(task=task,fold=i,bytes=len(frame),sha256=sha(frame),windows=len(pred),
                  hits=int(np.sum(pred==y[test])),residual=residual,output=digest(pred.astype('<i8')))
        yield frame,meta


def bundle(folder,sports,motion,ref):
    folder=Path(folder)
    folder.mkdir()
    all_data=b''
    manifest=[]
    for v,(src,stem)in enumerate([(sports,'sports'),(motion,'motion')],1):
        for frame,meta in frames(v,src,Path(ref)/(stem+'_direct.json')):
            meta.update(offset=len(all_data))
            manifest.append(meta)
            all_data+=frame
        name=f'v{v}.bin'
        bundle=dict(name=name,bytes=len(all_data),sha256=sha(all_data),frames=manifest,
            pieces=[sha(all_data[k:k+16384]) for k in range(0,len(all_data),16384)])
        with open(folder/name,'xb')as out:
            out.write(all_data)
        with open(folder/(name+'.json'),'x')as out:
            json.dump(bundle,out,indent=1,sort_keys=True,allow_nan=False)
        print(name,len(all_data),sha(all_data),len(bundle['pieces']),flush=True)


if __name__=='__main__':
    bundle(*sys.argv[1:])
