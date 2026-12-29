"""Independent scoring, Cholesky anchor reconstruction and adversarial risk verification."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from struct import Struct
import sys

HOME = Path(__file__).resolve().parent.parents[2]
PREV = Path(os.environ.get("EXCHANGE31_ROOT",HOME))
S = PREV/"tools"/"hcsn"/"exchange31_20261229"
D = PREV/"research"/"hcsn_exchange31_20261229"
if sha256((S/"verify.py").read_bytes()).hexdigest()!="3d630cadbc2a55e8551996089e01ae78c74a4c85957b2aaec62926cf7e6eb5f0":
    raise ValueError("verifier version")
sys.path.insert(0,str(S))
from verify import (ARMS,EXPERTS,H,M,GRID,clipped,exact_bytes,label,learn,load,
                    mean,old_rows,require,selected,sha,source_checkpoint_check,stats0,verify)

ROW = Struct("<75d")
SINGLE = Struct("<f")
EXPECTED = [m+"."+a for m in M for a in ARMS]
SUMS = "bfd3765f364dbf8c24f0cf57b6e2f6f5e01ca2d714689f7a0eec2b5d1f9865ae"


def public(result):
    sums = load(HOME/"research"/"hcsn_exchange32_20261229"/"PROTOCOL_SHA256SUMS")
    require(sha(sums)==SUMS,"protocol manifest")
    for text in sums.decode().splitlines():
        sig,name = text.split("  ")
        require(sha(load(HOME/name))==sig,"protocol file")
    tasks = result["tasks"]
    require(set(tasks)==set(["mentions","server"] if result["development"] else ["crm","ibm","ups"]),
            "all tasks")
    require(not result["online"] and not result["independent_external_issuer"]
            and result["full_model_runs"]==0,"scope")
    counts = Counter()
    passes = []
    for name,task in tasks.items():
        scores,protected,tests = task["scores"],task["protected"],task["tests"]
        require(set(protected)==set(task["risk"])==set(EXPECTED),"protection coverage")
        require(set(scores)==set(EXPERTS+EXPECTED+["M0.static","M1.static"]),"coverage")
        for item in [*scores.values(),*protected.values()]:
            for phase in ("first","full","after"):
                v = item[phase]
                require(len(v)==4 and min(v)>=0 and abs(v[3]-mean(v[:3]))<1e-14,"averages")
            for x,y,z in zip(item["first"],item["after"],item["full"],strict=True):
                require(abs((32*x+124*y)/156-z)<1e-14,"subsets")
        for key in EXPECTED:
            ref = protected[key[:2]+".I0"]["full"]
            require(protected[key[:2]+".I0"]==scores[key[:2]+".I0"],"reference")
            require(len(task["risk"][key])==len(task["counts"][key])==3,"horizons")
            for i,v in enumerate(task["risk"][key]):
                require(v["min_prelabel_slack"]>=-1e-13 and v["peak_positive_prefix_excess"]<=1e-12
                        and v["remaining"]>=0 and v["anchor"]==4 and v["proposed"]==156
                        and v["equal"]+v["changed"]==156 and v["updates"]==152 and
                        v["resets"]==4*int(key.endswith(".reset")),"credit")
                require(protected[key]["full"][i]<=1.02*ref[i]+1e-12,"terminal credit")
                for k in ("proposed","negative","capped","changed","equal","fallback","resets","updates"):
                    counts[k] += v[k]
                p = task["counts"][key][i]
                active = int(not key.endswith(".frozen"))
                require(p["writes"]==152*active and p["probe_rows"]==608*active
                        and p["probe_reads"]==604*active and p["probe_scores"]==588*active,"budget")
                if key.split(".")[1] in ("I0","I1","search0","search1"):
                    require(p["grid_evaluations"]+p["quadratic_evaluations"]==760,"selection budget")
                for k in ("writes","probe_rows","probe_reads","probe_scores"):
                    counts[k] += p[k]
        r = task["rowinfo"]
        require(r["rows"]==r["rollbacks"]==8424 and r["slot_writes"]==r["slot_reads"]==25272
                and r["anchor_reads"]==160056 and r["anchor_peak"]<1e-12
                and r["bytes"]==8424*600,"storage")
        for k in ("rows","rollbacks","slot_reads","slot_writes","anchor_reads","bytes"):
            counts[k] += r[k]
        def wins(a,b):
            return all(x+1e-10<y for x,y in zip(a["full"],b["full"],strict=True))
        ok = wins(protected["M1.I1"],protected["M0.I0"])
        require(ok==tests["joint"],"combined exchange")
        for tag in M:
            name1 = tag+".I1"
            p = protected[name1]
            tests1 = tests[tag]
            for k,table in (("raw",scores),("guarded",protected)):
                controls = [a for a in ARMS if a!="I1"]+(["static"] if k=="raw" else [])
                require(tests1[k]=={a:wins(p,table[tag+"."+a]) for a in controls},"comparison")
                early = {a:p["first"][3]+1e-10<table[tag+"."+a]["first"][3]
                         for a in ("I0","search1","frozen")}
                require(tests1["early_raw" if k=="raw" else "early"]==early,"early comparisons")
            require(tests1["experts"]=={k:wins(p,scores[k]) for k in EXPERTS},"expert comparisons")
            gain = all(all(tests1[a].values()) for a in ("guarded","raw","early","early_raw"))
            orig = task["old_tasks"][name1]
            dual = all(x<=1.02*y+1e-15 for x,y in zip(orig["original_physical"],orig["held"],strict=True))
            require(tests1["predictive"]==gain and tests1["restored_within_held"]==dual
                    and tests1["qualifies"]==(gain and dual),"acceptance")
            ok &= gain and dual
        require(ok==tests["qualifies"],"task acceptance")
        passes.append(ok)
    require(result["complete_exchange"]==all(passes),"joint decision")
    return dict(budgets=dict(counts),qualifies=all(passes))


def factors(anchors):
    # K(x,z)=x.z + (x.z)^2. Its Cholesky factor equals the anchor basis responses.
    out = []
    for i in range(3):
        u = [r[i][0][20:] for r in anchors]
        l = []
        for j,x in enumerate(u):
            row = []
            for h,v in enumerate(u[:j+1]):
                d = math.sumprod(x,v)
                if j==h:
                    row.append(math.sqrt(d+d*d-math.sumprod(row,row)))
                else:
                    row.append((d+d*d-math.sumprod(row,l[h][:h]))/l[h][h])
            l.append(row)
        out.append(l)
    return out


def gap(q,r):
    vertex = min(1.,max(0.,q-50*(r-q)))
    return max((r-y)**2-1.02*(q-y)**2 for y in (0.,1.,vertex))


def replay(args,key,task,material,cp,anchors,L):
    stream = load(args.private/(key+".sealed")).splitlines(keepends=True)
    physical = load(args.private/(key+".rows"))
    require(len(physical)==8424*600 and sha(physical)==task["rowinfo"]["sha256"],"physical storage")
    data = load(args.future/(key+".csv"))
    require(sha(data)==material["sha256"],"test inputs")
    paired = [float(r.split(b",")[1]) for r in data.splitlines()[1:15863]]
    sig = [(u+v)/2 for u,v in zip(paired[::2],paired[1::2])]
    chain,prev,digest = sha256(),sha256(),sha256()
    standard = []
    # Independently recompute all exchange31 scores and raw controls using a re-framed copy.
    for payload in stream:
        event = json.loads(payload)
        require(event[3]==chain.hexdigest(),"original chain")
        chain.update(sha256(payload).digest())
        evt = event[:3]+[prev.hexdigest(),event[4][:5]]
        plain = exact_bytes(evt)
        prev.update(sha256(plain).digest())
        standard.append(plain)
    require(chain.hexdigest()==task["receipt"]["chain"],"receipt")
    oldtask = dict(task,receipt=dict(task["receipt"],chain=prev.hexdigest()))
    original = verify(standard,oldtask,data,cp,anchors)

    errors = defaultdict(list)
    measured = defaultdict(list)
    def near(a,b,key,tol=3e-12):
        d = abs(a-b)
        require(d<=tol,key)
        errors[key].append(d)
    state = {}
    for m in M:
        for a in ARMS:
            for i in range(3):
                k = int(a not in ("search0","I0"))
                role = "search1" if a.startswith("search") else "I1"
                stats = list(cp["rules"][k][role][i]) if a not in ("cold","fixed","frozen") else stats0()
                g = selected(stats) if a=="fixed1" else (.25,.25)
                state[m,a,i] = [stats,[0.]*20,g]
    ema = defaultdict(lambda:[0.]*8)
    residual = defaultdict(float)
    risk = defaultdict(lambda:[1/128,0.,0.])
    spent = defaultdict(float)
    seen = defaultdict(Counter)
    offset = 0
    for j,payload in enumerate(stream):
        mu,s,p,logs,_,actual,policy,rows = json.loads(payload)[4]
        require(set(actual)==set(policy)==set(EXPECTED),"issued coverage")
        units = [sig[4032+25*j+h-1] for h in H]
        y = [label(t,mu,s) for t in units]
        zs = {}
        for m,model in zip(M,cp["models"]):
            for i in range(3):
                x = [p[key][i] for key in EXPERTS]
                credit = math.sumprod(model[i][:12],x)
                memory = ema[m,i]
                directions = (x[0]-.5,x[3]-credit,x[7]-credit,residual[m,i])
                for h,t in enumerate(directions):
                    direction = min(1.,max(-1.,2*t))
                    for l,beta in ((h,.5),(h+4,.125)):
                        memory[l] += beta*(direction-memory[l])
                residual[m,i] = 0. if j%32==31 else y[i]-credit
                zs[m,i] = ([v-.5 for v in x]+memory,[v-mean(x) for v in x]+memory)
        for name in EXPECTED:
            m,a = name.split(".")
            ref = m+".I0"
            for i in range(3):
                idx = (m,a,i)
                if j and j%32==0 and a=="reset":
                    state[idx] = [list(cp["rules"][1]["I1"][i]),[0.]*20,(.25,.25)]
                    risk[idx] = [1/128,0.,0.]
                fa,z = zs[m,i]
                base = cp["models"][M.index(m)][i]
                stats,w,g = state[idx]
                wa = state[m,"I0",i][1]
                A,u,b = risk[idx]
                beta,credit,ratio = policy[name][i]
                q,r,p1 = p[ref][i],actual[name][i],p[name][i]
                q0,p0 = logs[ref][i][0],logs[name][i][0]
                near(beta,max(-1.,min(1.,u/A)),"gain")
                near(credit,b,"budget")
                check = seen[idx]
                check["negative"] += int(beta<0)
                check["fallback"] += int(ratio==0)
                check["changed"] += int(q!=r)
                check["capped"] += int(ratio!=0 and ratio!=beta)
                full = clipped(q0+beta*(p0-q0))
                require(abs(ratio)<=abs(beta)+1e-14 and ratio*beta>=0.,"signed direction")
                if j%32==31 or q==full or b<=1e-12:
                    require(ratio==0 and r==q,"fallback")
                elif ratio!=beta:
                    near(gap(q,r),b-1e-12,"active constraint")
                else:
                    near(r,full,"full proposal")
                require(gap(q,r)<=b+1e-13,"unknown label worst case")
                spent[idx] += (r-y[i])**2-1.02*(q-y[i])**2
                require(spent[idx]<=1e-12,"prefix risk")
                if j%32!=31:
                    risk[idx] = [A+(p1-q)**2,u+(p1-q)*(y[i]-q),max(0.,b+1.02*(q-y[i])**2-(r-y[i])**2)]
                buf = physical[offset:offset+600]
                digest.update(buf)
                offset += 600
                row = ROW.unpack(buf)
                require(list(row[:36])==base,"model")
                for x,y0,d in zip(wa,w,row[36:56],strict=True):
                    near(x+(y0-x)*ratio,d,"written weights")
                qhat = clipped(.5+math.sumprod(fa,base[:20])+math.sumprod(z,row[36:56]))
                near(qhat,r,"new readout")
                for arow,phi in zip(anchors,L[i]):
                    f,c,_,target = arow[i]
                    out = .5+math.sumprod(base,f)+math.sumprod(c,row[36:56])+math.sumprod(row[56:56+len(phi)],phi)
                    near(clipped(out),target,"physical anchor")
                    require(SINGLE.pack(clipped(out))==SINGLE.pack(target),"physical F32")
            sq = [(a0-t)**2 for a0,t in zip(actual[name],y)]
            raw = [(mu+s*(2*a0-1)/(1-abs(2*a0-1))-t)**2 for a0,t in zip(actual[name],units)]
            measured[name].append(sq+raw)
        require(rows==digest.hexdigest(),"issued physical chain")
        if j%32==31:
            continue
        for (m,a,i),(stats,w,g) in state.items():
            if a=="frozen":
                continue
            name = m+"."+a
            _,*probes = logs[name][i]
            if probes:
                learn(stats,probes,y[i])
            if a.startswith("search"):
                g = GRID[stats[5:].index(min(stats[5:]))]
            elif a not in ("fixed","fixed1"):
                g = selected(stats)
            z = zs[m,i][1]
            for lo,hi,k in ((0,12,0),(12,20,1)):
                denom = 1+math.sumprod(z[lo:hi],z[lo:hi])
                for v in range(lo,hi):
                    w[v] = .875*w[v]+g[k]*((y[i]-p[name][i])*z[v]/denom)
            state[m,a,i] = [stats,w,g]
    require(offset==len(physical),"complete rows")
    for name,events in measured.items():
        m,a = name.split(".")
        for i,c in enumerate(task["risk"][name]):
            near(c["remaining"],risk[m,a,i][2],"terminal")
            require(all(c[k]==v for k,v in seen[m,a,i].items()),"deployment accounting")
        scores = task["protected"][name]
        for part,values in (("full",events),("first",events[:32]),("after",events[32:])):
            for j,v in enumerate(list(zip(*values))[:3]):
                near(mean(v),scores[part][j],"protected MSE")
        for j,v in enumerate(list(zip(*events))[3:]):
            near(math.sqrt(mean(v)),scores["rmse"][j],"protected RMSE",1e-8)
    return dict(raw=original,checks={k:[len(v),max(v)] for k,v in errors.items()})


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--result",type=Path,required=True)
    for name in ("future","private","energy","old"):
        cli.add_argument("--"+name,type=Path)
    args = cli.parse_args()
    result = json.loads(load(args.result))
    out = public(result)
    if args.private:
        meta = json.loads(load(D/"INPUTS.json"))
        old,peak = old_rows(args.old,args.energy,meta)
        out["physical_peak"] = peak
        cp = load(args.private/"exchange.json")
        require(sha(cp)==result["checkpoint_sha256"]==json.loads(load(D/"RESULT.json"))["checkpoint_sha256"],
                "historical checkpoint")
        checkpoints = json.loads(cp)
        out["source"] = source_checkpoint_check(args.old,args.energy,checkpoints)
        L = factors(old)
        tasks = meta["tasks"] if result["development"] else json.loads(load(
            HOME/"research"/"hcsn_exchange32_20261229"/"INPUTS.json"))["tasks"]
        out["verified"] = {k:replay(args,k,v,tasks[k],checkpoints,old,L) for k,v in result["tasks"].items()}
    print(exact_bytes(out).decode(),end="")


if __name__=="__main__":
    main()
