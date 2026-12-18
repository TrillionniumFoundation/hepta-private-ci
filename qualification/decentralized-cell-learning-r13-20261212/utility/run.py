"""Offline audit design on a fixed public symbolic archive. No effect or settlement."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import json
import archive
from archive import N, PAIRS, PRICES, np
import exact

BASE=Path(__file__).resolve().parent
BUDGET=200
SEED=20655173
REPS=1024


def decimal(x):
    return round(float(x),9)


def get_scenarios(a,b):
    d=archive.contrast(a,b)
    zero={level:archive.population(a,b,0,level) for level in ("outputs","length","names")}
    priced=archive.population(a,b,1,"names")
    masks={key:np.array([i for i,(l,u,x) in enumerate(rows) if u>l],int)
           for key,rows in zero.items()}
    assert set(masks["names"])<=set(masks["length"])<=set(masks["outputs"])
    pools={"naive":N,**{key:len(ids) for key,ids in masks.items()}}
    m=pools["names"]
    assert all(u-l in (0,1) for l,u,x in zero["names"])
    assert all(u-l==r-p and v-p==x-l for (l,u,x),(p,r,v)
               in zip(zero["names"],priced,strict=True))
    # The label-dependent hit/false values are kept separate from the design.
    bits=np.array([x-l for l,u,x in zero["names"] if u>l],int)
    k=int(bits.sum())
    offset=sum(l for l,u,x in zero["names"])
    assert d["false"]==offset-sum(l for l,u,x in priced)
    budget=F(d["fixed_cost_64"],64)
    cases=[]
    tables=[]
    for h in PRICES:
        base=offset-h*d["false"]
        cut=d["fixed_cost_64"]//64-base
        margin=F(base+k)-budget
        assert margin==F(d["hit"]-h*d["false"])-budget
        table=exact.boundaries(m,cut)
        tables.append(np.array(table,dtype=np.int32))
        stats=exact.summary(m,k,cut,table)
        curve,total=exact.full_gain_cdf(m,k,cut,table)
        assert 20*curve[stats["p95_correct"]]>=19*total
        if 0<=cut<m:
            # Independent of actual archive outcomes. Composite sign errors
            # are maximal at the adjacent boundary populations.
            pos,_,size=exact.distribution(m,cut,table)
            false_positive=F(sum(pos),size)
            _,neg,size=exact.distribution(m,cut+1,table)
            false_negative=F(sum(neg),size)
            assert max(false_positive,false_negative)<=F(1,exact.RISK_DEN)
        else:
            false_positive=false_negative=F(0)
        floor=exact.optimal_p95(m,k,cut)
        assert stats["p95_correct"]>=floor
        # With zero risk, all completions must have the same sign.
        min_successes=max(0,cut+1 if k>cut else m-cut)
        favorable=k if k>cut else m-k
        deterministic_mean=F(min_successes*(m+1),favorable+1)
        plus,minus,total=exact.distribution(m,k,table)
        mean=F(sum(i*(x+y) for i,(x,y) in enumerate(zip(plus,minus))),total)
        cost={k0:decimal(mean*F(pool+1,m+1)) for k0,pool in pools.items()}
        matched={k0:decimal(exact.same_budget(pool,m,BUDGET,curve,total))
                 for k0,pool in pools.items()}
        d_count=pools["outputs"]
        threshold=(F(d_count)-mean)/d_count if d_count else None
        # Conditional accounting scenario. Integer lengths and names must
        # already be trusted. No claims about a market price for either.
        pre=F(d_count,32)+F(pools["length"],8)
        n_budget=(F(BUDGET)-pre)//1
        paid_correct=exact.same_budget(m,m,n_budget,curve,total) if n_budget>=0 else F(0)
        gross=margin*F(sum(plus),total)
        units=pre+mean
        fees=[F(1,64),F(1,16),F(1)]
        economics=dict(screen_units=str(pre),total_units=decimal(units),
                       paid_sample_capacity=max(0,min(n_budget,m)),screen_affordable=pre<=BUDGET,
                       paid_correct_at_budget=decimal(paid_correct),
                       acceptance_probability=decimal(F(sum(plus),total)),
                       break_even_full_check_fee=decimal(gross/units)
                           if units and gross>0 else None,
                       expected_net_by_check_fee={str(f):decimal(gross-units*f) for f in fees})
        cases.append(dict(h=h,cut=cut,margin=str(margin),gain=bool(margin>0),
                      prior_net_bounds=[str(base-budget),str(base+m-budget)],
                      zero_error_min_cert=min_successes,
                      zero_error_random_mean=decimal(deterministic_mean),
                      pointwise_lower_p95_correct=floor,anytime=stats,
                      max_type_I=decimal(false_positive),max_type_II=decimal(false_negative),
                      mean_by_pool=cost, prob_correct_by_budget=matched,economics=economics,
                      max_name_query_cost_vs_all_disagreements=decimal(threshold)
                          if threshold is not None else None))
    item=dict(pair=[a.name,b.name],delta=d,pools=pools,
              score_offset=offset,successes=k,cases=cases)
    return item,(masks,bits,tables)


def pooled(plans):
    subsets={k:sorted(set().union(*(set(masks[k]) for masks,bits,tabs in plans)))
             for k in ("outputs","length","names")}
    singles={k:sum(len(masks[k]) for masks,bits,tabs in plans) for k in subsets}
    rng=np.random.default_rng(SEED)
    ids=np.array(subsets["names"])
    ranks=np.zeros(N,int)
    costs=[]
    first=[]
    err=0
    errors=[]
    for rep in range(REPS):
        ranks[ids]=rng.permutation(len(ids))
        paid=np.zeros(N,bool)
        separate=0
        bad=False
        for pair_idx,(masks,bits,tables) in enumerate(plans):
            active=masks["names"]
            order=np.argsort(ranks[active])
            t=np.concatenate(([0],np.cumsum(bits[order])))
            stops=[]
            for price_idx,rule in enumerate(tables):
                ended=(t<=rule[:,0])|(t>=rule[:,1])
                assert ended[-1]
                n=int(np.argmax(ended))
                gain=t[n]>=rule[n,1]
                truth=t[-1]>=rule[-1,1]
                bad |= bool(gain!=truth)
                if gain!=truth:
                    errors.append(dict(rep=rep,pair=list(PAIRS[pair_idx]),h=PRICES[price_idx],
                                       n=n,observed=int(t[n]),true_count=int(t[-1]),
                                       sequence_count_interval=list(exact.confidence(len(bits),n,int(t[n]))),
                                       false_gain=bool(gain)))
                stops.append(n)
            n=max(stops)
            paid[active[order[:n]]]=True
            separate+=n
            if rep==0:
                first.append(dict(stops=stops,observed=int(t[n]),
                                  count_interval=list(exact.confidence(len(bits),n,int(t[n])))))
        err+=bad
        costs.append((separate,int(paid.sum())))
    scores=np.array(costs)
    d_count=len(subsets["outputs"])
    cheap=len(subsets["length"])
    exact_all=len(subsets["names"])
    return dict(seed=SEED,replications=REPS,
                aggregate_counts=singles,unique_counts={k:len(v) for k,v in subsets.items()},
                exact_checked_first_run=first,
                simulated_any_sign_error=err,simulated_errors=errors,
                mean_separate_reusing_prices=float(scores[:,0].mean()),
                mean_shared=float(scores[:,1].mean()),
                shared_p05_p50_p95=np.quantile(scores[:,1],[0.05,0.5,0.95],
                                            method="higher").tolist(),
                exact_no_sampling_hybrid_cost_at_1_32_and_1_8=
                    str(F(d_count,32)+F(cheap,8)+exact_all),
                shared_simulated_cost_at_1_32_and_1_8=
                    str(F(d_count,32)+F(cheap,8)+F(int(scores[:,1].sum()),REPS)))


def run():
    inputs=archive.inputs()
    records=archive.records()
    assert len(PAIRS)*20==exact.RISK_DEN
    tiny=exact.tiny_checks()
    plans=[]
    results=[]
    for a,b in PAIRS:
        item,plan=get_scenarios(records[a],records[b])
        results.append(item)
        plans.append(plan)
    return dict(scope="fixed-public-symbolic-imitation-only",payment_authority=False,
                measured_business_gain=None,future_population_claim=False,
                input_sha256=inputs,exact_checks=tiny,matched_query_budget=BUDGET,
                alpha_per_pair=str(F(1,exact.RISK_DEN)),
                alpha_family=str(F(len(PAIRS),exact.RISK_DEN)),
                scores={k:p.audit() for k,p in records.items()},
                outcomes=results,portfolio=pooled(plans))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--print-results",action="store_true")
    opts=parser.parse_args()
    if not __debug__:
        raise RuntimeError("Assertions required. Use python -B.")
    result=run()
    if opts.print_results:
        print(json.dumps(result,indent=2,sort_keys=True))
    else:
        assert result==json.loads((BASE/"results.json").read_text())
        print("OK: 10 contrasts, 2 false-action prices, exact risk, power and 1024 shared-order trials.")
