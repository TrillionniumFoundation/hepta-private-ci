"""Prices and availability of every linked evaluation product are blocked from fitting."""
from quote import *


def run_case(view,tools,frame,gold,q,mode,learner):
    receipt=read_until_hit(q,order(mode,q,learner),lambda k:receive(tools,view,frame,k),None)
    score(q,gold,receipt)
    check(receipt.calls>=oracle(gold)[0],'bound')
    return receipt.calls


def main():
    raw=catalog()
    tools=modules()
    group=splits()
    ids={profile(u):u for u in raw['users']}
    old=json.loads((HERE/'QUOTES.json').read_bytes())
    cases,acquired=train_cases(raw,tools,{p:ids[p] for p in group['train']})
    history,_=historical(group['train'])
    records={}
    for split,profiles in group.items():
        totals=Counter()
        support=[]
        delta=[]
        for p in profiles:
            view=view_for(raw,ids[p])
            current=prefix(tools,view)
            totals['prefix_calls']+=current.prefix
            withheld=set().union(*(q.lines for q in current.requests))
            # Remove entire profiles before computing caps or fitting equation terms.
            available={k:v for k,v in cases.items() if k!=p and v[1] and not set(v[1])&withheld}
            filtered={u:[(k,v) for k,v in history[u] if k not in withheld] for u in available}
            reduced=fit(available,filtered) if available else None
            if reduced is not None:
                check(not(withheld&set(reduced['training']) or withheld&set(reduced['archive'])),
                      'overlap')
            else:totals['fallback_profiles']+=1
            support.append(len(available))
            base=fit(cases,history,p if split=='train' else None)
            # No outcome is consulted before the ranking policies are frozen.
            expected=truth(raw,ids[p])
            seen=set()
            regret=0
            score_delta=0
            for q,g in zip(current.requests,expected,strict=True):
                if reduced is not None:
                    for mode in ('archive_advice','training_advice','posterior'):
                        check(order(mode,q,reduced)==order(STATIC,q,base),'disjoint transfer')
                c=run_case(view,tools,current,g,q,STATIC,base)
                b=run_case(view,tools,current,g,q,'feature_ridge',base)
                a=run_case(view,tools,current,g,q,'feature_ridge',reduced) if reduced is not None else run_case(
                    view,tools,current,g,q,STATIC,base)
                known=run_case(view,tools,current,g,q,'training_advice',base)
                totals['main_product_replays']+=c+a+b+known
                totals['static']+=c
                totals['feature_full']+=b
                totals['feature_disjoint']+=a
                totals['eligible_queries']+=1
                regret+=c-oracle(g)[0]
                score_delta+=c-a
                key=(q.status[0],q.cap)
                if key not in seen:
                    seen.add(key)
                    totals['distinct']+=1
                    totals['distinct_static']+=c
                    totals['distinct_known']+=known
                    totals['distinct_lower']+=oracle(g)[0]
                    totals['distinct_disjoint']+=a
                    totals['distinct_feature_full']+=b
            totals['profiles_with_possible_gain']+=regret>0
            totals['total_possible_gain']+=regret
            delta.append(score_delta)
        totals.setdefault('fallback_profiles',0)
        baseline=old['reports'][split]
        check(totals['feature_full']==baseline['policy']['feature_ridge']['product_calls'] and
              totals['static']==baseline['policy'][STATIC]['product_calls'],'replication')
        check(totals['distinct']==baseline['diagnostics']['distinct_price_filter_profile_cases'],'unique')
        m=totals['profiles_with_possible_gain']
        records[split]=dict(totals=totals,profiles=len(profiles),remaining_training_profiles=dict(
                             min=min(support),mean=sum(support)/len(support),max=max(support)),
                           minimum_two_sided_without_losses=[min(2,1<<m),1<<m],
                           paired_disjoint_against_static=paired(delta))
    total=sum(x['totals']['main_product_replays']+x['totals']['prefix_calls'] for x in records.values())
    print(json.dumps(dict(reports=records,repeated_acquisition=acquired,calls=total+sum(acquired.values()),
                          prior_sha256=sha256((HERE/'QUOTES.json').read_bytes()).hexdigest(),
                          extension_sha256=sha256((HERE/'OVERLAP_PLAN.json').read_bytes()).hexdigest()),
                     indent=2,sort_keys=True))


if __name__=='__main__':main()
