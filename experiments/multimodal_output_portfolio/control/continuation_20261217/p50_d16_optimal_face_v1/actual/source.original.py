"""Bounded exact D16 search on an already verified P50 optimal dual face.
No model, pricing, LP, exponential or logarithm evaluation.
"""
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
DOMAINS = ("public_history", "actor_feature")
MAX_ROOT_COMBINATIONS = 4096
MAX_TOTAL_COMBINATIONS = 32768
GRID = 1 << 192
CAPS = {"source.original.py": 32768, "input.original.json": 8192,
        "FACES.json": 8388608, "RESULT.json": 131072,
        "RECEIPT.json": 16384, "ARTIFACT_MANIFEST.json": 16384}
START_CPU = time.process_time()
START_WALL = time.monotonic()
CHECKS = 0

def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def fraction(pair):
    need(isinstance(pair, list) and len(pair) == 2, "rational pair")
    value = F(int(pair[0]), int(pair[1]))
    need(value.numerator.bit_length() <= 4096 and value.denominator.bit_length() <= 4096,
         "bounded saved fraction")
    return value

def packed(value):
    return [str(value.numerator), str(value.denominator)]

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def deadline():
    need(time.process_time()-START_CPU < 35 and time.monotonic()-START_WALL < 55,
         "active bounded enumeration budget")

def local_counts():
    # All positive five-compositions of 16, in lexical order, before P50 filtering.
    all_words = []
    for a in range(1, 13):
        for b in range(1, 14-a):
            for c in range(1, 15-a-b):
                for d in range(1, 16-a-b-c):
                    e = 16-a-b-c-d
                    if e >= 1:
                        all_words.append((a, b, c, d, e))
    need(len(all_words) == 1365 and len(set(all_words)) == 1365, "all positive compositions")
    legal = [n for n in all_words if max(n) <= 10 and
             all(2*n[i]+n[j] <= 22 for i in range(5) for j in range(5) if i != j)]
    need(legal == sorted(legal), "canonical count order")
    return all_words, legal

def matrix(pairs):
    eq, minimum, caps, pair_rows = [], [], [], []
    def row(terms, rhs):
        return (tuple(sorted((j,F(q)) for j,q in terms)), F(rhs))
    for h in range(9):
        terms = [(5*h+i, 1) for i in range(5)]
        if h:
            terms.append(((h-1)//2, F(-1,2)))
        eq.append(row(terms, 0 if h else 1))
    for left,right in pairs:
        for i in range(5):
            eq.append(row([(5*left+i,-1),(5*right+i,1)],0))
    for h in range(9):
        for i in range(5):
            t=[(5*h+i,1)]
            if h: t.append(((h-1)//2,F(-1,32)))
            minimum.append(row(t,0 if h else F(1,16)))
            t=[(5*h+i,-1)]
            if h: t.append(((h-1)//2,F(10,32)))
            caps.append(row(t,0 if h else F(-10,16)))
        for i in range(5):
            for j in range(5):
                if i == j: continue
                t=[(5*h+i,-2),(5*h+j,-1)]
                if h: t.append(((h-1)//2,F(22,32)))
                pair_rows.append(row(t,0 if h else F(-22,16)))
    return eq, minimum+caps+pair_rows

def dot_row(row, x):
    return sum((q*x[j] for j,q in row[0]),F(0))

def original_row(row, context):
    need(all(j//45 == context for j,_,_ in row["terms"]), "original row root")
    return (tuple(sorted((j-45*context,fraction([n,d])) for j,n,d in row["terms"])),
            fraction(row["rhs"]))

def count_slack_words(n):
    return [v-1 for v in n], [10-v for v in n], [
        22-2*n[i]-n[j] for i in range(5) for j in range(5) if i != j]

def occupancy512(table):
    x = [32*n for n in table[0]]
    for h in range(1,9):
        x.extend(table[0][(h-1)//2]*n for n in table[h])
    return x

def main():
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(40,41))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
    signal.signal(signal.SIGALRM,lambda *_: os._exit(124))
    signal.alarm(60)
    need(sys.version_info[:3] == (3,12,16) and len(sys.argv)==3,"fixed Python/arguments")
    src,inp=Path(__file__).read_bytes(),(ROOT/"INPUT.json").read_bytes()
    need(identity(src)["sha256"]==sys.argv[1] and identity(inp)["sha256"]==sys.argv[2],
         "frozen source and input")
    spec=json.loads(inp)
    need(spec["max_root_combinations"]==MAX_ROOT_COMBINATIONS and
         spec["max_total_combinations"]==MAX_TOTAL_COMBINATIONS,"fixed combination budgets")
    data={}
    for name,pin in spec["files"].items():
        need(pin["bytes"]<=1048576,"bounded input size")
        with Path(pin["path"]).open("rb") as stream: raw=stream.read(pin["bytes"]+1)
        need(identity(raw)=={k:pin[k] for k in ("bytes","sha256","git_blob")},"input identity "+name)
        data[name]=json.loads(raw)
    manifest=data["ARTIFACT_MANIFEST.json"]
    need(manifest["complete_publication"] is True,"original complete publication")
    manifest_rows={r["name"]:r for r in manifest["files"]}
    need(manifest_rows["SOURCE.original.py"]["computed_git_object"]==
         "b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd","frozen original solver")
    for name in spec["files"]:
        if name!="ARTIFACT_MANIFEST.json":
            need(manifest_rows[name]["sha256"]==spec["files"][name]["sha256"],
                 "original manifest "+name)
    public=data["MAPPING_PUBLIC.original.json"]
    feature=data["MAPPING_FEATURE.original.json"]
    cache=data["EXP_CACHE.original.json"]
    certificates=data["CERTIFICATES.json"]["complete_roots_only"]
    need(len(certificates)==16 and {(r["domain"],r["context"]) for r in certificates}==
         {(d,c) for d in DOMAINS for c in range(8)},"exactly sixteen completed roots")
    need(len(public["leaves"])==584 and len(public["variables"])==360 and
         len(public["equalities"])==112 and len(feature["equalities"])==232,
         "fixed full tree dimensions")
    need(public["leaves"]==feature["leaves"] and
         public["greater_equal_inequalities"]==feature["greater_equal_inequalities"],
         "same original leaf qualities and floors")
    need(cache["grid_bits"]==192 and len(cache["rows"])==408,"saved exponential cache")
    exp={r["reward_q32_raw"]:int(r["lower_grid_integer"]) for r in cache["rows"]}
    lower=[F(0)]*360
    quality=[[F(0)]*360 for _ in range(4)]
    for leaf in public["leaves"]:
        j=leaf["variable"]; chance=fraction(leaf["chance"])
        lower[j]+=chance*F(exp[leaf["reward_q32_raw"]],GRID)
        for m in range(4): quality[m][j]+=chance*fraction(leaf["quality"][m])
    original_all, legal=local_counts()
    faces=[]; summaries=[]; total_combinations=0
    for cert in certificates:
        deadline()
        domain,c=cert["domain"],cert["context"]
        original=public if domain=="public_history" else feature
        pairs=[(1,2)] if domain=="public_history" else [(1,2),(3,4),(5,6),(7,8)]
        E,G=matrix(pairs)
        old_E=[original_row(r,c) for r in original["equalities"]
               if r["terms"] and r["terms"][0][0]//45==c]
        need(sorted(E)==sorted(old_E),"all actual flow and alias equalities")
        qrows=[r for r in original["greater_equal_inequalities"]
               if r["kind"]=="quality" and r["context"]==c]
        Q=[quality[m][45*c:45*c+45] for m in range(4)]
        kappa=[]
        for m in range(4):
            matches=[r for r in qrows if r["modality"]==m]
            need(len(matches)==1,"one original quality floor")
            qr=original_row(matches[0],c)
            need(qr[0]==tuple((j,v) for j,v in enumerate(Q[m]) if v),"full original quality coefficients")
            kappa.append(qr[1])
        pi=[fraction(v) for v in cert["pricing"]["equality_dual"]]
        mu=[fraction(v) for v in cert["pricing"]["local_dual"]]
        lam=[fraction(v) for v in cert["pricing"]["quality_dual"]]
        need(len(pi)==len(E) and len(mu)==270 and len(lam)==4 and
             all(v>=0 for v in mu+lam),"full nonnegative dual")
        cc=lower[45*c:45*c+45]
        columns=[sum((pi[i]*dict(E[i][0]).get(j,F(0)) for i in range(len(E))),F(0))+
                 sum((mu[i]*dict(G[i][0]).get(j,F(0)) for i in range(270)),F(0))+
                 sum((lam[m]*Q[m][j] for m in range(4)),F(0)) for j in range(45)]
        need(columns==cc,"all forty-five original dual columns")
        L=sum((a*r[1] for a,r in zip(pi,E)),F(0))+sum((a*r[1] for a,r in zip(mu,G)),F(0))+sum((a*k for a,k in zip(lam,kappa)),F(0))
        need(L==fraction(cert["full_dual_value"])==fraction(cert["cost_interval_same_primal"][0]),
             "original primal-dual optimum")
        x=[fraction(v) for v in cert["primal_occupancy"]]
        need(len(x)==45 and all(dot_row(r,x)==r[1] for r in E) and
             all(dot_row(r,x)>=r[1] for r in G) and
             all(sum((Q[m][j]*x[j] for j in range(45)),F(0))>=kappa[m] for m in range(4)) and
             sum((cc[j]*x[j] for j in range(45)),F(0))==L,"original optimal primal")
        D=math.lcm(*(v.denominator for row in Q for v in row),*(k.denominator for k in kappa))
        need(D.bit_length()<=72,"bounded quality lattice")
        Qi=[[int(v*D) for v in row] for row in Q]
        Ki=[int(k*D) for k in kappa]
        need(all(F(Qi[m][j],D)==Q[m][j] for m in range(4) for j in range(45)) and
             all(F(Ki[m],D)==kappa[m] for m in range(4)),"exact quality integer lattice")
        node_candidates=[]
        for h in range(9):
            mn=mu[5*h:5*h+5]; cp=mu[45+5*h:45+5*h+5]; pr=mu[90+20*h:90+20*h+20]
            candidates=[]
            for n in legal:
                a,b,d=count_slack_words(n)
                if all(mult==0 or slack==0 for mult,slack in zip(mn+cp+pr,a+b+d)):
                    candidates.append(n)
            node_candidates.append(candidates)
        used=set(); groups=[]
        for left,right in pairs:
            groups.append([left,right]); used.update((left,right))
        groups.extend([h] for h in range(9) if h not in used)
        groups.sort(key=lambda group:group[0])
        choices=[sorted(set.intersection(*(set(node_candidates[h]) for h in group))) for group in groups]
        combinations=math.prod(len(values) for values in choices)
        face={"domain":domain,"context":c,"node_candidates":node_candidates,
              "groups":groups,"group_candidates":choices,"face_combinations":combinations,
              "quality_lattice_D":str(D),"quality_integer_rows":Qi,
              "quality_floor_integer":Ki,"positive_quality_dual":[m for m in range(4) if lam[m]>0],
              "trials":[]}
        summary={"domain":domain,"context":c,"group_candidate_counts":[len(v) for v in choices],
                 "face_combinations":combinations,"original_cost_lower":packed(L)}
        if combinations>MAX_ROOT_COMBINATIONS or total_combinations+combinations>MAX_TOTAL_COMBINATIONS:
            summary.update(status="UNKNOWN_FACE_COMBINATION_BUDGET",strict_cost_gap=None)
            faces.append(face);summaries.append(summary);continue
        total_combinations+=combinations
        feasible_optima=0
        for choice in itertools.product(*choices):
            deadline()
            table=[None]*9
            for group,n in zip(groups,choice):
                for h in group: table[h]=n
            xn=occupancy512(table)
            xx=[F(n,512) for n in xn]
            need(all(dot_row(r,xx)==r[1] for r in E) and all(dot_row(r,xx)>=r[1] for r in G),
                 "enumerated full original local feasibility")
            need(all(mult*(dot_row(r,xx)-r[1])==0 for mult,r in zip(mu,G)),
                 "enumerated full local complementary slackness")
            margins=[sum(Qi[m][j]*xn[j] for j in range(45))-512*Ki[m] for m in range(4)]
            valid=all(v>=0 for v in margins) and all(lam[m]==0 or margins[m]==0 for m in range(4))
            cost_gap=sum((cc[j]*xx[j] for j in range(45)),F(0))-L
            need(cost_gap==sum((lam[m]*F(margins[m],512*D) for m in range(4)),F(0)),
                 "complete cost gap identity on local face")
            if valid:
                need(cost_gap==0,"valid D16 policy attains original lower LP")
                feasible_optima+=1
            face["trials"].append({"counts":table,"quality_margin_numerators":margins,
                                   "quality_margin_denominator":str(512*D),
                                   "all_quality_and_positive_dual_equalities":valid,
                                   "lower_cost_gap":packed(cost_gap)})
        need(len(face["trials"])==combinations,"complete bounded face enumeration")
        if feasible_optima:
            summary.update(status="D16_OPTIMUM_EXISTS_ON_FIXED_ROOT",feasible_optima=feasible_optima,
                           strict_cost_gap=packed(F(0)),true_exponential_separation_proved=False)
        else:
            gaps=[v/512 for v in mu if v>0]+[v/(512*D) for v in lam if v>0]
            need(bool(gaps),"nontrivial dual defect")
            delta=min(gaps)
            upper=fraction(cert["cost_interval_same_primal"][1])
            need(delta>0,"strict lattice defect lower bound")
            summary.update(status="NO_D16_ON_CMIN_OPTIMAL_FACE",feasible_optima=0,
                           strict_cost_gap=packed(delta),D16_true_cost_lower=packed(L+delta),
                           same_LP_primal_true_cost_upper=packed(upper),
                           true_exponential_separation_proved=L+delta>upper,
                           separation_lower=packed(L+delta-upper))
        faces.append(face);summaries.append(summary)
    complete=all(s["status"]!="UNKNOWN_FACE_COMBINATION_BUDGET" for s in summaries)
    report={"schema":"hepta.p50.d16-optimal-face.v1.result","status":"COMPLETE" if complete else "PARTIAL_UNKNOWN",
            "positive_compositions":len(original_all),"P50_integer_tables":len(legal),
            "total_face_combinations":total_combinations,"roots":summaries,
            "new_exp_log_model_pricing_LP_calls":0,"shared_NN_realization_claimed":False,
            "original_unguarded_F32_policy_class_certified":False,
            "conditional_scope":"fixed P50-admitted D16 policy class and original tree/floors",
            "global_prior":"1/8","checks":CHECKS}
    out=ROOT/"actual";out.mkdir(mode=0o700,exist_ok=False)
    written={}
    def save(name,raw):
        need(name in CAPS and name not in written and len(raw)<=CAPS[name],"output cap/name")
        with (out/name).open("xb") as stream: stream.write(raw)
        written[name]=identity(raw)
    save("source.original.py",src);save("input.original.json",inp)
    save("FACES.json",encode(faces));save("RESULT.json",encode(report))
    save("RECEIPT.json",encode({"source":identity(src),"input":identity(inp),
         "cpu_seconds_before_publication":time.process_time()-START_CPU,
         "wall_seconds_before_publication":time.monotonic()-START_WALL,
         "checks_before_publication":CHECKS,"single_process":True,"cgroup_enforced":False,
         "limits":{"CPU":[40,41],"AS":256<<20,"alarm":60,"affinity_count":1},
         "prefix_without_manifest_is_incomplete":True,"files_before_receipt":dict(written)}))
    save("ARTIFACT_MANIFEST.json",encode({"complete_publication":True,
         "manifest_excludes_itself":True,"status":report["status"],
         "files":[{"name":n,**v} for n,v in sorted(written.items())]}))
    print(json.dumps({"status":report["status"],"P50_integer_tables":len(legal),
          "total_face_combinations":total_combinations,
          "roots":[{k:r[k] for k in ("domain","context","status","face_combinations")} for r in summaries]}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
