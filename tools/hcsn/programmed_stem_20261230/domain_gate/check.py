"""Independent distance and rank checks. No class labels are needed."""
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode=True
import numpy as np
from scipy.spatial.distance import cdist
from domain import AUTHORITY, HERE, check, sha, t
from evaluate import CAL, Recognizers, args, digest_indices, external, suite


def independent(x, f, bank, reps):
    """Direct squared coordinate differences, independent of matrix-product ranking."""
    groups=[]
    for pos in range(0,len(x),128):
        z=x[pos:pos+128].astype(float).reshape(-1,64)
        d=cdist(z,bank.reshape(-1,64),metric="sqeuclidean")
        raw=d.min(1)/(64*16*16)
        h=.5*cdist(f[pos:pos+128],reps,metric="sqeuclidean").min(1)
        level=(16-z.max(1)+z.min(1))/16
        groups.append(np.column_stack((raw,h,level)))
    return np.vstack(groups)


def observation_checks(model, x):
    tiny=np.zeros((8,8))
    tiny[1,2]=1e-20
    invalid=np.stack([np.zeros((8,8)),np.ones((8,8))*16,np.ones((8,8))*np.nan,
                      np.ones((8,8))*np.inf, x[0]-1.,x[1]+32.,tiny])
    combined=np.concatenate([x[:3],invalid,x[3:6]])
    result=model.advice(combined)
    check(all(rec["authority"]==AUTHORITY for rec in result))
    for r in result[3:10]:
        check(not r["accepted"] and set(r["digits"].values())=={None})
    check(result[:3]+result[10:]==model.advice(x[:6]))
    count=0
    for z in (x[:0],x[:2,1:,:],x[:1].astype(bool),x[:1].astype(str),None,x.reshape(-1,64)):
        try:
            model.advice(z)
        except ValueError:
            count+=1
    check(count==6)
    sample=model.advice(x[:128])
    idx=next(i for i,r in enumerate(sample) if r["accepted"])
    replay=model.advice(np.stack([x[idx],x[idx].copy()]))
    check(replay[0]==replay[1]==sample[idx] and replay[0]["authority"]==AUTHORITY)
    return dict(mixed_row_rejections=len(invalid), malformed_batch_rejections=count,
                valid_neighbors_unchanged=True, identical_pixel_replay_equal=True,
                identical_pixel_replay_accepted=True, all_action_authorities=AUTHORITY)


def run(data,heads,child):
    model=Recognizers(data,heads,child)
    records=json.loads((HERE/"RESULTS.json").read_bytes())
    check(records["script_sha256"]==sha((HERE/"evaluate.py").read_bytes()))
    cal=json.loads((HERE/"CALIBRATION.json").read_bytes())
    train=t.sensor((data/"optdigits.tra").read_bytes(),3823)
    ids=np.array(sorted(range(3823),key=lambda i:hashlib.sha256(("optical-domain-v1/%d"%i).encode()).digest()))
    check(np.array_equal(train[ids[:3000]],model.gate.ref))
    a=train[ids[:3000]]
    reps=t.embed(a,"clock")
    z=train[ids[3000:]]
    recal=independent(z,t.embed(z,"clock"),a,reps)
    worst=abs(np.sort(recal,axis=0)-model.gate.cdf.T).max(0)
    check(worst.max()<5e-14)
    limits=np.partition(recal,len(z)-13,axis=0)[len(z)-13]
    check(abs(limits-cal["joint_score_limits"]).max()<5e-14)
    # If score ties cross a cutoff, all rows with the tied score are on the accepted side.
    accept=(recal<=limits).all(1)
    for j in range(3):
        tail=1+(recal[:,j]>=limits[j]).sum()
        above=1+(recal[:,j]>limits[j]).sum()
        check(tail>=14 and above<=13)
    opt=t.sensor((data/"optdigits.tes").read_bytes(),1797)
    ext=external.sample((data/"semeion.data").read_bytes())
    sem=16*(external.overlap(8)@ext@external.overlap(5).T)
    independent_reports={}
    for key,x in (("optdigits",opt),("semeion",sem)):
        # Separately recomputed normalization and direct distance cutoff.
        f=t.embed(x,"clock")
        value=independent(x,f,a,reps)
        mask=np.all(value<=limits,axis=1)
        reference=records[key]
        check(digest_indices(mask)==reference["primary_mask_sha256"])
        perm=np.random.default_rng(99221).permutation(len(x))
        for part in np.array_split(perm,13):
            active=model.gate.assess(x[part])[0]["joint"]
            check(np.array_equal(active,mask[part]))
        independent_reports[key]=dict(n=len(x),accepted=int(mask.sum()),identical_in_13_batches=True,
                                      identical_independent_mask=True,
                                      exact_pixel_overlap_full_support=int((cdist(x.reshape(len(x),64),
                                            train.reshape(len(train),64),"sqeuclidean").min(1)==0).sum()))
    anomalies={}
    for name,arr in suite().items():
        active=model.gate.assess(arr)[0]["joint"]
        check(digest_indices(active)==records["noise"][name]["primary_mask_sha256"])
        anomalies[name]=dict(accepted_indices=np.flatnonzero(active).tolist(),
                             distinct_accepted=len({u.tobytes() for u in arr[active]}))
    return dict(scope="unlabelled independent rank and ingress checks", calibration=CAL,
                split_disjoint=True, calibration_row_count=len(z), reference_row_count=len(a),
                direct_score_max_abs_diff=worst.tolist(),
                calibration_self_accepts_for_diagnostics_only=int(accept.sum()),
                checks=independent_reports,noise=anomalies,ingress=observation_checks(model,opt),
                sources={p:sha((HERE/p).read_bytes()) for p in ["RESULTS.json","check.py"]})


if __name__=="__main__":
    print(json.dumps(run(**args()),sort_keys=True,indent=2,allow_nan=False))
