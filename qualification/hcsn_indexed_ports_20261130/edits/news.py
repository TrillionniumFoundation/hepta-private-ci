"""Twenty-topic date-held-out language-encoder editing with no post text exported."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import tarfile
import time
import zlib

import numpy as np
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve, solve, solve_triangular
from scipy.optimize import minimize

from cpu_replay import ROOT, SEEDS, bias, channels, pulse, ridge
from quadratic import square_transport

D=4096
K=20
LABELS=np.eye(K)
WORDS=re.compile(r"[a-z]{2,}")
QUOTES=re.compile(r"(^[>|])|writes:|wrote:|says:|said:|^In article|^Quoted from|^\[.*\]$")


def tokens(data):
    text=data.decode("latin1").replace("\r\n","\n")
    _,_,text=text.partition("\n\n")
    lines=text.strip().split("\n")
    for i in range(len(lines)-1,-1,-1):
        if not lines[i].strip().strip("-"):
            if i>0: lines=lines[:i]
            break
    return WORDS.findall(" ".join(x for x in lines if not QUOTES.search(x)).lower())


def corpus():
    p=ROOT/"20news-bydate.tar.gz"
    assert hashlib.sha256(p.read_bytes()).hexdigest()=="8f1b2514ca22a5ade8fbb9cfa5727df95fa587f4c87b786e15c759fa66d95610"
    tr_docs=set()
    splits=[]; census={}
    with tarfile.open(p,"r:gz") as tar:
        contents=[m for m in tar.getmembers() if m.isfile()]
        raw_files={m.name:tar.extractfile(m).read() for m in contents}
        names=sorted({m.name.split("/")[-2] for m in contents})
        assert len(names)==20
        for kind in ("train","test"):
            files=sorted([m for m in contents if "20news-bydate-"+kind+"/" in m.name],key=lambda m:m.name)
            seen=set();indices=[];data=[];ptr=[0];labels=[]
            empty=0;overlap=0;duplicate=0
            for m in files:
                words=tokens(raw_files[m.name])
                if not words:
                    empty+=1;continue
                digest=hashlib.sha256(" ".join(words).encode()).digest()
                if digest in seen:duplicate+=1;continue
                if kind=="test" and digest in tr_docs:overlap+=1;continue
                seen.add(digest)
                c=Counter(zlib.crc32(w.encode())%D for w in words)
                indices.extend(c);data.extend(c.values());ptr.append(len(data))
                labels.append(names.index(m.name.split("/")[-2]))
            mat=sparse.csr_matrix((np.array(data,float),indices,ptr),shape=(len(labels),D))
            splits.append((mat,np.array(labels)))
            census[kind]=dict(source=len(files),used=len(labels),empty=empty,
                              normalized_duplicate=duplicate,excluded_overlap=overlap)
            if kind=="train": tr_docs=seen
    return splits,names,census


def text_projection(train,test,base,seed):
    source=train[base].copy()
    df=np.bincount(source.indices,minlength=D)
    idf=np.log((1+len(base))/(1+df))+1
    def tfidf(counts):
        a=counts.copy().astype(float)
        a.data=1+np.log(a.data)
        a=a.multiply(idf).tocsr()
        norm=np.sqrt(np.asarray(a.power(2).sum(axis=1)).ravel())
        return a.multiply(1/np.maximum(norm,1e-15)[:,None]).tocsr()
    a,all_test=tfidf(train),tfidf(test)
    s=a[base]
    probe=np.random.default_rng(np.random.SeedSequence([809,seed])).normal(size=(D,80))
    q=np.linalg.qr(s@probe,mode="reduced")[0]
    q=np.linalg.qr(s@(s.T@q),mode="reduced")[0]
    _,_,right=np.linalg.svd((s.T@q).T,full_matrices=False)
    w=right[:64].T
    return a@w,all_test@w


def quadratic_fit(x,labs,rho):
    means=np.array([x[labs==k].mean(0) for k in range(K)])
    assert np.isfinite(means).all()
    residual=x-means[labs]
    pooled=residual.T@residual/len(x)
    common=(1-rho)*pooled+.25*np.eye(x.shape[1])
    solver=cho_factor(common)
    w=cho_solve(solver,means.T)
    b=-.5*(w.T*means).sum(1)
    raws=[];dirs=[]
    for k in range(K):
        z=residual[labs==k]
        _,s,vt=np.linalg.svd(z,full_matrices=False)
        keep=s>max(s[0],1)*1e-11
        u=(np.sqrt(rho/len(z))*s[keep,None])*vt[keep]
        raws.append(u)
        if rho:
            h=cho_solve(solver,u.T).T
            c=np.linalg.cholesky(np.eye(len(u))+h@u.T)
            b[k]-=np.log(np.diag(c)).sum()
            dirs.append(solve_triangular(c,h,lower=True))
    return common,means,w,b,raws,dirs


def gaussian_test(x,model):
    common,means,w,b,raws,dirs=model
    lin=x@w+b
    mapped=pulse(lin)-pulse(-lin)
    dense=[]
    for k,u in enumerate(raws):
        if dirs:
            mapped[:,k]+=.5*square_transport((x-means[k])@dirs[k].T).sum(1)
        chol=np.linalg.cholesky(common+u.T@u)
        z=solve_triangular(chol,(x-means[k]).T,lower=True)
        dense.append(-.5*(z*z).sum(0)-np.log(np.diag(chol)).sum())
    dense=np.column_stack(dense)
    err=np.max(np.abs((dense-dense[:,:1])-(mapped-mapped[:,:1])))
    assert err<1e-8 and np.array_equal(dense.argmax(1),mapped.argmax(1))
    return mapped,float(err)


def joint_fit(x,y,b0,w0):
    width=b0.shape[1]
    def loss(p):
        b=p[:b0.size].reshape(b0.shape);w=p[b0.size:].reshape(w0.shape)
        h,dl,dr=channels(x,b,"prices",True)
        e=h@w-y;db=b-b0;dw=w-w0
        val=.5*((e*e).sum()+.5*((dw*dw).sum()+(db*db).sum()))
        gh=e@w[:-1].T
        gb=x.T@(gh[:,:width]*dl+gh[:,width:]*dr)+.5*db
        gw=h.T@e+.5*dw
        return val,np.r_[gb.ravel(),gw.ravel()]
    r=minimize(loss,np.r_[b0.ravel(),w0.ravel()],jac=True,method="L-BFGS-B",
               options=dict(maxiter=200,ftol=1e-11,gtol=1e-6,maxcor=10))
    return r.x[:b0.size].reshape(b0.shape),r.x[b0.size:].reshape(w0.shape),bool(r.success)


def trial(tr,te,seed,rev):
    counts,y=tr;test_counts,yt=te
    old=np.arange(10)+(10 if rev else 0);new=np.setdiff1d(np.arange(K),old)
    rng=np.random.default_rng(seed);ids=np.arange(len(y))
    def sample(ls,n,ix):
        return np.concatenate([rng.choice(ix[y[ix]==c],min(n,np.sum(y[ix]==c)),False) for c in ls])
    base=sample(old,400,ids);inc=sample(new,16,ids);anc=sample(old,8,base)
    start=time.perf_counter_ns()
    raw,raw_test=text_projection(counts,test_counts,base,seed)
    feat_ms=(time.perf_counter_ns()-start)/1e6
    mu=raw[base].mean(0);sig=np.sqrt(((raw[base]-mu)**2).mean())
    x=bias((raw-mu)/sig);xt=bias((raw_test-mu)/sig)
    mask=np.isin(yt,old)
    def acc(scores):
        hit=scores.argmax(1)==yt
        return dict(new=float(hit[~mask].mean()),old=float(hit[mask].mean()),
                    correctness_sha256=hashlib.sha256(np.packbits(hit,bitorder="little").tobytes()).hexdigest())
    result={}
    for width in (64,148):
        bank=rng.normal(size=(65,width))/8
        w0=ridge(channels(x[base],bank,"prices"),LABELS[y[base]])
        xtake=np.vstack((x[inc],x[anc]))
        target=np.vstack((LABELS[y[inc]],channels(x[anc],bank,"prices")@w0))
        labs=target.argmax(1)
        if width==64:
            # Some sparse-text parents may omit a base class in their top-1
            # anchors. All methods receive the same recorded pseudo-labels.
            # Missing class means make the full Gaussian rule undefined.
            coverage=np.bincount(labs,minlength=K)
            for name,rho in (("lda",0.),("half",.5)):
                if not coverage.all():
                    result[name]={"defined":False,"missing_classes":np.flatnonzero(coverage==0).tolist()};continue
                t=time.perf_counter_ns();m=quadratic_fit(xtake[:,:-1],labs,rho);ms=(time.perf_counter_ns()-t)/1e6
                pred,error=gaussian_test(xt[:,:-1],m)
                result[name]={**acc(pred),"fit_ms":ms,"oracle_error":error,"defined":True}
            t=time.perf_counter_ns()
            train_vec=xtake[:,:-1]
            k=(1+train_vec@train_vec.T/64)**2;k.flat[::len(k)+1]+=.5
            w=solve(k,target,assume_a="pos");ms=(time.perf_counter_ns()-t)/1e6
            result["poly2"]={**acc((1+xt[:,:-1]@train_vec.T/64)**2@w),"fit_ms":ms}
            t=time.perf_counter_ns()
            thin=counts[np.r_[inc,anc]]
            word_mass=np.asarray(LABELS[labs].T@thin)+1.
            logprob=np.log(word_mass/word_mass.sum(1,keepdims=True))
            ms=(time.perf_counter_ns()-t)/1e6
            result["multinomial_nb"]={**acc(test_counts@logprob.T),"fit_ms":ms}
        t=time.perf_counter_ns();b,w,cv=joint_fit(xtake,target,bank,w0);ms=(time.perf_counter_ns()-t)/1e6
        pred=np.concatenate([channels(c,b,"prices")@w for c in np.array_split(xt,max(1,len(xt)//400))])
        result["bp"+str(width)]={**acc(pred),"fit_ms":ms,"converged":cv}
    return dict(seed=seed,old_classes=old.tolist(),shared_text_encoder_ms=feat_ms,methods=result)


def main():
    (tr,te),classes,census=corpus()
    print(census,flush=True)
    rows=[]
    for s in SEEDS:
        for rev in (0,1): rows.append(trial(tr,te,s,rev))
        print("text",s,flush=True)
    summary={}
    for k in rows[0]["methods"]:
        method=[r["methods"][k] for r in rows if r["methods"][k].get("defined",True)]
        summary[k]={"defined":len(method)}
        if method:
            summary[k].update({z:float(np.mean([v[z] for v in method])) for z in ("new","old")})
            summary[k]["median_fit_ms"]=float(np.median([v["fit_ms"] for v in method]))
    for name in ("bp64","bp148","poly2","multinomial_nb"):
        pairs=[(r["methods"]["half"],r["methods"][name]) for r in rows if r["methods"]["half"].get("defined",True)]
        summary[name]["q_within_1pp_both"]=sum(all(a[k]>=b[k]-.01 for k in ("new","old")) for a,b in pairs)
    out=dict(classes=classes,census=census,raw_documents_published=False,trials=rows)
    src=json.dumps(out,separators=(",",":"),allow_nan=False).encode()
    Path("text_trials.json.gz").write_bytes(gzip.compress(src,mtime=0))
    Path("text_summary.json").write_text(json.dumps(dict(census=census,metrics=summary,median_shared_text_ms=float(np.median([r["shared_text_encoder_ms"] for r in rows]))),indent=2,allow_nan=False)+"\n")
    print(json.dumps(summary),flush=True)


if __name__=="__main__":
    main()
