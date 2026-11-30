"""Train-blind semantic caption promotion with guaranteed reverse-order preservation."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
SEEDS=(17,41,73)
BUDGETS={"5pct":.05,"20pct":.20,"unrestricted":1.0}
ARMS=("equity","square","smoothstep")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hash_order(ids,salt):
    return np.array(sorted(range(len(ids)),key=lambda i:hashlib.sha256(f"{salt}:{ids[i]}".encode()).digest()))
def npread(p):
    with np.load(p,allow_pickle=False) as d:return {k:d[k].copy() for k in d}
def subsample(d,ids):
    # IDs are row positions in the original panel, and may be in arbitrary order.
    ix=np.full(len(d["image_ids"]),-1,int);ix[ids]=np.arange(len(ids))
    owner=ix[d["owners"]];keep=owner>=0
    return dict(img=torch.from_numpy(d["images"][ids]),ids=d["image_ids"][ids],
                tok=d["captions"][keep].astype(np.int64),capids=d["caption_ids"][keep],owner=owner[keep])
def word_matrix(tok,dim):
    row,slot=np.where(tok>1)
    return sparse.csr_matrix((np.ones(len(row)),(row,tok[row,slot])),shape=(len(tok),dim))
def document_codes(tok,idf,svd):
    x=normalize(word_matrix(tok,len(idf)).multiply(idf),copy=False)
    return x,normalize(x@svd.T)
def fit_codes(data):
    dim=int(max(2050,data["tok"].max()+1))
    count=word_matrix(data["tok"],dim)
    idf=np.log((len(data["tok"])+1)/(1+np.asarray((count>0).sum(axis=0)).ravel()))+1
    docs=normalize(count.multiply(idf),copy=False)
    owner=data["owner"]; pooling=sparse.csr_matrix((1/np.bincount(owner)[owner],
                (owner,np.arange(len(owner)))),shape=(len(data["ids"]),len(owner)))
    solver=TruncatedSVD(n_components=64,n_iter=6,random_state=109)
    solver.fit(pooling@docs)
    return idf,solver.components_,pooling
def fit_image(vectors,text_mean):
    x=np.c_[vectors,np.ones(len(vectors))]
    return np.linalg.solve(x.T@x+1.0*np.eye(x.shape[1]),x.T@text_mean)
def lexical_active(alltok,requesttok):
    entered={tuple(r.tolist()) for r in requesttok}
    return np.array([tuple(r.tolist()) not in entered for r in alltok])
def strengths(tok,idx,request_img,idf,svd,reg):
    docs,semantic=document_codes(tok,idf,svd)
    lexical=(docs[idx]@docs.T).toarray()
    vision=normalize(np.c_[request_img,np.ones(len(request_img))]@reg)
    ensemble=.50*lexical+.35*(semantic[idx]@semantic.T)+.15*(vision@semantic.T)
    allowed=lexical_active(tok,tok[idx])
    return {"lex":lexical.max(0),"paired":ensemble.max(0)},allowed
def gate(strength,allowed,threshold,kind,curve):
    z=np.clip((strength-threshold)/max(1e-10,1-threshold),0,1)
    if kind=="equity":
        i=np.minimum((z*len(curve)).astype(int),len(curve)-1)
        dx=.4*z-i*.4/len(curve); a,b,c,d=curve[i].T
        g=np.clip(((a*dx+b)*dx+c)*dx+d,0,1)
    elif kind=="square":g=z*z
    elif kind=="smoothstep":g=z*z*(3-2*z)
    else:raise ValueError(kind)
    return g*allowed
def lift_affine(img,txt,bias):
    # These are already unit vectors. Scalar bias is bounded by 0.30.
    n=len(img);m=len(txt);sqrt2=np.sqrt(2)
    i=np.c_[img,np.ones(n),np.zeros(n)]/sqrt2
    t=np.c_[txt,bias,np.sqrt(1-bias*bias)]/sqrt2
    return i.astype(np.float32),t.astype(np.float32)
def semantic_hits(score_rows,seq,target,owner):
    vals=[]
    for row,i,t in zip(score_rows,seq,target):
        keep=np.arange(len(owner))!=t
        good=(owner==i)&keep
        lev=row[good].max()
        above=np.sum((row>lev)&keep); eq=(row==lev)&keep
        n,p=int(eq.sum()),int((eq&good).sum());draw=max(0,min(n,5-int(above)))
        if draw==0: vals.append(0.)
        elif n-p<draw: vals.append(1.)
        else: vals.append(float(1-np.prod([(n-p-k)/(n-k) for k in range(draw)])))
    return np.array(vals)
def stats(base,bias,seq,target,owner,with_reverse=False):
    # Evaluate exact affine addition in double on the common FP32 base score.
    # All weights above are frozen when scoring the true mixed gallery.
    s=base.astype(np.float64)+bias
    rows=s[seq].copy()
    hits=semantic_hits(rows,seq,target,owner)
    original=rows[np.arange(len(seq)),target].copy()
    rows[np.arange(len(seq)),target]=-np.inf
    old=np.setdiff1d(np.arange(len(base)),seq)
    res={"strict":int((original>rows.max(1)).sum()),"other_r5":float(hits.mean()),
         "old_image_flips":int((s[old].argmax(1)!=base[old].argmax(1)).sum()),
         "old_image_count":len(old)}
    if with_reverse:
        oc=~np.isin(owner,seq)
        res.update({"old_caption_flips":int((s[:,oc].argmax(0)!=base[:,oc].argmax(0)).sum()),
                    "all_caption_flips":int((s.argmax(0)!=base.argmax(0)).sum()),
                    "old_caption_count":int(oc.sum()),"per_image_other_r5":hits.tolist()})
    return res
def enc(model,data):
    from views import key_bank
    keys,imgs=key_bank(model.img,data["img"])
    txt=torch.cat([model.txt(t) for t in torch.from_numpy(data["tok"]).split(64)])
    return keys,imgs,txt
def proxy(model,data,request,target,protected_keys,protected_txt,curve):
    from views import key_bank,views
    from groups import ViewUnion
    from bilateral import directions_and_floors,lift
    from equity_memory import LocalEquityReadout
    k,v,t=enc(model,data)
    mirror,_=key_bank(model.img,views(data["img"][request])["horizontal"])
    centers=torch.cat((k[request],mirror));ids=torch.arange(len(request)).repeat(2)
    dist=torch.cdist(centers,centers,compute_mode="donot_use_mm_for_euclid_dist")
    dist.masked_fill_(ids[:,None]==ids[None,:],float("inf"))
    rr=torch.minimum(.49*dist.min(1).values,.95*torch.cdist(centers,protected_keys,
                compute_mode="donot_use_mm_for_euclid_dist").min(1).values)
    assert bool(torch.all(rr>0))
    cc,idx,radii=directions_and_floors(t[target],protected_txt)
    ok=radii>0
    image=ViewUnion(model.img.readout,centers,rr,t[target],curve,"equity")
    text=LocalEquityReadout(torch.nn.Identity(),cc,torch.where(ok,radii,torch.ones_like(radii)),
                            torch.empty(0),curve,"equity")
    im=lift(v,(image.gates(k)@torch.nn.functional.one_hot(idx,len(cc)).float())*ok,True)
    tt=lift(t,text.gates(t)*ok,False)
    return v.numpy(),(im@tt.T).numpy()
def fit(root,compact):
    from save_models import load_model
    trainpath=root/"working/train_dev.npz"; d=npread(trainpath)
    assert sha(trainpath)==json.loads((root/"working/price-17/seal.json").read_text())["binding"]["prepared_train_dev"]
    order=hash_order(d["image_ids"][:2048],"hcsn-semantic-fit-1130")
    training=subsample(d,order[:1024]);cal=subsample(d,order[1024:])
    request=hash_order(cal["ids"],"hcsn-semantic-proxy-1130")[:128]
    target=np.array([np.flatnonzero(cal["owner"]==i)[np.argmin(cal["capids"][cal["owner"]==i])] for i in request])
    idf,svd,pool=fit_codes(training)
    _,z=document_codes(training["tok"],idf,svd)
    arr={"idf":idf,"svd":svd};allres={}
    coeff=npread(compact/"compact_weights.npz")["curve"]
    for seed in SEEDS:
        model=load_model(compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs/checkpoints.pt","price",seed)
        k,v,t=enc(model,training)
        reg=fit_image(v.numpy(),pool@z);arr[f"reg{seed}"]=reg
        raw,base=proxy(model,cal,request,target,k,t,torch.from_numpy(coeff))
        st,allow=strengths(cal["tok"],target,raw[request],idf,svd,reg)
        start=stats(base,np.zeros(len(allow)),request,target,cal["owner"])
        chosen={};surfaces=[]
        for arm in ARMS:
            options=[]
            for name,val in st.items():
                for quant in (.5,.7,.85,.95):
                    th=float(np.quantile(val[allow],quant))
                    gg=gate(val,allow,th,arm,coeff)
                    for lam in (0.,.025,.075,.15,.30):
                        met=stats(base,lam*gg,request,target,cal["owner"])
                        opt={"family":arm,"strength":name,"quantile":quant,"threshold":th,"amplitude":lam,"cal":met}
                        options.append(opt);surfaces.append(opt)
            for label,bud in BUDGETS.items():
                good=[o for o in options if o["cal"]["strict"]>=start["strict"] and
                      o["cal"]["old_image_flips"]<=bud*start["old_image_count"]]
                chosen[arm+"_"+label]=max(good,key=lambda o:(o["cal"]["other_r5"],-o["cal"]["old_image_flips"],-o["amplitude"]))
        allres[str(seed)]={"proxy_bilateral":start,"chosen":chosen,"calibration_candidates":surfaces}
        print(seed,"cal",[(k,round(v["cal"]["other_r5"],3),v["amplitude"]) for k,v in chosen.items()],flush=True)
    np.savez_compressed(HERE/"semantic_state.npz",**arr)
    state={"training_archive":sha(trainpath),"source_sha":sha(Path(__file__)),"protocol_sha":sha(HERE/"PROTOCOL.md"),
           "semantic_state_sha":sha(HERE/"semantic_state.npz"),"proxy_ids":cal["ids"][request].tolist(),
           "split_training_image_ids":training["ids"].tolist(),"calibration_image_ids":cal["ids"].tolist(),"seeds":allres}
    (HERE/"calibration_seal.json").write_text(json.dumps(state,indent=2,allow_nan=False)+"\n")

def evaluate(root,compact):
    from save_models import load_model
    from deploy import load_bilateral
    sealed=json.loads((HERE/"calibration_seal.json").read_text())
    assert sha(HERE/"semantic_state.npz")==sealed["semantic_state_sha"] and sha(Path(__file__))==sealed["source_sha"]
    modelpath=compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs/checkpoints.pt"
    a=npread(HERE/"semantic_state.npz");coef=npread(compact/"compact_weights.npz")["curve"]
    p1=npread(root/"working/cohort.npz"); p2=npread(root/"working/external_512.npz")
    assert sha(root/"working/cohort.npz")==json.loads((root/"working/price-17/seal.json").read_text())["binding"]["cohort_sha256"]
    assert sha(root/"working/external_512.npz")==json.loads((root/"direct/external_source.json").read_text())["prepared_sha"]
    g1=subsample(p1,np.arange(2304,len(p1["images"]))); g2=subsample(p2,np.arange(len(p2["images"])))
    data={"img":torch.cat((g1["img"],g2["img"])),**{k:np.concatenate((g1[k],g2[k])) for k in ("ids","tok","capids")},
          "owner":np.r_[g1["owner"],len(g1["ids"])+g2["owner"]]}
    supplied=json.loads((compact/"view_results.json").read_text())["rows"]
    assert len(set(data["ids"]))==1024 and not set(data["ids"])&set(sealed["split_training_image_ids"]+sealed["calibration_image_ids"])
    allres={}
    for seed in SEEDS:
        pairs=supplied[str(seed)]
        seq=np.array([data["ids"].tolist().index(i) for i in pairs["ordered_image_ids"]])
        target=np.array([data["capids"].tolist().index(i) for i in pairs["target_caption_ids"]])
        parent=load_model(modelpath,"price",seed)
        _,v,t=enc(parent,data);native=(v@t.T).numpy()
        model=load_bilateral(seed)
        _,im,txt=enc(model,data)
        sim=(im@txt.T).numpy(); assert np.array(t).shape[1]==32
        st,allow=strengths(data["tok"],target,v.numpy()[seq],a["idf"],a["svd"],a[f"reg{seed}"])
        zz=np.zeros(len(allow));owner=data["owner"]
        rows={"parent":stats(native,zz,seq,target,owner,True),"bilateral":stats(sim,zz,seq,target,owner,True)}
        bline=rows["bilateral"]; old=np.setdiff1d(np.arange(len(v)),seq);oc=~np.isin(owner,seq)
        for label,o in sealed["seeds"][str(seed)]["chosen"].items():
            b=o["amplitude"]*gate(st[o["strength"]],allow,o["threshold"],o["family"],coef)
            rec=stats(sim,b,seq,target,owner,True)
            hi,ht=lift_affine(im.numpy(),txt.numpy(),b)
            phys=(torch.from_numpy(hi)@torch.from_numpy(ht).T).numpy()
            rec["native_float32_old_reverse_flips"]=int((phys[:,oc].argmax(0)!=sim[:,oc].argmax(0)).sum())
            rec["native_float32_all_reverse_flips"]=int((phys.argmax(0)!=sim.argmax(0)).sum())
            # Distinguish new true inversions with meaningful score margins from a changed index in a near tie.
            oi=sim.argmax(0);ni=phys.argmax(0);ix=np.arange(len(oi));sel=oi!=ni
            rec["native_base_gap_max_changed"]=float((sim[oi,ix]-sim[ni,ix])[sel].max()) if sel.any() else 0.
            rec["native_float32_other_r5"]=float(semantic_hits(phys[seq],seq,target,owner).mean())
            rec["native_float32_max_abs_score_error"]=float(np.max(abs(phys-.5*(sim.astype(float)+b))))
            rec["blind_nonzero_bias_captions"]=int(np.count_nonzero(b))
            rec["old_image_parent_vs_method_flips"]=int(((sim[old].astype(float)+b).argmax(1)!=native[old].argmax(1)).sum())
            rows[label]=rec
        # Oracle sees all supplied requests' OTHER caption associations, hence this arm is never deployable.
        oracle=np.where(np.isin(owner,seq)&~np.isin(np.arange(len(owner)),target),.30,0.)
        rows["oracle_known_other_owners"]=stats(sim,oracle,seq,target,owner,True)
        result={k:(round(v["other_r5"],3),v["old_image_flips"]) for k,v in rows.items()}
        print(seed,"held",result,flush=True)
        allres[str(seed)]=rows
    rng=np.random.default_rng(20261130)
    ix=rng.integers(0,len(seq),size=(20000,len(seq)))
    rows={}
    for label in allres[str(SEEDS[0])]:
        delta=np.stack([np.array(allres[str(s)][label]["per_image_other_r5"])-allres[str(s)]["bilateral"]["per_image_other_r5"] for s in SEEDS])
        dd=delta.mean(0); interval=np.quantile(dd[ix].mean(1),(.025,.975))
        rows[label]={"mean_other_r5":float(np.mean([allres[str(s)][label]["other_r5"] for s in SEEDS])),
                     "mean_delta_vs_bilateral":float(dd.mean()),"paired_128_image_bootstrap_95":interval.tolist(),
                     "improved_images_seed_mean":int(np.sum(dd>0)),"lost_images_seed_mean":int(np.sum(dd<0))}
    result={"calibration_seal_sha":sha(HERE/"calibration_seal.json"),"source_sha":sha(Path(__file__)),
            "image_ids":data["ids"][seq].tolist(),"caption_ids":data["capids"][target].tolist(),"seeds":allres,"paired":rows}
    (HERE/"held_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("fit","eval"));p.add_argument("coco",type=Path);p.add_argument("compact",type=Path)
    args=p.parse_args();compact=args.compact.resolve()
    sys.path.insert(0,str(compact));sys.path.insert(0,str(compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"))
    torch.set_num_threads(1)
    with torch.inference_mode(),threadpool_limits(limits=1):
        (fit if args.mode=="fit" else evaluate)(args.coco.resolve(),compact)
if __name__=="__main__":main()
