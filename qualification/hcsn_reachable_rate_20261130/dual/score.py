"""Score every held gallery item, with query and gallery roles exchanged."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


def normalize(scores):
    centered=scores.astype(np.float64)-scores.mean(axis=1,keepdims=True,dtype=np.float64)
    norms=np.linalg.norm(centered,axis=1,keepdims=True)
    if (norms==0).any(): raise ValueError('undefined semantic cosine')
    return centered/norms


def direction(similarity,query,gallery):
    classes=np.arange(10)
    aps=np.empty(len(query));hits=np.empty(len(query),dtype=bool)
    for i in range(0,len(query),128):
        batch=similarity[i:i+128]
        idx=np.argsort(-batch,axis=1,kind='stable')
        match=gallery[idx]==query[i:i+len(batch),None]
        hits[i:i+len(batch)]=match[:,0]
        prec=np.cumsum(match,axis=1)/np.arange(1,len(gallery)+1)
        aps[i:i+len(batch)]=(prec*match).sum(1)/match.sum(1)
    ap=np.array([aps[query==c].mean() for c in classes])
    hit=np.array([hits[query==c].mean() for c in classes])
    return dict(macro_ap=float(ap.mean()),macro_top1=float(hit.mean()),
                per_class_ap=ap.tolist(),per_class_top1=hit.tolist())


def main(path,output):
    methods=['raw','projected','tanh','off','american_put']
    methods += [prefix+str(seed) for prefix in ('rbf','attention') for seed in (71,137,263)]
    def get(key):return np.load(path/(key+'.npy'),allow_pickle=False)
    a=get('speech_labels');v=get('vision_labels')
    assert len(a)==2200 and len(v)==1797
    results={}
    for name in methods:
        start=time.perf_counter()
        s=get('speech_'+name);im=get('vision_'+name)
        similarity=normalize(s)@normalize(im).T
        sj=direction(similarity,a,v);ij=direction(similarity.T,v,a)
        results[name]=dict(speech_accuracy=float(np.mean(s.argmax(1)==a)),
                           vision_accuracy=float(np.mean(im.argmax(1)==v)),
                           speech_to_image=sj,image_to_speech=ij,
                           symmetric_macro_ap=(sj['macro_ap']+ij['macro_ap'])/2,
                           scoring_seconds=time.perf_counter()-start)
        print(name,results[name]['symmetric_macro_ap'],flush=True)
    groups={}
    for name in ['raw','projected','tanh','off','american_put','rbf','attention']:
        rows=[r for k,r in results.items() if k.startswith(name)]
        groups[name]={key:float(np.mean([r[key] for r in rows])) for key in
                      ('speech_accuracy','vision_accuracy','symmetric_macro_ap')}
        for key in ('speech_to_image','image_to_speech'):
            groups[name][key]={metric:float(np.mean([r[key][metric] for r in rows]))
                               for metric in ('macro_ap','macro_top1')}
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(path.glob('*.npy'))}
    out=dict(speech_queries=len(a),vision_queries=len(v),pairs=len(a)*len(v),groups=groups,
             results=results,prediction_sha256=hashes)
    output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
