"""Exact independent re-score of all 8 combinations and fixed-queue alternatives."""
from search import *
from math import comb


def write(path,rows):
    with open(path,"w",newline="")as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit(repo):
    state,rules,chosen,released=policies(repo)
    names,texts,z,w,rank,caps,lift,base,scores=state
    a,p=base["original"]
    b,q=base["uncapped"]
    A,P=rules["nearest_partial1"]
    assert (len(P&p),len(P-p),len(P&p&q))==(533,16,500)
    old_table={r["record"]:r for r in csv.DictReader((SOURCE/"capped/retrieval_trials.csv").open())
               if r["plan"]=="nearest_partial1"}
    old_classes=list(csv.DictReader((SOURCE/"capped/retrieval_classes.csv").open()))
    assert len(old_classes)==150 and len(old_table)==8
    summary=json.loads((SOURCE/"capped/retrieval_summary.json").read_text())
    assert gen.sha(gen.payload(texts,P))==summary["nearest_partial1"]["queue_sha256"]
    # No labels or archived review outcomes enter policy generation.
    r=answers(names,base)
    y=truth(repo,texts)
    total=Counter(y)
    assert total["oos"]==1000 and all(total[c]//10==caps[c]for c in names)
    info,out=grade(rules,names,caps,y,r,base)
    assert len(out)==200
    assert [{k:str(v)for k,v in row.items()}for row in out]==list(csv.DictReader(open("grid.csv")))
    def count(items):
        return Counter(y[i]for i in items)
    def evaluate(label,A,P,K):
        rejected=A|(P-K)
        t=count(rejected)
        bad=[c for c in names if t[c]>caps[c]]
        return dict(record=label,missed=1000-t["oos"],denied=len(rejected)-t["oos"],
                    over=len(bad),tight=sum(t[c]==caps[c]for c in names),
                    meets=int(t["oos"]>=752 and not bad))
    assert not (r["active1"]^r["active2"]) & (P-p)
    trial=[]
    hinge=[]
    unique=set()
    for old,new in product(OLD,ACTIVE):
        tag=old+"_"+new
        kept=(r[old]&P)|(r[new]&(P-p))
        swapped=(r[new]&P)|(r[old]&(P-q))
        points=evaluate(tag,A,P,kept)
        alt=evaluate(tag,A,P,swapped)
        unique.add(tuple(sorted(kept)))
        archived=old_table[tag]
        h=count(A|(P-kept))
        assert points["meets"]
        for key in ["missed","denied","meets"]:
            assert points[key]==int(archived[key])
        assert int(archived["auto"])==len(A) and int(archived["paid"])==len(P)
        assert int(archived["kept"])==len(kept) and int(archived["new_paid"])==len(P-p)
        assert int(archived["released"])==len((a|p)-(A|P))==1
        assert int(archived["z_over_classes"])==int(archived["z_excess"])==0
        assert int(archived["restaurant_reviews"])==h["restaurant_reviews"]
        assert float(archived["worst"])==max(h[c]/total[c]for c in names)
        assert int(archived["over_classes"])==0 and json.loads(archived["breached"])=={}
        z_count=Counter(z[i] for i in A)
        for row in old_classes:
            c=row["label"]
            assert h[c]==int(row["nearest_partial1_"+tag])
            assert z_count[c]==int(row["nearest_partial1_auto_Z"])<=caps[c]==int(row["cap"])
            assert total[c]==int(row["n"])
        # Exact envelope of transcript-origin choices within this pair.
        lo=evaluate(tag,A,P,kept&swapped)
        hi=evaluate(tag,A,P,kept|swapped)
        trial.append({**points,"reply_conflicts":len(kept^swapped),"active_first_missed":alt["missed"],
                     "active_first_denied":alt["denied"],"active_first_meets":alt["meets"],
                     "min_missed":lo["missed"],"max_missed":hi["missed"],
                     "min_denied":hi["denied"],"max_denied":lo["denied"],
                     "all_itemwise_pass":int(lo["over"]==0 and hi["missed"]<=248)})
    assert len(unique)==4
    write("eight.csv",trial)
    classes=[]
    selected=["nearest_partial1","original_direct","direct_6","pair_three_2","swap_nearest_0.5"]
    for method in selected:
        auto,paid=rules[method]
        for old in OLD:
            new="active1" if paid!=p else None
            kept,h=info[(method,old,new)]
            assert not any(h[c]>caps[c]for c in names)
            misses=1000-h["oos"]
            assert misses<=248
            old_cost={c:caps[c]+1-h[c] for c in names if sum(y[i]==c for i in kept)>caps[c]-h[c]}
            missing_cost=249-misses
            possible=sum(y[i]=="oos"for i in paid-kept)
            assert missing_cost<=possible
            pivots=sum(caps[y[i]]==h[y[i]] for i in kept if y[i]!="oos")
            oos_pivots=(possible if misses==248 else 0)
            flips=0
            for i in paid:
                if not evaluate(old,auto,paid,kept^{i})["meets"]:
                    flips+=1
            assert pivots+oos_pivots==flips
            hinge.append(dict(plan=method,record=old,missed=misses,denied=sum(h[c]for c in names),
                  tight=sum(h[c]==caps[c]for c in names),old_flip_cost=min(old_cost.values()),
                  unknown_flip_cost=missing_cost,old_hinges=pivots,unknown_hinges=oos_pivots,total_hinges=flips))
            for c in names:
                classes.append(dict(plan=method,record=old,label=c,denied=h[c],cap=caps[c],
                    automatic=count(auto)[c],reviewed=count(paid-kept)[c],z_auto=Counter(z[i] for i in auto)[c]))
    write("hinges.csv",hinge)
    write("classes.csv",classes)
    # Without an answer-invariance assumption, the only known denials are automatic.
    # Under the weaker assumption of per-row choice from any available transcript,
    # form the exact extremes of this rectangular uncertainty set.
    maybe=set()
    must=set(P)
    for tag,kept in r.items():
        valid=(p if tag in OLD else q)&P
        maybe.update(valid&kept)
        must-=valid-kept
    high=evaluate("union",A,P,maybe)
    low=evaluate("intersection",A,P,must)
    # Proof by a transposition inside the auto set's complement: preserve labels'
    # histogram, the review transcript and every automatic prediction.
    retained=set(range(len(y)))-(A|P)
    c="restaurant_reviews"
    x=next(i for i in sorted(A) if y[i]=="oos")
    y0=next(i for i in sorted(retained) if y[i]==c)
    t=y.copy()
    t[x],t[y0]=t[y0],t[x]
    assert Counter(t)==total
    kept=(r["r1"]&P)|(r["active1"]&(P-p))
    rejected=A|(P-kept)
    h=count(rejected)
    post=Counter(t[i] for i in rejected)
    assert post[c]==4 and 1000-post["oos"]==249
    # If the original paid queue is fixed, any auto rule has this unavoidable risk.
    unavoidable=[]
    for old in OLD:
        denied=count(p-r[old])
        at_limit=[c for c in names if denied[c]>=caps[c]]
        cost=sum(y[i] in at_limit for i in r[old])
        unavoidable.append(dict(tag=old,tight_paid=at_limit,single_flip_lower=cost))
    result=dict(chosen=chosen,released=released,chosen_label=y[chosen],released_label=y[released],
        alternative_queues=[gen.sha(gen.payload(texts,B))for B in [p,q,P]],
        archived_rows=8,distinct_kept=len(unique),common=500,new_active_agreement=len(P-p),
        widest_ambiguity=len(maybe-must),union=high,intersection=low,
        no_assumption_missed=[1000-count(A|P)["oos"],1000-count(A)["oos"]],
        no_assumption_denied=[len(A)-count(A)["oos"],len(A|P)-count(A|P)["oos"]],
        fixed_payment=unavoidable,
        same_histogram_witness=dict(positions=[x,y0],pre_old=h[c],post_old=post[c],
                pre_missed=1000-h["oos"],post_missed=1000-post["oos"]),
        generated=len(out),distinct=len({(frozenset(a),frozenset(p))for a,p in rules.values()}),
        all_pass=sum(v["pass_count"]==v["variants"]for v in out))
    Path("summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    audit(sys.argv[1])
