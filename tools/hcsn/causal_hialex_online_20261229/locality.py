"""Additional retrospective controls. These comparisons were chosen after reading RESULTS."""
import argparse
import json
from pathlib import Path
import numpy as np
from corpus import streams,GROUP_NAMES
from local import HERE,FADING,need
from editor import ordinary,policies,METHODS

ARMS=('warm_online','reset_online','warm_fade','reset_fade','direct_fade','drop_name_fade',
      'drop_name_online','drop_extended_fade','no_role_decay')


def controls(roles,p):
    n=len(p)
    m=n//2
    # Match stored physical head and equivalent authored table. Remove the
    # name expert outright to avoid duplicating the half16 prior.
    warm=policies(p,roles)
    cold=np.concatenate([policies(t[None],r[None]) for t,r in zip(p,roles,strict=True)])
    need(np.array_equal(warm[:1],cold[:1]),'first-window equivalence')
    shorter=policies(p[:,:,:1,:-1],roles)
    plain=policies(p[:,:,:1,:5],roles)
    unconditional=ordinary(p[:,:,0].reshape(n*320,-1),rho=FADING).reshape(n,320)
    probs=np.stack((ordinary(warm[:,:,0],axis=1),ordinary(cold[:,:,0],axis=1),
          warm[:,:,0,3],cold[:,:,0,3],warm[:,:,1,3],shorter[:,:,0,3],
          ordinary(shorter[:,:,0],axis=1),plain[:,:,0,3],unconditional),axis=-1)
    need(np.isfinite(probs).all() and probs.min()>0 and probs.max()<=1.,'positive law')
    return -np.log(probs[m:])


def compare(x):
    need(len(x)>1 and x.shape[1:]==(len(ARMS),),'file summary')
    rows={}
    for a,arm in enumerate(ARMS):
        base=0 if arm.endswith('online') else 2
        diff=x[:,a]-x[:,base]
        rows[arm]=dict(nats=float(x[:,a].mean()),reference=ARMS[base],
                       minus_reference=float(diff.mean()),wins_for_reference=int((diff>1e-10).sum()),
                       losses_for_reference=int((diff< -1e-10).sum()),
                       minimum_delete=float((diff.sum()-diff.max())/(len(diff)-1)))
    return rows


def run(dev,source,temporary):
    original=json.loads((HERE/'RESULTS.json').read_bytes())['groups']
    data={g:[] for g in GROUP_NAMES}
    for i,(g,blob,blocks) in enumerate(streams(dev,source)):
        with np.load(temporary/f'{i:02}.npz',allow_pickle=False) as f:
            need(str(f['group'])==g and str(f['blob'])==blob and len(f['p'])==len(blocks),'identity')
            losses=controls(f['roles'],f['p'])
        old=original[g]['files'][len(data[g])]
        need(old['blob']==blob,'old file')
        output=dict(whole=losses.mean((0,1)),tail=losses[:,256:].mean((0,1)),
                    initial=losses[:,:64].mean((0,1)))
        for key in ('whole','tail'):
            for idx,method in ((0,'online'),(2,'role_decay')):
                need(abs(output[key][idx]-old[key][METHODS.index(method)])<1e-11,'prior path')
        data[g].append(dict(blob=blob,**{k:v.tolist() for k,v in output.items()}))
    return dict(arms=ARMS,scope='additional post hoc controls',groups={
          g:dict(files=files,**{key:compare(np.array([x[key] for x in files]))
               for key in ('whole','initial','tail')}) for g,files in data.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('dev','source','temporary'):parser.add_argument(name,type=Path)
    a=parser.parse_args()
    print(json.dumps(run(a.dev,a.source,a.temporary),indent=2,sort_keys=True,allow_nan=False))
