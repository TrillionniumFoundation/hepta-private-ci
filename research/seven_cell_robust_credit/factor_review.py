"""Check arm identities, algebra of contrasts, support of every bin and receipt linkage."""
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scale_audit import check

HERE = Path(__file__).resolve().parent
ARM = dict(E6="e6",Q46="q46",B17="b17",composed="naive_q46_b17",direct="ball_direct",
           adam="ball_adam",full="full_mlp_adam",joint="joint_b17_q")
BASE = "interval-E6"


def read(name):
    return json.loads((HERE/name).read_bytes())


def literal(file,item):
    tree = ast.parse((HERE/file).read_bytes())
    hits = [v.value for v in tree.body if isinstance(v,ast.Assign) and
            len(v.targets)==1 and isinstance(v.targets[0],ast.Name) and v.targets[0].id==item]
    check(len(hits)==1)
    return ast.literal_eval(hits[0])


def overlap(left,right):
    check(all(max(a,c)<=min(b,d) for a,b,c,d in zip(*left,*right,strict=True)))


def subtract(x,y):
    return [[a-b for a,b in zip(x[j],y[1-j],strict=True)] for j in (0,1)]


def audit():
    weights = {**literal("fresh_splice.py","WEIGHTS"),**literal("factor_run.py","EXTRA")}
    original = read("nine_audit.json")["nine"]["weights"]
    check(set(weights)==set(ARM) and all(weights[k]==original[v] for k,v in ARM.items()))
    log,now,reverse = [read("factor_"+tag+".json") for tag in ("receipt","result","back")]
    check(now["complete"] and not now["population_test"] and now["pairs"]==131072)
    check(now["fingerprint"]==reverse["raw"]==log["fingerprint"])
    check(log["old"]==sha256((HERE/"pairlog_result.json").read_bytes()).hexdigest())
    check(reverse["blocks"]==512 and reverse["pairs"]==1024 and reverse["counts"]["pmfs"]==40960)
    scope = read("pairlog_result.json")["prefixes"][-1]
    check(now["pmfs"]==scope["counts"]["complete_conditional_PMFs"]+log["counts"]["complete_conditional_PMFs"])
    check(now["pmfs"]==5242880 and now["scale"]==10**15 and now["grid"]==2**72)
    old = read("pairlog_empirical.json")
    check(now["labels"]==old["delta_labels"])
    by = Counter()
    tests = 0
    margins = {}
    for group,info in now["groups"].items():
        split,law = group.split("/")
        n = info["n"]
        check(n==(262144 if split=="pooled" else 131072))
        cmp = info["comparisons"]
        check(len(cmp)==17)
        v = old["groups"][group]
        check(cmp[BASE][:2]==[v["lo_1e15"],v["hi_1e15"]])
        for name,(lo,hi,passed,counts) in cmp.items():
            check(all(0<=y-x<=8 for x,y in zip(lo,hi,strict=True)))
            check(all(0<=x<=n for x in counts) and counts[-1]+counts[-2]<=n)
            check(counts[0]<=min(counts[1:3]))
            check(100*hi[-1]>=100*lo[0]+25*lo[1]+lo[2])
            check(100*lo[-1]<=100*hi[0]+25*hi[1]+hi[2])
            check((min(lo)>=0 and lo[-1]>0)==bool(passed))
            by[name] += passed
            tests += 1
        for a in (*sorted(set(ARM)-{"E6"}),"analytic"):
            overlap(cmp["interval-"+a][:2],subtract(cmp[BASE],cmp[a+"-E6"]))
        overlap(info["interaction"],subtract(cmp["interval-Q46"],cmp["analytic-E6"]))
        check(cmp["interval-Q46"][3][2]==cmp["analytic-E6"][3][2]==n)
        for a in ("Q46","analytic"):
            check(log["summary"][a+"/ties"]==log["summary"][a+"/side_diff"]==0)
        if split!="pooled":
            continue
        for a in ("Q46","analytic"):
            bins = {}
            for threshold in (0,1,3,5,10,20,51):
                total = Counter()
                for cohort in ("iid","ood"):
                    key = "/".join((cohort,law,a,str(threshold)))
                    z = log["calibration"].get(key,{})
                    check(0<=z.get("harm",0)<=z.get("change",0)<=z.get("submit",0))
                    total.update({k:z.get(k,0) for k in ("submit","wrong","change","harm")})
                bins[threshold] = [total[k] for k in ("submit","wrong","change","harm")]
            sums = list(map(sum,zip(*bins.values(),strict=True)))
            check(sums[0]==log["summary"][a+"/hia_diagnostic"])
            if a=="Q46":
                reference = scope["coverage"][law]
                check(sums==[reference[t] for t in ("submit","wrong","edits","harmful")])
            margins[law+"/"+a] = bins
    check(tests==102)
    return dict(empirical_groups=by,bins=margins,fields=["submit","wrong","changed","harmful"],
                tests=tests,backward_calls=sum(v for k,v in reverse["counts"].items() if k.endswith("/full")),
                all_calls=log["counts"]["policy_callback_returns"]+scope["counts"]["policy_callback_returns"])


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
