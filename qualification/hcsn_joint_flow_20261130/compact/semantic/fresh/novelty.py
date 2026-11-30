"""Descriptive robustness check. Novel positives only; leave candidate competition intact."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent
def read(n):return np.load(H/n)
t=read('train_dev.npz');train={r.tobytes() for r in t['captions'][t['owners']<2048].astype(np.int16)}
f=read('novel_features.npz');tokens=[r.tobytes() for r in f['captions'].astype(np.int16)]
seen=np.array([r in train for r in tokens]);counts={}
descriptors=[]
for n in ('train_dev.npz','previous_features.npz','cache_disjoint_features.npz','novel_features.npz'):
    with read(n) as source:descriptors.extend(a.tobytes() for a in source['images'])
assert len(set(descriptors))==len(descriptors)==4864
pack=read('novel_full_rank.npz');owner=read('novel_labels.npz')['owners'];req=pack['req'];target=pack['target']
ap=argparse.ArgumentParser();ap.add_argument('--semantic',type=Path,default=H.parent);op=ap.parse_args()
policy_path=op.semantic/'local_calibration_seal.json'
assert hashlib.sha256(policy_path.read_bytes()).hexdigest()=='cb562b78e33eb9774d20da0c8aa72c6c0c13d03010ba932aee6d2bdfe5c3aba9'
pol=json.loads(policy_path.read_text())['seeds']
selected={(s,k):pol[str(s)]['chosen'][f'equity_k{k}']['strength'] for s in (17,41,73) for k in (1,5)}
for tag in ('bilateral','equity_k1','equity_k5'):
    vals=[]
    for s in (17,41,73):
        key=f'{s}__{tag}' if tag=='bilateral' else f'{s}__{tag}_{selected[s,int(tag[-1])]}'
        q,c,v=[pack[key+'_'+a] for a in 'qcv']
        for j,i in enumerate(req):
            mask=q==j;vs=v[mask];docs=c[mask];good=(owner[docs]==i)&~seen[docs]
            if not good.any():vals.append(0.);continue
            l=vs[good].max();eq=vs==l;above=int((vs>l).sum());n=int(eq.sum());p=int((good&eq).sum());draw=max(0,min(n,5-above))
            vals.append(1. if n-p<draw else float(1-np.prod([(n-p-k)/(n-k) for k in range(draw)])))
    counts[tag]=float(np.mean(vals))
out=dict(cumulative_unique_visual_descriptors=len(set(descriptors)),official_new_captions=len(tokens),unique_encoded_captions=len(set(tokens)),new_caption_tokens_repeating_a_training_caption=int(seen.sum()),supplied_repeating_training_tokens=int(seen[target].sum()),alternative_annotations_repeating_training_tokens=int(seen[np.isin(owner,req)&~np.isin(np.arange(len(owner)),target)].sum()),novel_positive_only_r5=counts)
print(json.dumps(out,indent=2))
