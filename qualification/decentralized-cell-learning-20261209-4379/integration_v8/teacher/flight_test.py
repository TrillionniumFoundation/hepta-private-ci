"""No student receives teacher actions, future labels, oracle prices or reference responses."""
from flight import *
assert sha((D/'flight_dev.json').read_bytes())=='62ad385674bddbd5075d1744faf2ffd216438ed3dd37547e3bdd436de09e1588'
assert sha((D/'policy_plan.json').read_bytes())=='4c767e8f95faa9e760ff45929e23c45a527969e81f92dedde8dda6c45792425c'
def features(r,obs,first):
    return basis([r],[obs],first)
def deploy(stream,invoke,variant,fits,mem,history):
    remember=variant.startswith('share') or variant.startswith('warm')
    alive=Counter()
    actions=[]
    for r in stream:
        g=r[:2];age=history[g]
        pick=mem.get(g,0) if remember else 0
        extra=('ifempty',)
        if variant in fits:pick,extra=fits[variant]
        if variant=='share_refresh' and age%3==0:pick=0
        if variant=='share_nofallback':extra=('first',)
        before=invoke(pick,r)
        if variant=='share_static':request=before[0] is None
        else:request=bool(second(extra,[r],[before],pick)[0])
        if request:
            after=invoke(1-pick,r)
            if after[0] is not None and (before[0] is None or after[0]<before[0]):
                choice=1-pick;answer=after[0]
            else:choice=pick;answer=before[0]
        else:choice=pick;answer=before[0]
        if remember and variant!='share_static':
            if variant=='warm_first_only':
                if before[0] is not None:mem[g]=pick
                else:mem[g]=1-pick
            elif answer is not None:mem[g]=choice
        history[g]+=1
        actions.append((r,pick,int(request),answer))
    return actions
def report(records,gold):
    stats=Counter();by=defaultdict(list);deltas=Counter()
    for r,a,extra,result in records:
        ref=gold[r];p=min([v[0] for v in ref if v[0]!=None],default=None)
        hit=int(p is not None and p==result)
        assert result is None or result in [v[0]for v in ref]
        cost=1+int(extra)
        stats.update(dict(n=1,calls=cost,hits=hit,first_direct=int(a==0),absent=int(p is None),
             wrong_price=int(result is not None and p!=result),misses=int(p is not None and result is None),
             empty_calls=int(ref[a][0] is None)+extra*int(ref[1-a][0] is None)))
        by[r[:2]].append(hit-.12*cost)
    assert stats['n']==sum(stats[a]for a in ('hits','absent','wrong_price','misses'))
    return dict(**stats,net=(stats['hits']-.12*stats['calls'])/stats['n'],
         by={''.join(r):float(np.mean(x))for r,x in sorted(by.items())},
         trace_sha=sha(json.dumps(records,separators=(',',':'))))
def run():
    inv,cities=load_inventory()
    train=panel(inv,cities,'fit')
    fits=build(train)
    sel=json.loads((D/'flight_dev.json').read_text())['selected']
    arms=list(dict.fromkeys(['both_0','first_0','first_1','ifempty_0','ifempty_1',*sel.values(),
                    'share_last','share_nofallback','share_refresh','share_static','warm_first_only']))
    final={'selection':sel,'panels':{},'total_student_calls':0,'training_oracle_calls':2*len(train)}
    def invoke(k,r):
        final['total_student_calls']+=1
        return query(inv,k,r)
    for segment in ['test','fit_future']:
        memory={arm:({},Counter()) for arm in arms}
        if segment=='fit_future':
            # Remember the latest prior cheapest available offer on the logged two-query training panel.
            for arm,(m,h) in memory.items():
                if not arm.startswith(('share','warm')):continue
                for r,(a,b) in train:
                    if arm=='warm_first_only':
                        m[r[:2]]=int(a[0] is None)
                    elif win(a,b)or win(b,a):m[r[:2]]=int(not win(a,b))
                    h[r[:2]]+=1
        for phase in (['test','test_future'] if segment=='test' else ['fit_future']):
            stream=sorted(orders(cities,phase),key=lambda r:(r[2],r[0],r[1]))
            res={arm:deploy(stream,invoke,arm,fits,*memory[arm]) for arm in arms}
            # Independent retrospective price panel, never exposed to the student.
            gold=dict(panel(inv,cities,phase))
            data={k:report(v,gold) for k,v in res.items()}
            b=data['ifempty_0']
            for k,v in data.items():
                v['vs_fallback']=paired(v['by'],b['by'])
                if b['calls']>v['calls']:v['breakeven_cost']=(b['hits']-v['hits'])/(b['calls']-v['calls'])
            for v in data.values():del v['by']
            final['panels'][phase]=data
            print(phase,b['n'],{k:(v['hits'],v['calls'],round(v['net'],4))for k,v in data.items()},flush=True)
    assert final['total_student_calls']==sum(r['calls'] for s in final['panels'].values()for r in s.values())
    (D/'flight_result.json').write_text(json.dumps(final,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
