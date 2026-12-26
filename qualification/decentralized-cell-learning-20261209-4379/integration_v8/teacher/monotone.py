"""Replay using subsets of actually witnessed calls. There is no filling of unobserved labels."""
from replay import *
assert sha((D/'monotone_plan.json').read_bytes())=='64d50d16b2c4ca75c3de67604f3f0c5e867d30913ec377e272863a7f2d5ce720'
def action(read,t,period,both,witness):
    asked={}
    if t%period==0:
        asked[0]=read(0)
        if both or asked[0][0] is None:asked[1]=read(1)
        for k,a in asked.items():
            if a[0] is not None:witness[k].append(t)
    else:
        for k in range(2):
            if witness[k]:asked[k]=read(k)
    return asked
def play(fetch,n,period,both,omit):
    witness=[[],[]];tape=[]
    for t in range(n):
        if omit>>t&1: tape.append({});continue
        tape.append(action(lambda k:fetch(t,k),t,period,both,witness))
    return tape

def item(P,T):
    hit=abstain=absent=calls=changed=0
    for pair,tape in zip(P,T):
        calls+=len(tape);abstain+=int(not tape)
        optimum=min((x[0]for x in pair if x[0]is not None),default=None)
        achieved=min((x[0]for x in tape.values() if x[0]is not None),default=None)
        absent+=int(optimum is None)
        hit+=int(optimum is not None and optimum==achieved)
        changed+=int(achieved is not None and achieved!=optimum)
    return dict(n=len(P),calls=calls,hits=hit,wrong_price=changed,abstain=abstain,absent=absent,misses=len(P)-hit-absent-changed)
def run():
    inv,c=load_inventory()
    store=dict(panel(inv,c,'dev_future'));n=7
    routes=sorted(set(r[:2]for r in store))
    assert len(routes)==88
    outcomes=defaultdict(Counter);scores=defaultdict(dict)
    test=Counter()
    for key in routes:
        P=[store[key+('2024-05-'+str(day),)]for day in range(23,30)]
        def measure(name,tape,additional):
            a=item(P,tape);a['extra']=additional
            a['replay_calls']=a['calls']+additional
            a['utility']=(100*a['hits']-12*a['replay_calls'])
            outcomes[name].update(a)
            scores[name][''.join(key)]=a['utility']/700
        log,look,dist=exact(P)
        measure('last',[{j:p[j]for j in l}for p,l in zip(P,log)],len(look))
        for per in [1,2,3,4,7]:
            for both in (False,True):
                name=('dual' if both else 'fallback')+str(per)
                tape=play(lambda t,k:P[t][k],n,per,both,0)
                for omit in range(1<<n):
                    def allowed(t,k):
                        assert not(omit>>t&1) and k in tape[t]
                        return tape[t][k]
                    offline_replay=play(allowed,n,per,both,omit)
                    actual=play(lambda t,k:P[t][k],n,per,both,omit)
                    assert offline_replay==actual
                    test[name]+=1
                measure(name,tape,0)
    for name,r in outcomes.items():
        r['utility']=r['utility']/(100*r['n'])
        r['active_only']=(100*r['hits']-12*r['calls'])/(100*r['n'])
        r['vs_fallback']=paired(scores[name],scores['fallback1'])
        r['vs_last_all_replay']=paired(scores[name],scores['last'])
        print(name,r['hits'],r['calls'],r['extra'],r['abstain'],round(r['utility'],5))
    b=outcomes['fallback1'];a=outcomes['fallback4']
    print(a)
    (D/'monotone_result.json').write_text(json.dumps(dict(tests=test,total=sum(test.values()),scores=outcomes,
       cutoff_if_query_cost_higher=(b['hits']-a['hits'])/(b['calls']-a['calls'])),indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
