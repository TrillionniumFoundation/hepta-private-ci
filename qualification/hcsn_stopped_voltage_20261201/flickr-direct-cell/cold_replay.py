"""Cold-load all weights and score by original gallery index, resolving ties explicitly."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from direct_cell import ARMS,Prices,features,project,sha
from linear_cca import PAIRS,SEEDS,inputs


def independent_rows(q,g,role):
    gen=np.random.default_rng(93214+len(g))
    priority=np.empty(len(g),int);priority[gen.permutation(len(g))]=np.arange(len(g))
    targets={"it":lambda i:5*i[:,None]+np.arange(5),"ia":lambda i:5*i[:,None]+np.arange(5),
             "ti":lambda i:i[:,None]//5,"ai":lambda i:i[:,None]//5,
             "at":lambda i:i[:,None],"ta":lambda i:i[:,None]}
    parts=[]
    for start in range(0,len(q),128):
        indices=np.arange(start,min(start+128,len(q)))
        target=targets[role](indices)
        score=q[indices] @ g.T
        target_scores=np.take_along_axis(score,target,axis=1)
        high=target_scores.max(1)
        tie=np.where(target_scores==high[:,None],priority[target],len(g)+1).min(1)
        rank=1+(score>high[:,None]).sum(1)+((score==high[:,None])&(priority<tie[:,None])).sum(1)
        nll=logsumexp(score/np.float32(.15),axis=1)-logsumexp(target_scores/np.float32(.15),axis=1)
        parts.append(np.column_stack([rank==1,rank<=10,1./rank,nll]))
    return np.concatenate(parts).reshape(1000,-1,4).mean(1)


def main(carrier,folder):
    metadata=json.loads((folder/"results.json").read_text())
    assert sha(folder/"training_seal.json")==metadata["training_seal_sha256"]
    seal=json.loads((folder/"training_seal.json").read_text())
    views=inputs(carrier);prices=Prices();replays={}
    for seed in SEEDS:
        for arm in ARMS:
            key=f"{seed}-{arm}";path=folder/f"weights-{key}.npz"
            assert sha(path)==seal["weight_hashes"][key]
            encoded=[]
            with np.load(path) as model:
                for j,(v,(lo,hi)) in enumerate(zip(views,[(7000,8000),(35000,40000),(35000,40000)])):
                    wp=[model[f"{field}_{j}"] for field in ["input_mean","input_scale","projection"]]
                    m,_=features(project(v[lo:hi],wp),arm,prices)
                    z=(m-model[f"cca_mean_{j}"]) @ model[f"cca_coef_{j}"]
                    encoded.append((z/np.maximum(np.linalg.norm(z,axis=1,keepdims=True),1e-12)).astype("f4"))
            held=folder/f"held-{key}.npz";assert sha(held)==metadata["runs"][key]["held_sha256"]
            with np.load(held) as archive:
                errors=[np.max(abs(independent_rows(encoded[a],encoded[b],r)-archive[r]),axis=0) for r,a,b in PAIRS]
            replays[key]=np.max(errors,axis=0).tolist()
    total=np.max(list(replays.values()),axis=0)
    assert np.all(total[:3]<1e-12) and total[3]<1e-5
    report=dict(arms=len(replays),directions=6,photos=1000,max_errors=total.tolist(),per_arm_max_errors=replays)
    (folder/"cold_replay.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("carrier",type=Path);p.add_argument("output",type=Path)
    opts=p.parse_args();main(opts.carrier,opts.output)
