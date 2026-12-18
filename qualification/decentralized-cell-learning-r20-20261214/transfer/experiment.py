"""Testing whether direct row updates transfer from isolated inputs to compositions."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from tiny import Tiny, legacy, D, IDS, np, sha
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
import argparse, sys, json
sys.path.insert(0,str(D.parent/'telecom'))
from world import Suite, ACTIONS, observe, act
from repair import features
from shift import training,inject,SETS
from run import reference

def editable(h,desired,w,protect):
    # Orthogonal right-nullspace of protected representations.
    if protect is None:
        z=np.eye(w.shape[0])
    else:
        _,s,v=np.linalg.svd(protect,full_matrices=True)
        z=v[(s>s[0]*1e-12).sum():].T
    d,_,rank,s=np.linalg.lstsq(h@z,desired-h@w,rcond=1e-12)
    return w+z@d,dict(rank=int(rank),condition=float(s[0]/s[rank-1]),change_l2=float(np.linalg.norm(d)))

def affine(x):
    return np.column_stack([x,np.ones(len(x))])

def axes(h):
    return np.vstack([h[1:]-h[0],h[0]])

def drift(before,after):
    prompts=[legacy(' '.join(a)) for a in product(('Give','Write','Send','Output'),
        ('the','one','only','a'),('digit zero.','zero.','number 0.','0.'))]
    totals=Counter()
    for s in prompts:
        t=before.ids(s)
        assert not set(t)&set(IDS)
        assert np.array_equal(before.features([t]),after.features([t]))
        pre=before.features([t])@before.embedding.T
        post=after.features([t])@after.embedding.T
        old=[int(pre.argmax()),int((before.features([t+[18]])@before.embedding.T).argmax())]
        new=[int(post.argmax()),int((after.features([t+[18]])@after.embedding.T).argmax())]
        totals.update(total=1,changed=int(old!=new),parent=int(old==[18,1]),child=int(new==[18,1]),
                      broken=int(old==[18,1] and new!=old),first_changed=int(old[0]!=new[0]))
    # Changed embedding rows can also appear as an input, outside this protocol.
    z=[[a,4] for a in IDS]
    return {**totals,'tied_input_changes':int((abs(before.features(z)-after.features(z)).max(1)>1e-12).sum())}

def data(s):
    keys=[];z=[]
    for split in ['test','extra']:
        for k in s.groups[split]:
            for tag,mods in [('original',()),('joint',SETS[s.goal(k)[0]])]:
                f=features(s.goal(k),observe(inject(s,k,mods)))
                z.append(tuple(f.values()))
                keys.append((split+'/'+tag,k,mods))
    return np.array(z,int),keys

def score(s,x,keys,pred,oracle):
    results=defaultdict(Counter)
    calls=0
    for i,(label,k,mods) in enumerate(keys):
        ref=reference(s,k)
        cache={}
        for name,scores in pred.items():
            seq=tuple(ACTIONS[j] for j in np.flatnonzero(scores[i]>0)
                if ACTIONS[j]!='enable_roaming' or x[i,14])
            if not x[i,19] or x[i,20] or len(seq)>12:seq=()
            if seq not in cache:
                w=inject(s,k,mods)
                for v in seq:act(w,v)
                cache[seq]=int(s.score(w,k))
                calls+=1
            done=cache[seq]
            extra=set(seq)-set(ref)
            results[label+'/'+name].update(total=1,success=done,clean=int(done and not extra),extra=len(extra),
                  agree=int(np.array_equal(scores[i]>0,oracle[i]>0)),writes=len(seq))
    return dict(unique_sims=calls,metrics=results)

def main(a):
    s=Suite(a.repo)
    target=np.array(json.loads((D.parent/'telecom/evidence/consensus.json').read_bytes())['full'])/2
    train,y=training(s,True)
    x,keys=data(s)
    demo=np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])
    oracle=affine(x)@target
    predictions={'source':oracle}
    transfers={}
    for arm in ('parent','candidate'):
        t=Tiny(a.root,arm)
        print(arm,t.check(),flush=True)
        basis=t.encode(demo)
        w=t.embedding[IDS].T
        anchor=t.old()
        h=t.encode(x)
        hx=t.encode(train)
        predictions[arm+'_frozen']=h@w
        for method in ('basis','unprotected','train205','random'):
            design,goal=basis,affine(demo)@target
            if method=='train205':design,goal=hx,affine(train)@target
            if method=='random':design=np.random.default_rng(301).normal(size=basis.shape)
            par,info=editable(design,goal,w,None if method=='unprotected' else anchor)
            raw=t.patch(par.T)
            child=Tiny(a.root,arm,raw)
            w32=child.embedding[IDS].T
            name=arm+'_'+method
            exact=affine(x)@axes(design) if method=='random' else h
            predictions[name]=exact@w32
            if method=='basis':
                predictions[arm+'_pooled']=affine(x)@axes(basis)@w32
                # The maximum affine perturbation on the cube occurs at a vertex.
                diff=axes(basis)@w32-target
                lo=diff[-1]+np.minimum(0,diff[:-1]).sum(0)
                hi=diff[-1]+np.maximum(0,diff[:-1]).sum(0)
                info.update(cube_max_abs=float(max(abs(lo).max(),abs(hi).max())))
            info.update(checkpoint_sha256=sha(raw),original_sha256=sha(t.raw),
                edited_entries=int((w32!=w).sum()),norm_before=float(np.linalg.norm(w)),
                fit_error=float(abs(design@w32-goal).max()),
                anchor_error=float(abs(anchor@(w32-w)).max()),
                old_choices=(anchor@child.embedding.T).argmax(1).tolist(),drift=drift(t,child),
                change_in_features=float(abs(child.encode(demo)-basis).max()))
            transfers[name]=info
            print(name,info['fit_error'],info['anchor_error'],info['drift']['broken'],flush=True)
            if a.emit is not None:
                a.emit.mkdir(exist_ok=True,parents=True)
                with (a.emit/(name+'.safetensors')).open('xb') as f:f.write(raw)
    d=dict(transfers=transfers,**score(s,x,keys,predictions,oracle))
    a.out.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('root',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--emit',type=Path)
    main(p.parse_args())
