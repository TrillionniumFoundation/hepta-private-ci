"""Compare direct fits to the frozen paired terminal, with the photo as the unit."""
import hashlib
import json
from pathlib import Path
import numpy as np
from linear_cca import PAIRS, SEEDS, rank


def load(path, sha):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha: raise ValueError("Hash mismatch")
    with np.load(path,allow_pickle=False) as arr:
        scores=np.stack([arr[key] for key,_,_ in PAIRS])
    if scores.shape!=(6,1000,4):raise ValueError("Invalid score shape")
    return scores.mean(0)


def reference_ranks():
    # Make many exact ties and compare all supported labels to explicit stable sorting.
    rng=np.random.default_rng(28)
    for role,_,_ in PAIRS:
        nq=8 if role[0]=='i' else 40;ng=8 if role[1]=='i' else 40
        q=rng.integers(-1,2,size=(nq,4)).astype(np.float32)
        g=rng.integers(-1,2,size=(ng,4)).astype(np.float32)
        sim=q@g.T
        perm=np.random.default_rng(93214+ng).permutation(ng)
        ref=[]
        for row in range(nq):
            ordered=perm[np.argsort(-sim[row,perm],kind='stable')]
            good=(row==ordered//5) if nq<ng else (row//5==ordered) if nq>ng else (row==ordered)
            idx=int(np.flatnonzero(good)[0])+1
            ref.append((idx==1,idx<=10,1/idx))
        assert np.allclose(np.array(ref).reshape(8,-1,3).mean(1),rank(q,g,role,8)[:,:3],atol=1e-14)


def run(directory, terminal):
    reference_ranks()
    meta=json.loads((directory/'results.json').read_text())
    seal=json.loads((terminal/'VERIFIED.json').read_text())['metrics']
    direct={s:load(directory/f'held-{s}.npz',meta['runs'][str(s)]['array_sha256']) for s in (*SEEDS,'all')}
    arms={}
    for a in ('full','noprice','lif','attention'):
        arms[a]=np.mean([load(terminal/f'{s}-{a}'/'held-s6120.npz',seal[f'{s}-{a}/s6120']['array_sha256']) for s in SEEDS],axis=0)
    rng=np.random.default_rng(20261201)
    comparisons={}
    for a,v in arms.items():
        diff=(v-direct['all'])
        boots=np.concatenate([diff[rng.integers(0,len(v),(200,len(v)))].mean(1) for _ in range(50)])
        comparisons[a]=dict(mean=diff.mean(0).tolist(),interval95=np.quantile(boots,[.025,.975],axis=0).tolist())
    return dict(score_order=['R1','R10','MRR','NLL'],all_pairs=direct['all'].mean(0).tolist(),
             limited_pairs=np.mean([direct[s] for s in SEEDS],axis=(0,1)).tolist(),
             terminal_minus_all_pairs=comparisons,stable_tie_checks=6,bootstrap_photos=1000,bootstrap_samples=10000)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('terminal',type=Path)
    print(json.dumps(run(Path(__file__).resolve().parent,p.parse_args().terminal),indent=2))
