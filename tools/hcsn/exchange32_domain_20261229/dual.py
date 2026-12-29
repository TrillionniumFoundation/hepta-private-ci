"""Post-hoc certificate and optional historical version-axis readback. No new selection or training."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import fsum, sqrt, sumprod
import os
from pathlib import Path
from struct import Struct
import sys

HOME = Path(__file__).resolve().parents[3]
DOCS = HOME/"research"/"hcsn_exchange32_20261229"
NEW = HOME/"tools"/"hcsn"/"exchange32_20261229"
M = ("M0","M1")
H = (1,6,24)
LETTERS = ("I0","I1","frozen","reset","cold","fixed","fixed1","search0","search1")
TOL = F(1,10**15)
HALF = F(1,2)
MODES = {"archive":[F(0)]*3,"held":[F(1)]*3,"half":[HALF]*3,"witness":[HALF,HALF,F(2,3)]}
F32 = Struct("<f")
ROW = Struct("<75d")
BOTH = Struct("<94d")
OLD = "814f4970ceef86673aaa400276d30dc26c89e9df2f732eeaa099eab00752664e"
RESULT = "50423a3a5d3cd3953a12155d30d0aab8eed1ca3d68760be727ba35aa664d84a6"


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def read(p,digest):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<15000000,"file")
    data = p.read_bytes()
    require(sha256(data).hexdigest()==digest,"identity")
    return data


def clip(v):
    return min(15/16,max(1/16,v))


def proof(a,b,d,c,j):
    # a and b are mean losses of archive and held. d,c are the cross and square terms.
    t = F(51,50)*min(a,b)+TOL
    require(c>4*TOL and abs(a+d+c-b)<F(1,10**14),"loss identity")
    def loss(x):
        return a+x*(d+x*c)
    eps = F(1,2**25)
    impossible = a>t+eps*eps and (a-t-eps*eps)**2>4*t*eps*eps
    x = F(3,5)
    derivative = d+2*x*c
    root = sqrt(float(d*d-4*c*(a-t)))
    lo = max(0.,(-float(d)-root)/(2*float(c)))
    hi = min(1.,(-float(d)+root)/(2*float(c)))
    modes = {k:loss(row[j])<=t for k,row in MODES.items()}
    return dict(F32_incompatible=impossible,loss_excess=float(a-t),
                min_output_rms=max(0.,sqrt(float(a))-sqrt(float(t))),
                common_scalar_range=[lo,hi],no_lower=loss(x)>t and derivative<=0,
                no_upper=loss(x)>t and derivative>=0,dual=modes,
                witness_margin=float(t-loss(MODES["witness"][j])),
                no_uniform_label_solution=c>4*TOL)


def certificate(stats):
    records = {m:[proof(*values,i) for i,values in enumerate(stats[m])] for m in M}
    conflict = {m:[h for h,r in zip(H,records[m]) if r["F32_incompatible"]] for m in M}
    require(conflict=={"M0":[1,24],"M1":[24]},"incompatibility set")
    require(records["M1"][0]["no_upper"] and records["M1"][2]["no_lower"],"scalar certificate")
    require(all(row["witness_margin"]>1e-6 for g in records.values() for row in g),"dual witness")
    return records


def actual(rows,base):
    # Rational evaluation on the exact binary64 labels and predictions used by the replay.
    q = [F(p) for f,z,y,p in rows]
    m = [F(clip(.5+sumprod(base,f))) for f,z,y,p in rows]
    y = [F(t) for f,z,t,p in rows]
    pairs = list(zip(q,m,y,strict=True))
    return [sum((a-c)**2 for a,b,c in pairs)/19,sum((b-c)**2 for a,b,c in pairs)/19,
            sum(2*(a-c)*(b-a) for a,b,c in pairs)/19,sum((b-a)**2 for a,b,c in pairs)/19]


def version(model,features,basis):
    # This operation has no access to the observation labels.
    delta = []
    for i,((f,p),row) in enumerate(zip(features,basis,strict=True)):
        adj = clip(.5+sumprod(model,f))-p
        delta.append((adj-sumprod(row[:i],delta))/row[i])
    return delta


def write(slot,payload):
    slot.seek(0)
    require(slot.write(payload)==len(payload),"slot write")
    slot.truncate()
    slot.seek(0)
    b = slot.read(len(payload)+1)
    require(b==payload,"slot read")
    return b


def operator(args,stats):
    require(sha256((NEW/"trial.py").read_bytes()).hexdigest()=="cc0f02c6d827e7a48a575f70c5964b33ec5a44e61e5180ff16ed876b1bf8c936"
            and sha256((NEW/"protection.py").read_bytes()).hexdigest()=="5c8fc0f15c6ea11ced7700104d7e11e243c7e6b72dfb7be0a48c54c58709bbc2",
            "proposer version")
    sys.path.insert(0,str(NEW))
    from trial import OLD as docs, metadata
    from protection import Shield
    from source import records,features
    from linear import direction
    result = json.loads(read(DOCS/"RESULT.json",RESULT))
    cp = json.loads(read(args.private/"exchange.json",result["checkpoint_sha256"]))
    rows = [[] for h in H]
    inactive = [[] for h in H]
    stream = records(args.energy,args.old,metadata(docs))
    for j in range(628):
        _,obs = next(stream)
        _,ys = next(stream)
        for i,(r,y) in enumerate(zip(obs,ys,strict=True)):
            f = features(r)
            if j%32==31:
                rows[i].append((f,direction(r[81:93],r[24:40]),y,r[111]))
            else:
                inactive[i].append(f[20:])
    require(next(stream,None) is None,"old rows")
    exact = {m:[actual(v,w) for v,w in zip(rows,model,strict=True)]
             for m,model in zip(M,cp["models"],strict=True)}
    exact_proof = certificate(exact)
    gap = max(abs(a-b) for m in M for v,w in zip(stats[m],exact[m])
              for a,b in zip(v,w))
    require(gap<F(1,10**14),"published statistics")
    basis = [Shield([(f,z,p) for f,z,y,p in group]) for group in rows]
    require(all(not any(s.zero) and len(x)==609 and all(s.taper(v)==0 for v in x)
                for x,s in zip(inactive,basis)),"isolation")
    deltas = {(m,i):version(w,[(f,p) for f,z,y,p in rows[i]],basis[i].basis)
              for m,model in zip(M,cp["models"]) for i,w in enumerate(model)}
    limits = {(m,i):1.02*min(map(float,exact[m][i][:2]))+1e-15 for m in M for i in range(3)}
    outcomes = {k:{m:[dict(rows=0,dual=0,F32_mismatches=0,max_error=0.,max_loss=0.)
                      for _ in H] for m in M} for k in MODES}
    updates = 0
    packed = sha256()
    with args.slot.open("x+b",buffering=0) as slot:
        for key,task in result["tasks"].items():
            payload = read(args.private/(key+".rows"),task["rowinfo"]["sha256"])
            require(len(payload)==156*54*ROW.size,"issued count")
            for n in range(156*54):
                x = payload[n*ROW.size:(n+1)*ROW.size]
                m,i = M[(n//(3*len(LETTERS)))%2],n%3
                base = cp["models"][M.index(m)][i]
                y = x+Struct("<19d").pack(*deltas[m,i])
                row = BOTH.unpack(write(slot,y))
                packed.update(y)
                require(list(row[:36])==base,"model identity")
                first = [.5+sumprod(row[:36],f)+sumprod(row[36:56],z) for f,z,t,p in rows[i]]
                held = [clip(.5+sumprod(row[:36],f)) for f,z,t,p in rows[i]]
                for tag,fractions in MODES.items():
                    l = float(fractions[i])
                    t = [a+l*b for a,b in zip(row[56:75],row[75:],strict=True)]
                    require(sumprod(basis[i].zero,t)==0.,"unchanged new readout")
                    v = outcomes[tag][m][i]
                    errors = []
                    for (f,z,target,q),a,b,r in zip(rows[i],first,held,basis[i].basis,strict=True):
                        estimate = clip(a+sumprod(r,t))
                        errors.append((estimate-target)**2)
                        v["F32_mismatches"] += int(F32.pack(estimate)!=F32.pack(q))
                        v["max_error"] = max(v["max_error"],abs(estimate-(q+l*(b-q))))
                    cost = fsum(errors)/19
                    v["max_loss"] = max(v["max_loss"],cost)
                    v["rows"] += 1
                    v["dual"] += int(cost<=limits[m,i])
                    require((cost<=limits[m,i])==exact_proof[m][i]["dual"][tag]
                            and v["max_error"]<1e-12,"readout agreement")
                require(write(slot,x)==x,"rollback")
                updates += 1
    require(updates==25272,"coverage")
    for m in M:
        for i in range(3):
            require(outcomes["archive"][m][i]["F32_mismatches"]==0
                    and outcomes["witness"][m][i]["F32_mismatches"]>0,"precision check")
    return dict(rows=updates,restored=updates,isolated_nonanchors=3*609,
                per_mode_anchor_checks=updates*19,actual_statistics_gap=float(gap),
                table=outcomes,sha256=packed.hexdigest())


def main():
    cli = argparse.ArgumentParser()
    for opt in ("old","energy","private","slot"):
        cli.add_argument("--"+opt,type=Path)
    args = cli.parse_args()
    os.umask(0o077)
    data = json.loads(read(DOCS/"DEVELOPMENT.json",OLD),parse_float=F)["anchors"]
    stats = {m:[[v[k] for k in ("old","new","cross","square")] for v in data[m]] for m in M}
    report = dict(proof=certificate(stats),post_hoc=True,new_tasks=0)
    if args.private:
        report["versions"] = operator(args,stats)
    print(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    main()
