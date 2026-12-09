"""Fits downstream categorical kernel regressors from allowed public inputs and sampled FIT/DEV labels."""
import math
from fractions import Fraction

import numpy as np

from base import ARMS, D, HS, HNAME, OUT, Q, chk, dyadic, inputs_manifest, read, sha, write

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def make_projector(public_audio, train):
    views=public_audio["views"];assignment=public_audio["group_view"]
    donors=list(dict.fromkeys(assignment[int(i)] for i in train))
    origin=donors[0]
    def raw(u):
        v=views[u];return [Q(x,v["d"]) for x in v["samples"]]+[Q(v["mask"])]
    o=raw(origin)
    donors=donors[1:]
    # Only FIT views enter these covariance calculations, rank decisions and directions.
    dirs=[[x-b for x,b in zip(raw(i),o)] for i in donors]
    n=len(donors);G=[[dot(a,b) for b in dirs] for a in dirs]
    def inner(a,b):
        return sum(x*y*G[i][j] for i,x in enumerate(a) if x for j,y in enumerate(b) if y)
    axes=[];norm=[];kept=[]
    for i in range(n):
        unit=[Q(int(i==j)) for j in range(n)]
        a=unit.copy()
        for ax,l in zip(axes,norm):
            c=inner(unit,ax)/l
            a=[v-c*z for v,z in zip(a,ax)]
        s=inner(a,a);chk(s>=0,"Invalid Gram span")
        if s:axes.append(a);norm.append(s);kept.append(donors[i])
    chk(len(axes)<=8,"Public source has not fit in declared dimension")
    def transform(indices):
        scores={}
        for i in indices:
            view=assignment[int(i)]
            if view in scores:continue
            z=[x-b for x,b in zip(raw(view),o)]
            prods=[dot(z,g) for g in dirs]
            scores[view]=[dot(prods,ax)/a for ax,a in zip(axes,norm)]
        return [scores[assignment[int(i)]] for i in indices]
    return transform,norm,{"fit_view_ids":[origin]+donors,"basis_view_ids":kept,"rank":len(axes),"padding":8-len(axes),"weights":list(map(str,norm)),
                           "basis_coefficients":[list(map(str,row)) for row in axes],"origin":origin}

def residual_distances(train_q, query_q, norm):
    unique_t=list(dict.fromkeys(tuple(a) for a in train_q))
    unique_q=list(dict.fromkeys(tuple(a) for a in query_q))
    ti={row:i for i,row in enumerate(unique_t)}
    qi={row:i for i,row in enumerate(unique_q)}
    mat=np.array([[float(sum(w*(x-y)**2 for w,x,y in zip(norm,a,b))) for b in unique_t] for a in unique_q])
    return mat[np.ix_([qi[tuple(a)] for a in query_q],[ti[tuple(b)] for b in train_q])]


def labels(pub,outer,rep,role,expected):
    rows=read(pub/f"{role}-{outer}-{rep}.json")
    chk([r["group"] for r in rows]==list(expected),"Label file includes wrong role or order")
    out=[]
    for r in rows:
        counts=np.bincount(r["draws"],minlength=64)
        chk(len(r["draws"])==16 and counts.tolist()==r["counts"],"External panel count mismatch")
        out.append(counts/16.0)
    return np.asarray(out)

def projected_context_dist(a,b):
    result=np.empty((len(a),len(b)))
    for i,x in enumerate(a):result[i]=np.sum((x-b)**2,axis=1)
    return result

def probability(metric,wx,observed,h,fitprior):
    if h==float("inf") or metric is None:
        return np.broadcast_to(fitprior,(len(metric) if metric is not None else 1,64)).copy()
    logw=np.log(wx)[None,:]-metric/(2*h*h)
    rel=np.exp(logw-np.max(logw,axis=1,keepdims=True))
    ans=(rel/rel.sum(axis=1,keepdims=True))@observed
    return np.stack([dyadic(p) for p in ans])

def score_dev(x,c,k,mass):
    p=x.astype(np.float64)/D
    loss=np.sum((p@k)*(p-2*c),axis=1)
    return math.fsum(float(w*z) for w,z in zip(mass,loss))/math.fsum(map(float,mass))

def main():
    pub=OUT/"allowed-inputs"; dest=OUT/"frozen-predictions";dest.mkdir()
    pre=read(pub/"INPUT_MANIFEST.json")
    chk(inputs_manifest(pub)==pre["files"],"Permitted training input bytes changed")
    rows=read(pub/"PUBLIC_GROUPS.json");aud=read(pub/"PUBLIC_AUDIO.json")
    K=np.load(pub/"OUTPUT_KERNEL.npy");ctx={k:np.load(pub/(k+".npy")) for k in ("initial","final")}
    chk(K.shape==(64,64) and all(x.shape==(560,32) for x in ctx.values()),"Input geometry shape mismatch")
    prior=np.array([float(Q(*map(int,r["p"]))) for r in rows]);fold=np.array([r['fold'] for r in rows])
    probs=np.empty((4,len(ARMS),560,64),dtype=np.int64);seen=np.zeros_like(probs[:,:,:,0],dtype=bool)
    choices=[];folds=[]
    for outer in range(5):
        ti=np.flatnonzero((fold!=outer)&(fold!=(outer+1)%5));di=np.flatnonzero(fold==(outer+1)%5);ei=np.flatnonzero(fold==outer)
        chk(set(ti).isdisjoint(di) and set(ti).isdisjoint(ei) and set(di).isdisjoint(ei) and len(ti)+len(di)+len(ei)==560,"FIT/DEV/TEST overlap")
        wx=prior[ti];wx=wx/math.fsum(map(float,wx))
        project,norm,metadata=make_projector(aud,ti)
        at=project(ti);ad=project(di);ae=project(ei)
        dv_audio=residual_distances(at,ad,norm);te_audio=residual_distances(at,ae,norm);tt_audio=residual_distances(at,at,norm)
        # Sum_{ij} w_i w_j d^2 is twice the variance under the FIT prior.
        audio_scale=float(wx@(tt_audio@wx))
        scales={}; dist={}
        for sn,z in ctx.items():
            zt=z[ti]
            dv=projected_context_dist(z[di],zt);ts=projected_context_dist(z[ei],zt)
            # Compute the original representation variance using only public FIT vectors.
            mean=wx@zt;twice=2*float(wx@np.sum((zt-mean)**2,axis=1))
            for dim in (32,40):
                name=f"{sn}_{dim}";aug=dim==40
                scale=twice+(audio_scale if aug else 0.0);scales[name]=scale
                if scale==0:dist[name]=(None,None)
                else:dist[name]=((dv+(dv_audio if aug else 0))/scale,(ts+(te_audio if aug else 0))/scale)
        folds.append({"outer":outer,"fit_groups":ti.tolist(),"dev_groups":di.tolist(),"test_groups":ei.tolist(),"fit_landmarks":metadata,"twice_FIT_variance":scales})
        for rep in range(4):
            f=labels(pub,outer,rep,"FIT",ti);v=labels(pub,outer,rep,"DEV",di)
            baseline=dyadic(wx@f); probs[rep,0,ei,:]=baseline;seen[rep,0,ei]=True
            for a,name in enumerate(ARMS[1:],1):
                dv,ts=dist[name]
                scores=[]
                for h in HS:
                    vals=np.broadcast_to(baseline,(len(di),64)) if dv is None else probability(dv,wx,f,h,baseline)
                    scores.append(score_dev(vals,v,K,prior[di]))
                best=min(range(8),key=lambda k:(scores[k],-k))
                pred=np.broadcast_to(baseline,(len(ei),64)) if ts is None else probability(ts,wx,f,HS[best],baseline)
                chk((pred>=0).all() and (pred.sum(axis=1)==D).all(),"Nonprobability")
                probs[rep,a,ei,:]=pred;seen[rep,a,ei]=True
                choices.append({"outer":outer,"replicate":rep,"arm":name,"scores":list(map(float,scores)),"selected_index":best,"selected_h":HNAME[best]})
    chk(seen.all() and len(choices)==80 and np.all(probs.sum(axis=3)==D),"Inconsistent fitted endpoints")
    np.save(dest/"PREDICTIONS.npy",probs,allow_pickle=False)
    write(dest/"CHOICES.json",choices);write(dest/"MODELS.json",folds)
    pins={p.name:sha(p) for p in dest.iterdir() if p.is_file()}
    write(dest/"PREDICTIONS_SEALED.json",{"status":"sealed_before_TEST_target_readback_or_delivery","preparation_manifest_sha256":sha(pub/"INPUT_MANIFEST.json"),"file_sha256":pins,"models_selected":80,"fit_priors":20,"condition_distributions":11200,"dyadic_denominator":D,"test_target_distribution_reads_by_learner":0,"complete_source_prior_used_as_output_baseline":False})
if __name__=="__main__":main()
