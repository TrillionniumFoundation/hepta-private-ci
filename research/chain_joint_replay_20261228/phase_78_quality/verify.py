"""Paired count audit for two fixed, non-independent development panels. No model code."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from random import Random
import json,math

HERE=Path(__file__).resolve().parent
PROJECTION="6333a81bf548883eac2aa8ae48b64137b728c72b8c6fe56f7d464a18ef4e9f3b"
EXTRACT="d3f064505db600118ef3a6fb05bee88c15cd759febf4a8f95c3a9d936aec392a"
def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def pin(name,digest):
    b=(HERE/name).read_bytes()
    need(sha256(b).hexdigest()==digest,"frozen "+name)
    return b

def pp(x):
    return round(100*float(x),6)

def average(xs):
    return sum(xs,F(0))/len(xs)

def combine(groups):
    return tuple(map(sum,zip(*groups,strict=True)))

def weighted_row(counts):
    return F(counts[1]-counts[2],sum(counts))

def cells(groups):
    return [weighted_row(x) for x in groups]

def core(groups):
    a,w,l,b=combine(groups)
    x=cells(groups)
    return dict(rows=a+w+l+b,groups=len(groups),both_correct=a,left_only=w,right_only=l,both_wrong=b,
        left_total=a+w,right_total=a+l,pooled_pp=pp(weighted_row((a,w,l,b))),
        equal_group_pp=pp(average(x)),equal_group_fraction=str(average(x)),
        group_win_loss_tie=[sum(v>0 for v in x),sum(v<0 for v in x),x.count(0)])

def influence(groups):
    agg=combine(groups)
    eq=cells(groups)
    n=len(groups)
    loo_eq=[(sum(eq)-x)/(n-1) for x in eq]
    loo_row=[weighted_row(tuple(a-b for a,b in zip(agg,v))) for v in groups]
    sizes=[sum(v) for v in groups]
    d=core(groups)
    g,l,_=d["group_win_loss_tie"]
    nt=g+l
    votes=F(min(2**nt,2*sum(math.comb(nt,i) for i in range(min(g,l)+1))),2**nt)
    d.update(largest=max(sizes),singletons=sizes.count(1),largest_fraction=round(max(sizes)/sum(sizes),6),
             effective_group_count_from_row_weights=round(sum(sizes)**2/sum(x*x for x in sizes),6),
             groups_with_any_difference=sum(bool(x[1]+x[2]) for x in groups),
             leave_one_equal_pp=[pp(min(loo_eq)),pp(max(loo_eq))],
             leave_one_pooled_pp=[pp(min(loo_row)),pp(max(loo_row))],
             conditional_sign_two_sided=str(votes))
    # Bounded paired group outcomes in [-1,1]. Requires independence between
    # groups, fixed weights and a declared estimand. No such claim for these data.
    for name,ws in (("equal",[F(1,n)]*n),("pooled",[F(v,sum(sizes)) for v in sizes])):
        m=sum(w*x for w,x in zip(ws,eq))
        radius=math.sqrt(2*math.log(40)*float(sum(w*w for w in ws)))
        d["conditional_Hoeffding95_"+name+"_pp"]=[pp(max(-1,float(m)-radius)),pp(min(1,float(m)+radius))]
    return d

def boot(groups):
    # The entire four-cell pair moves together. Solely a sensitivity summary,
    # not an external performance interval. Keep draws reproducible and paired.
    rng=Random(2026122878)
    n=len(groups)
    rows=[sum(g) for g in groups]
    deltas=[g[1]-g[2] for g in groups]
    scale=math.lcm(*rows)
    units=[v*(scale//a) for v,a in zip(deltas,rows)]
    macro=[]
    micro=[]
    count=20000
    for _ in range(count):
        order=[rng.randrange(n) for _ in range(n)]
        macro.append(sum(units[i] for i in order))
        micro.append(sum(deltas[i] for i in order)/sum(rows[i] for i in order))
    def bounds(x,div=1):
        x.sort()
        return [pp(F(x[k],div) if div!=1 else x[k]) for k in [count//40-1,count-count//40-1]]
    return dict(draws=count,seed=2026122878,pooled_pp=bounds(micro),equal_group_pp=bounds(macro,scale*n))

def summarize(panel,pairs,history):
    records=panel["files"]
    need(len(records)==(87 if history else 85),"file count")
    expected=784 if history else 546
    need(sum(record[2] for record in records)==expected,"panel size")
    for source,module,n,groups in records:
        need(len(groups)==len(pairs) and 0<=module<=2 and n>0,"groups")
        need(all(len(g)==4 and sum(g)==n and all(type(v) is int and v>=0 for v in g) for g in groups),"pair counts")
    contrasts={}
    for j,(left,right) in enumerate(pairs):
        g=[x[3][j] for x in records]
        item=core(g)
        need(item["left_total"]==panel["arm_hits"][left] and item["right_total"]==panel["arm_hits"][right],"aligned totals")
        contrasts[left+"__"+right]=item
    by_source=defaultdict(list)
    by_class=defaultdict(list)
    for src,cl,n,all_pairs in records:
        by_source[src].append(all_pairs[0])
        by_class[cl].append(all_pairs[0])
    files=[x[3][0] for x in records]
    sources=[combine(group) for _,group in sorted(by_source.items())]
    classes=[combine(group) for _,group in sorted(by_class.items())]
    left=panel["arm_hits"]["quadratic3"]
    right=panel["arm_hits"]["lexical3"]
    # Sharp bounds with a fixed row count and no exchangeability assumption,
    # if every unscored row could favor either arm. No claim about unseen data.
    largest=max(files,key=sum)
    rest=tuple(a-b for a,b in zip(combine(files),largest))
    out={"arms":len(panel["arm_hits"]),"distinct_correctness_vectors":panel["distinct_hit_vectors"],
         "fixed_primary_by_file":influence(files),"by_label":{str(i):core(by_class[i]) for i in sorted(by_class)},
         "by_source":{str(i):core(by_source[i]) for i in sorted(by_source)},
         "remove_largest_file_once_pooled_pp":pp(weighted_row(rest)),
         "source_unit":"old_split" if history else "crate",
         "equal_label_pp":pp(average(cells(classes))),
         "all_file_pair_counts":contrasts,"file_resample_sensitivity":boot(files),
         "left_3_rounds":[panel["arm_hits"]["quadratic"+str(i)] for i in (1,2,3)],
         "reference_3_rounds":[panel["arm_hits"]["lexical"+str(i)] for i in (1,2,3)]}
    if not history:
        need(len(sources)==6 and sorted(len(v) for v in by_class.values())==[6,9,70],"six active crates")
        out["fixed_primary_by_crate"]=influence(sources)
        out["crate_resample_sensitivity"]=boot(sources)
        out["equal_label_then_file_pp"]=pp(average([average(cells(v)) for v in by_class.values()]))
        out["equal_label_then_crate_pp"]=pp(average([average([weighted_row(combine(by_source[k]))
            for k in sorted({row[0] for row in records if row[1]==label})]) for label in sorted(by_class)]))
    return out

def main():
    data=json.loads(pin("projection.json",PROJECTION))
    pin("extract.py",EXTRACT)
    need(data["pairs"][0]==["quadratic3","lexical3"],"prespecified comparison")
    m=data["filters_reported"]
    need(m["retained"]+m["cross_file"]+m["previous"]==m["distinct"]==742 and
         data["source_distinct_blobs"]==sum(data["source_file_counts"])==m["files_considered"]==88,"published census")
    h=summarize(data["history"],data["pairs"],True)
    t=summarize(data["later"],data["pairs"],False)
    need((h["fixed_primary_by_file"]["left_only"],h["fixed_primary_by_file"]["right_only"])==(22,20),"older panel")
    need((t["fixed_primary_by_file"]["left_only"],t["fixed_primary_by_file"]["right_only"])==(16,23),"later panel")
    need(t["fixed_primary_by_file"]["equal_group_fraction"]=="-32923/34343400","equal files")
    need(data["historical_190"]==[118,1,7,64],"historical pair")
    result={"projection_sha256":PROJECTION,"source_names":data["packages"],"old_190_contingency":data["historical_190"],
            "phase61":h,"phase63":t,"new_independent_training_tasks":0,
            "independent_generalization_interval_identified":False,"decision":"NO_UPDATE"}
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
