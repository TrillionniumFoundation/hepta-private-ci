"""Rebuild the two fixed problems from original saved training inputs only."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import zipfile
import numpy as np
import exact_check as exact

ARCHIVES={
 "r2":"7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9",
 "r3":"03080d3d096b081f8f79547ebce5b83a63d8d31b82f4b2170f96758f1cea0982"}
TARGET_SEEDS=(12010000,12010004,12010007,12010010)
FEATURE_PINS={
 "hcsn":"d5230471f45a20cbfd483378275423b4cc172dc08f2712fe686110c760b38c9f",
 "ewma":"6409bba2237a88e5b73e4ac2a29cebb07581e4513d1d7fa3e98471a46e1a2e2f"}

def sha(raw): return hashlib.sha256(raw).hexdigest()
def sign(value): return 1 if value>0 else -1

def load(r2_path,r3_path):
    raw2,raw3=r2_path.read_bytes(),r3_path.read_bytes()
    if sha(raw2)!=ARCHIVES["r2"] or sha(raw3)!=ARCHIVES["r3"]:
        raise ValueError("Original archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw2)) as z2,zipfile.ZipFile(io.BytesIO(raw3)) as z3:
        training=z2.read("results/TRAIN_EPISODES.jsonl.gz")
        rawfields=z2.read("results/FIELDS.npz")
        prior_result=json.loads(z3.read("RESULTS.json"))
    if sha(training)!="4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea" or sha(rawfields)!="4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06":
        raise ValueError("Original training member identity mismatch")
    records=[json.loads(line) for line in gzip.decompress(training).splitlines()]
    if len(records)!=384 or any(r["split"]!="train" for r in records) or len({r["row_id"] for r in records})!=384:
        raise ValueError("Exactly the original 384 distinct training rows required")
    y=np.asarray([r["label"] for r in records],dtype="i1")
    if sha(y.tobytes())!="e6124dc23b2c946abc8929f04d2d722809a1bb8c1613f0ecbe692311e44fc99c":
        raise ValueError("Original label row order differs")
    problems=[]
    with np.load(io.BytesIO(rawfields),allow_pickle=False) as fields:
        metadata=json.loads(fields["metadata"].tobytes())
        if metadata["binding"]["protocol_commit"]!="cd00163976b05174ff207b935dad3917942df479":
            raise ValueError("Original prior source mismatch")
        for rep in ("hcsn","ewma"):
            h=np.asarray([r["features"][rep] for r in records],dtype="<f8")
            prior=np.array(fields[rep+"_prior"],copy=True)
            scale=np.asarray(prior_result["fitted"][rep]["rms"],dtype="<f8")
            if h.shape!=(384,24) or sha(h.tobytes())!=FEATURE_PINS[rep] or prior.shape!=(2,24) or prior.dtype!=np.dtype("<f4") or scale.shape!=(24,):
                raise ValueError("Fixed feature/prior/RMS dimensions or identities differ")
            if not all(np.isfinite(a).all() for a in (h,prior,scale)) or np.any(scale<=0):
                raise ValueError("Finite original stored inputs required")
            old_coeff=exact.coefficients(prior.tolist())
            old_scores=[sum((F(float(v))*w for v,w in zip(row,old_coeff)),F(0)) for row in h]
            old=[sign(v) for v in old_scores]
            if old!=[sign(r["scores"][rep+"_fast"]) for r in records]:
                raise ValueError("Prior and original baseline prediction differ")
            wrong=sorted({r["seed"] for i,r in enumerate(records) if r["kind"]=="static" and old[i]!=r["label"]})
            if tuple(wrong[:4])!=TARGET_SEEDS or len(wrong)!=19:
                raise ValueError("Predeclared first four wrong pairs differ")
            indices=[];signs=[];roles=[]
            for i,r in enumerate(records):
                if r["kind"] not in ("static","markov","forced"):
                    raise ValueError("Unexpected original family")
                if r["kind"]!="static":
                    if old[i]==r["label"]:
                        indices.append(i);signs.append(old[i]);roles.append("dynamic_original_correct")
                elif old[i]==r["label"]:
                    indices.append(i);signs.append(int(y[i]));roles.append("static_original_correct")
                elif r["seed"] in TARGET_SEEDS:
                    indices.append(i);signs.append(int(y[i]));roles.append("static_selected_repair")
            if [roles.count(k) for k in ("static_original_correct","dynamic_original_correct","static_selected_repair")]!=[90,234,8]:
                raise ValueError("Complete frozen protection/repair set differs")
            selected_ids=[records[i]["row_id"] for i,k in zip(indices,roles) if k=="static_selected_repair"]
            if set(selected_ids)!={2*s+j for s in TARGET_SEEDS for j in (0,1)}:
                raise ValueError("Both mirrors of each fixed target required")
            c,t=exact.rows(h[indices].tolist(),scale.tolist(),prior.tolist(),signs)
            # Floating data is only a solver proposal; the exact contract above
            # uses original dyadic H, S, prior and rational margin 1/10000.
            a=np.zeros((len(indices)+48,48),dtype="<f8")
            a[:len(indices),:24]=-np.asarray([[float(v) for v in row] for row in c])
            a[len(indices):len(indices)+24,:24]=np.eye(24)
            a[len(indices):len(indices)+24,24:]=-np.eye(24)
            a[len(indices)+24:,:24]=-np.eye(24)
            a[len(indices)+24:,24:]=-np.eye(24)
            b=np.concatenate((-np.asarray([float(v) for v in t]),np.zeros(48)))
            objective=np.concatenate((np.zeros(24),np.ones(24)))
            if a.shape!=(380,48) or not np.isfinite(a).all() or not np.isfinite(b).all():
                raise ValueError("Bounded finite solver proposal required")
            problems.append(dict(representation=rep,h=h,prior=prior,scale=scale,labels=y,
                old_predictions=old,indices=indices,signs=signs,roles=roles,
                row_ids=[records[i]["row_id"] for i in indices],all_row_ids=[r["row_id"] for r in records],
                kinds=[r["kind"] for r in records],c_exact=c,t_exact=t,a=a,b=b,objective=objective))
    return problems
