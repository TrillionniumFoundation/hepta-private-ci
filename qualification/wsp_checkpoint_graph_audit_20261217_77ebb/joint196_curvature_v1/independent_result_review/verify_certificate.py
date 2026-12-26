#!/usr/bin/env python3
"""Independent retained-data certificate audit. No model/solver/PRNG imports."""
import gzip, hashlib, json, math, time
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import numpy as np

ROOT = Path("/tmp/wsp77_joint_curvature_v1")
OUT = ROOT / "output"
DEST = Path("/tmp/wsp77_curvature_independent_result_review")
EXPECTED = {
"EXACT_COEFFICIENTS.json.gz":"82f021464256a38bb08782d1d57817a5cda382eb6c0176013e3e5047b4032836",
"PROBLEM_NUMERIC.npz":"e271d4c947a3dd0b7fa4d3d3d913274dc3298e1858d453f95e682159fbc29bd5",
"SOLVER_OUTPUT.npz":"5e61d193cd2c5450a229fabae833564f7e6690a30becb541daba2ad522b521b8",
"CANDIDATE_FROZEN_PRIVATE.json.gz":"4e8895b603faa52c3533cf24cccbe1d326bfec43870d39524e1867124b6e2c1c",
"PROPOSAL_PRIMAL_DUAL_EXACT.json":"f3c1d1cece9120d0cee75fa09297ebab526edf1b11b90439803ec547b5c7124f",
"CANDIDATE_FREEZE.json":"814706afe483f7e1ea7a464f079218d13ea45cae8d6d432ad56d10a2dc2f5391",
"RESULT.json":"cb601fcb050bbf7b46f64b473ad31aad376dfcb1efd634586a200db6487fe474",
}

def sha(b): return hashlib.sha256(b).hexdigest()
def frac(x): return F.from_float(float(x))
def dot(a,b): return sum((x*y for x,y in zip(a,b)),F(0))
def ceildiv(a,b): return -((-a)//b)
def readnpz(raw):
    with np.load(BytesIO(raw),allow_pickle=False) as a:
        return {k:a[k].copy() for k in a.files}
def readjson(raw):
    return json.loads(gzip.decompress(raw) if raw[:2]==b"\x1f\x8b" else raw)
def modelhead(m):
    return np.asarray([*sum(([*(row),bias] for row,bias in zip(m["network"]["w2"],m["network"]["b2"])),[])],dtype=np.float64)
def samebits(a,b):
    return a.shape==b.shape and np.array_equal(a.view(np.uint64),b.view(np.uint64))
def exp192_interval(x):
    """Independent higher-precision enclosure; multiply exact y, not dyadic y bounds."""
    assert 0<=x<=64
    y=x; k=0
    while y>F(1,8): y/=2; k+=1
    S=1<<192
    lo=hi=S; tl=tu=S
    for j in range(1,33):
        tl=tl*y.numerator//(y.denominator*j)
        tu=ceildiv(tu*y.numerator,y.denominator*j)
        lo+=tl; hi+=tu
    nxt=ceildiv(tu*y.numerator,y.denominator*33)
    hi+=ceildiv(nxt*34*y.denominator,34*y.denominator-y.numerator)
    for _ in range(k):
        lo=lo*lo//S; hi=ceildiv(hi*hi,S)
    return F(lo,S),F(hi,S)
def tight_tg(z):
    if z==0: return F(0),F(0),F(1,2),F(1,2)
    el,eu=exp192_interval(abs(z))
    l,u=(el-1)/(el+1),(eu-1)/(eu+1)
    if z<0: l,u=-u,-l
    mx=max(l*l,u*u); mn=F(0) if l<=0<=u else min(l*l,u*u)
    return l,u,(1-mx)/2,(1-mn)/2

def main():
    t=time.perf_counter(); raw={}
    for name,pin in EXPECTED.items():
        raw[name]=(OUT/name).read_bytes(); assert sha(raw[name])==pin,(name,"SHA")
    pr=(ROOT/"PROTOCOL_FROZEN.json").read_bytes()
    assert sha(pr)=="fb39898a5cad6bf12744a3436d7f286a9a5c38d24a87427f8b63372501d42d96"
    protocol=json.loads(pr)
    im=(ROOT/"INPUT_MANIFEST.json").read_bytes()
    assert sha(im)==protocol["input_manifest_sha256"]
    indexed={i["path"]:i for i in json.loads(im)["files"]}
    retained={}
    def inp(name):
        b=(ROOT/"inputs"/name).read_bytes(); p=indexed[name]
        assert len(b)==p["bytes"] and sha(b)==p["sha256"]
        retained[name]={"bytes":len(b),"sha256":sha(b)}
        return b
    parent=readjson(inp("private/source/private/fit_53_A.json.gz"))
    reference=readjson(inp("factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"))
    choices=readjson(inp("factorial_safeset_v1/closest_highest/WITNESS_CHOICES_PRIVATE.json"))
    representations=readnpz(inp("diagnostics_v1/DESIGN_REPRESENTATIONS.npz"))
    candidate=readjson(raw["CANDIDATE_FROZEN_PRIVATE.json.gz"])
    p=readnpz(raw["PROBLEM_NUMERIC.npz"]); s=readnpz(raw["SOLVER_OUTPUT.npz"])
    e=readjson(raw["EXACT_COEFFICIENTS.json.gz"])
    receipt=readjson(raw["PROPOSAL_PRIMAL_DUAL_EXACT.json"])
    freeze=readjson(raw["CANDIDATE_FREEZE.json"]); run=readjson(raw["RESULT.json"])
    assert freeze["sha256"]==EXPECTED["CANDIDATE_FROZEN_PRIVATE.json.gz"]
    assert run["candidate_freeze"]==freeze and run["exact_check"]==receipt
    assert samebits(modelhead(candidate),s["theta"])
    assert samebits(modelhead(reference),p["reference"]) and samebits(p["reference"],s["reference"])
    assert samebits(modelhead(parent),p["parent"]) and samebits(p["parent"],s["parent"])
    for name in ("theta","reference","parent","multipliers"): assert np.isfinite(s[name]).all()
    assert set(candidate)==set(reference)==set(parent)
    for k in reference:
        if k!="network": assert candidate[k]==reference[k]==parent[k]
    for k in ("w1","b1"): assert candidate["network"][k]==reference["network"][k]
    assert candidate["network"]["b1"]==parent["network"]["b1"]
    pw=np.asarray(parent["network"]["w1"]); cw=np.asarray(candidate["network"]["w1"])
    assert np.all(cw[:,3]==0) and np.array_equal(np.delete(pw,3,axis=1),np.delete(cw,3,axis=1))
    w1norm=sum(((frac(a)-frac(b))**2 for a,b in zip(cw.ravel(),pw.ravel())),F(0))
    assert w1norm==F(freeze["fixed_w1_edit_norm_squared_exact"])
    theta=list(map(frac,s["theta"])); ref=list(map(frac,s["reference"])); par=list(map(frac,s["parent"]))
    dtheta=[a-b for a,b in zip(theta,ref)]; displacement=[a-b for a,b in zip(theta,par)]
    P=dot(displacement,displacement)/2
    pref=sum(((a-b)**2 for a,b in zip(ref,par)),F(0))/2
    centers=e["centers"]; assert len(centers)==len(choices)==8202
    assert p["H"].shape==(8202,49) and len(e["rows"])==19801
    H=[]; states=np.zeros(13452,dtype=np.int64); zcerts=[]; expected_rows=[]; slacks=[]; ds=[]
    betas=(0,0,0,0,-1,1)
    assert F(e["rho"])==1 and F(e["margin"])==F(1,1<<20) and F(e["head_radius_squared"])==16
    for gi,(c,choice) in enumerate(zip(centers,choices)):
        for k in ("group","members","witness","safe"): assert c[k]==choice[k]
        mem=c["members"]; assert len(mem)==len(set(mem))>0 and all(0<=j<13452 for j in mem)
        states[mem]+=1
        h=p["H"][gi]; assert samebits(h,representations["hidden49"][mem[0]])
        assert np.array_equal(representations["hidden49"][mem],np.broadcast_to(h,(len(mem),49)))
        masks=representations["masks"][mem]; assert np.array_equal(masks,np.broadcast_to(masks[0],masks.shape))
        legal=list(map(int,np.flatnonzero(masks[0]))); assert c["legal"]==legal and c["witness"] in c["safe"]
        assert set(c["safe"])<=set(legal)
        hf=list(map(frac,h)); H.append(hf)
        z0=dot(hf,ref[147:]); z={k:F(v) for k,v in c["interval"].items()}
        assert z["z0"]==z0 and abs(z0)<=64 and abs(z0)+1<700
        l,u,gl,gu=tight_tg(z0)
        assert z["t_lo"]<=l<=u<=z["t_hi"] and z["g_lo"]<=gl<=gu<=z["g_hi"]
        assert z["t_mid"]==(z["t_lo"]+z["t_hi"])/2
        assert z["g_mid"]==(z["g_lo"]+z["g_hi"])/2
        assert z["eps0"]==(z["t_hi"]-z["t_lo"])/2>=0
        assert z["eps1"]==(z["g_hi"]-z["g_lo"])/2>=0
        zcerts.append(z)
        qref=[dot(hf,ref[j*49:(j+1)*49]) for j in range(3)]
        assert qref==list(map(F,c["reference_q"]))
        d=dot(hf,dtheta[147:]); ds.append(d)
        q=[dot(hf,theta[j*49:(j+1)*49]) for j in range(3)]
        w=c["witness"]
        for u in legal:
            if u in c["safe"]: continue
            beta=betas[w]-betas[u]; margin=F(1,1<<20) if u<w else F(0)
            qr=(qref[w-1] if 1<=w<=3 else F(0))-(qref[u-1] if 1<=u<=3 else F(0))
            kk=qr+beta*z["t_mid"]-abs(beta)*(z["eps0"]+z["eps1"])-margin
            expected_rows.append({"group_index":gi,"group":c["group"],"witness":w,"unsafe":u,"beta":beta,"margin":str(margin),"k_exact":str(kk)})
            qdiff=(q[w-1] if 1<=w<=3 else F(0))-(q[u-1] if 1<=u<=3 else F(0))
            slacks.append(qdiff+beta*(z["t_mid"]+z["g_mid"]*d)-abs(beta)*(z["eps0"]+z["eps1"]+d*d/10)-margin)
    assert np.all(states==1) and expected_rows==e["rows"]
    nr=len(slacks); assert nr==19801
    for d in ds: slacks.extend((1-d,1+d))
    slacks.append(16-2*P); assert len(slacks)==36206
    assert e["constraint_order"]=={"comparison":[0,19801],"radius":36205,"trust":[19801,36205],"trust_order":"group order; rho-d then rho+d"}
    assert all(v>=0 for v in slacks) and P<=pref
    mu=s["multipliers"]; assert mu.shape==(36206,)
    idx=sorted((i for i,v in enumerate(mu) if v>0),key=lambda i:(-float(mu[i]),i))[:512]
    support=[{"constraint":i,"lambda":str(frac(mu[i]))} for i in idx]
    assert support==receipt["dual_support"] and len(support)==38
    residual=displacement.copy(); comp=F(0)
    for item in support:
        i=item["constraint"]; lam=F(item["lambda"]); assert lam>0
        grad=[F(0)]*196
        if i<nr:
            row=e["rows"][i]; gi=row["group_index"]; h=H[gi]; w=row["witness"]; u=row["unsafe"]; beta=row["beta"]
            for a,sgn in ((w,1),(u,-1)):
                if 1<=a<=3:
                    for j,hj in enumerate(h): grad[(a-1)*49+j]+=sgn*hj
            bfac=beta*zcerts[gi]["g_mid"]-F(abs(beta),5)*ds[gi]
            grad[147:]=[bfac*hj for hj in h]
        elif i<len(slacks)-1:
            gi,sign=divmod(i-nr,2); grad[147:]=[(-1 if sign==0 else 1)*hj for hj in H[gi]]
        else: grad=[-2*x for x in displacement]
        comp+=lam*slacks[i]; residual=[x-lam*g for x,g in zip(residual,grad)]
    residual2=dot(residual,residual); gap=comp+residual2/2; D=P-gap
    exact={
      "objective_exact":P,"reference_objective_exact":pref,"head_norm_squared_exact":2*P,
      "minimum_comparison_slack_exact":min(slacks[:nr]),"minimum_trust_slack_exact":min(slacks[nr:-1]),
      "radius_slack_exact":slacks[-1],"dual_complementarity_exact":comp,
      "dual_residual_norm_squared_exact":residual2,"objective_gap_upper_exact":gap,
      "dual_lower_bound_exact":D}
    for k,v in exact.items(): assert F(receipt[k])==v,k
    assert 0<=gap<=F(1,10**8) and D<=P
    summary={"schema":"hepta.joint_curvature.independent_retained_certificate_review.v1",
      "status":"PASS","protocol_sha256":sha(pr),"input_sha256":EXPECTED,"retained_source_input_pins":retained,
      "scope":"Fixed-witness, margin, trust-region conservative joint196 QCQP. No Actor, solver, PRNG, original test or fresh-world data execution.",
      "groups":8202,"covered_design_state_ids":13452,"comparison_constraints":nr,"trust_constraints":16404,"total_constraints":len(slacks),
      "higher_precision_interval_centers_verified":len(centers),"independent_interval_bits":192,
      "all_196_candidate_words_bit_identical_to_frozen_model":True,
      "all_original_constraints_exact_nonnegative":True,"candidate_objective_not_above_reference":True,
      "positive_dual_support":len(support),"exact_scalars":{k:str(v) for k,v in exact.items()},
      "objective_gap_float_display":float(gap),"head_norm_float_display":math.sqrt(float(2*P)),
      "reference_head_norm_float_display":math.sqrt(float(2*pref)),
      "actual_actor_and_value_claims":"Bound to retained RESULT SHA; read metadata only, not independently reexecuted or claimed reverified here.",
      "source_sha256":sha(Path(__file__).read_bytes()),"wall_seconds":time.perf_counter()-t}
    DEST.mkdir(exist_ok=True)
    target=DEST/"INDEPENDENT_RESULT_REVIEW.json"
    with target.open("x") as f: json.dump(summary,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps({"status":summary["status"],"result_path":str(target),"result_sha256":sha(target.read_bytes()),"gap":float(gap),"groups":len(centers),"constraints":len(slacks),"wall_seconds":summary["wall_seconds"]},sort_keys=True),flush=True)

if __name__=="__main__": main()
