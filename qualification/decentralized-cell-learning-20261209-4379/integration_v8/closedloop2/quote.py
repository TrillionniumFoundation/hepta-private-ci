"""Isolated sequential simulations with no unobserved inventory supplied to a policy."""
from rankers import *

CACHE_MODES=('local_profile','fixed_snapshot','snapshot_and_local')
PLANNED=RANKS+list(CACHE_MODES)


def read_until_hit(q,planned,fetch,cache):
    """The policy sees an order and prior observations only. No oracle information."""
    calls=0
    used=[]
    for p in planned:
        check(p in q.lines,'argument outside history')
        if cache is not None and p in cache:
            got=cache[p]
        else:
            got=fetch(p)
            if cache is not None:cache[p]=got
            calls+=1
        used.append(p)
        quote=winner(q,p,got)
        if quote is not None:
            return Outcome(quote,q.status,used,calls)
    return Outcome(None,q.status,used,calls)


def cached_lower(gold,cached):
    # Evaluated after trajectory generation.
    hidden=gold.candidates-set(cached)
    hit={z.product for z in gold.labels}
    return 0 if hit-hidden else (1 if hit else len(hidden))


def signature(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).digest()


def evaluate_person(raw,uid,tools,model):
    integrity=[]
    reference=truth(raw,uid)
    results={};calls={}
    for method in PLANNED:
        shared=method in ('local_profile','snapshot_and_local')
        view=view_for(raw,uid)
        before=signature(view)
        shared_frame=prefix(tools,view) if shared else None
        cache=dict(model['training']) if method=='snapshot_and_local' else {}
        rows=[]
        for j,g in enumerate(reference):
            frame=shared_frame if shared else prefix(tools,view)
            q=frame.requests[j]
            current=(cache if shared else dict(model['training']) if method=='fixed_snapshot' else None)
            # Only earlier receipts or same-generation training receipts count as cached.
            known=set(current or ())
            if method in CACHE_MODES:
                planned=sorted(order(STATIC,q,model),key=lambda p:priority(q,p,current))
            else:planned=order(method,q,model)
            check(set(planned)==set(q.lines),'ranking coverage')
            if method!='lines_no_cache':check(len(planned)==len(q.lines),'duplicate product')
            def fetch(p):return receive(tools,view,frame,p)
            observed=read_until_hit(q,planned,fetch,current)
            score(q,g,observed)
            lower=cached_lower(g,known)
            check(observed.calls>=lower,'call bound')
            check(frame.prefix==g.receipt,'profile count')
            if method not in CACHE_MODES:check(not known and lower==oracle(g)[0],'fresh bound')
            rows.append((observed.calls,lower,frame.prefix if not shared or j==0 else 0))
            if method=='first':
                m=len(g.candidates)
                hit={z.product for z in g.labels}
                hist=set(model['archive'])&g.candidates
                live=set(model['training'])&g.candidates
                tier='empty' if not m else 'all' if len(live)==m else 'some' if live else 'none'
                integrity.append(dict(candidates=m,hits=len(hit),answer=int(bool(hit)),
                    opportunity=int(0<len(hit)<m),tier=tier,step=j,scope=q.status[0],
                    n_lines=len(q.line_order),repeat_candidates=len(q.line_order)-m,
                    prior_archived=len(hist),prior_training=len(live),
                    positives_known_archived=int(bool(hist&hit)),positives_known_training=int(bool(live&hit)),
                    random_cost=oracle(g)[1],maximum=m-len(hit)+1 if hit else m,
                    relaxed_price_hits=sum(count(q,p)>0 for p in q.lines),
                    prices_equal=g.prices[0],prices_compared=g.prices[1],
                    price_key=(q.status[0],q.cap)))
        check(before==signature(view),'mutated simulator view')
        results[method]=rows
    return results,integrity


def signflip(delta):
    # Conditional symmetric-null tail over all 2^n assignments, keeping zero differences.
    dp=Counter({0:1})
    for x in delta:
        new=Counter()
        for t,n in dp.items():
            new[t+x]+=n
            new[t-x]+=n
        dp=new
    target=abs(sum(delta))
    check(sum(dp.values())==2**len(delta),'mass')
    return [sum(n for t,n in dp.items() if abs(t)>=target),2**len(delta)]


def paired(delta):
    n=len(delta)
    rng=np.random.default_rng(4379)
    boot=np.array(delta)[rng.integers(0,n,(20000,n))].mean(1)/9
    return dict(mean_saved_per_query=sum(delta)/(n*9),total_saved=sum(delta),
                profile_wins=sum(v>0 for v in delta),profile_losses=sum(v<0 for v in delta),
                profile_ties=delta.count(0),percentile_95=np.quantile(boot,[.025,.975]).tolist(),
                leave_one_out_range=[(sum(delta)-max(delta))/((n-1)*9),(sum(delta)-min(delta))/((n-1)*9)],
                conditional_two_sided=signflip(delta))


def summarize(records):
    audits=[a for _,info in records for a in info]
    costs={mode:[v for x,_ in records for v in x[mode]] for mode in PLANNED}
    flat=lambda mode:[x[0] for x in costs[mode]]
    reference=flat(STATIC)
    benchmark={}
    groups={}
    for mode in PLANNED:
        vals=flat(mode)
        dx=[x-y for x,y in zip(reference,vals)]
        grouped=[sum(dx[i:i+9]) for i in range(0,len(dx),9)]
        lower=sum(v[1] for v in costs[mode])
        prefix_calls=sum(v[2] for v in costs[mode])
        check(all(y>=z for y,z,_ in costs[mode]),'lower bound violation')
        benchmark[mode]=dict(queries=len(vals),strict=len(vals),product_calls=sum(vals),
            prefix_calls=prefix_calls,total_calls=sum(vals)+prefix_calls,lower_bound=lower,
            gap=sum(vals)-lower,at_bound=sum(v==g for v,g,_ in costs[mode]),
            paired_against_count_cheapest=paired(grouped))
    for category,predicate in {
        'empty':lambda r:r['tier']=='empty',
        'all_seen':lambda r:r['tier']=='all',
        'partly_seen':lambda r:r['tier']=='some',
        'none_seen':lambda r:r['tier']=='none',
        'opportunity':lambda r:r['opportunity'],
        'no_hit':lambda r:not r['answer'] and r['candidates']>0,
        'all_hit':lambda r:r['candidates']>0 and r['hits']==r['candidates'],
        'archive_hit':lambda r:r['positives_known_archived'],
        'no_archive_coverage':lambda r:r['candidates']>0 and not r['prior_archived'],
        'noncancelled':lambda r:r['scope']=='noncancelled',
        'open':lambda r:r['scope']=='open',
        'delivered':lambda r:r['scope']=='delivered'}.items():
        indices=[i for i,a in enumerate(audits) if predicate(a)]
        groups[category]=dict(queries=len(indices),profiles=len({i//9 for i in indices}),
                             costs={m:sum(costs[m][i][0] for i in indices) for m in PLANNED},
                             fresh_lower=sum(costs['first'][i][1] for i in indices))
    uni=sum((r['random_cost'] for r in audits),Fraction(0))
    diagnostics=dict(profiles=len(records),queries=len(audits),
        distinct_price_filter_profile_cases=sum(len({r['price_key'] for r in entries}) for _,entries in records),
        uniform_cost=[uni.numerator,uni.denominator],uniform_total=float(uni),
        price_comparisons_single_pass=sum(r['prices_compared'] for r in audits if r['step']==0),
        matching_prices_single_pass=sum(r['prices_equal'] for r in audits if r['step']==0))
    for name in ('candidates','hits','answer','opportunity','n_lines','repeat_candidates','prior_archived',
                 'prior_training','positives_known_archived','positives_known_training','maximum','relaxed_price_hits'):
        diagnostics[name]=sum(r[name] for r in audits)
    for mode in RANKS:
        if mode!='lines_no_cache':
            check(benchmark[mode]['product_calls']<=diagnostics['maximum'],'ordering upper bound')
    return dict(policy=benchmark,groups=groups,diagnostics=diagnostics)


def main():
    check(json.loads((ROOT/'REPORT.json').read_bytes())['reports']['test']['closed']['clean']['archive']['strict']==7,
          'earlier failure changed')
    tools=modules()
    raw=catalog()
    ids=splits()
    uid={profile(key):key for key in raw['users']}
    history,audit=historical(ids['train'])
    cases,acquisition=train_cases(raw,tools,{p:uid[p] for p in ids['train']})
    fixed=fit(cases,history)
    frozen=signature(fixed['summary'])
    out={}
    for scope,owners in ids.items():
        records=[]
        for p in owners:
            model=fit(cases,history,p) if scope=='train' else fixed
            records.append(evaluate_person(raw,uid[p],tools,model))
        out[scope]=summarize(records)
    check(signature(fixed['summary'])==frozen,'training drift')
    calls=sum(v['total_calls'] for s in out.values() for v in s['policy'].values())
    pins={p:sha256((HERE/p).read_bytes()).hexdigest() for p in ('market.py','rankers.py','quote.py','PLAN.json')}
    print(json.dumps(dict(history=audit,training_acquisition=acquisition,fixed=fixed['summary'],reports=out,
                          pins=pins,evaluation_calls=calls,total_calls=calls+sum(acquisition.values()),
                          design='paired simulation per retail profile, grouped by profile, training leave-one-out'),
                     indent=2,sort_keys=True))


if __name__=='__main__':main()
