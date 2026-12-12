"""Aggregate and timeline invariants. No model or external calls required."""
from pathlib import Path
import hashlib,json,math
P=Path(__file__).resolve().parent
def read(k):return json.loads((P/(k+'.json')).read_bytes())
def sha(k):return hashlib.sha256((P/k).read_bytes()).hexdigest()
def eq(x,y):assert abs(x-y)<1e-9,(x,y)
def run():
    a=read('audit')
    assert sha('plan.json')==a['plan_sha']
    assert len(a['sources'])==6 and sum(z['decisions']for z in a['sources'].values())==a['rows']==50819
    assert all(z['hidden_user_calls']==z['hidden_user_results']and z['greetings']==456 for z in a['sources'].values())
    for s in ['task','template']:
        x=read('scores_'+s);assert x['selection']==sha('selection_'+s+'.json')
        g=x['scores']
        assert x['test']==g['all']['joint']['n']
        for k,t in g['all'].items():
            for m in ('balanced','first','gate'):
                eq(t[m],(g['known'][k][m]+g['shift'][k][m])/2)
                eq(g['shift'][k][m],(g['mini'][k][m]+2*g['workflow'][k][m])/3)
            for m in ('calls','n','complete','bundles','episodes','bundle_match'):
                assert t[m]==g['known'][k][m]+g['shift'][k][m]
        v=read('selection_'+s)
        assert all(r['diag']['converged'] for r in v['grid']['CE'])
        eq(v['hurdle']['transfer']['score'],max(r['score']for r in v['grid']['hurdle']))
    q=read('online');r=read('route');w=read('retain');d=read('delay')
    for k,v in [('online',q),('route',r),('retain',w)]:assert v['plan']==sha(k+'_plan.json')
    assert d['route_sha']==sha('route.json')
    assert q['episodes']==300
    assert sorted(map(int,q['snapshots']))==read('online_plan')['snapshots']
    for t in q['audit'].values():assert t['checked']==10690*11 and t['decision_diffs']==0 and t['max_abs']<1e-9
    y=read('scores_template')['scores']
    for tag,o in r['heldout'].items():
        eq(o['frozen']['balanced'],y[tag]['joint']['balanced'])
        if tag in ['known','workflow']:eq(o['frozen']['balanced'],o['id']['balanced'])
        for rule in ['error','bad_bundle','two_errors']:
            for model in ['vote','anchor']:
                z=w['results'][tag][rule+'_'+model]
                assert z['complete']==o['frozen']['complete'] and z['gained']==z['lost']==0
        eq(w['results'][tag]['none_vote']['balanced'],o['1.0']['balanced'])
        if tag!='all':eq(w['results'][tag]['none_anchor']['balanced'],q['snapshots']['300']['models']['anchor30'][tag]['balanced'])
    timeline=r['online'];T=timeline['total'];D=timeline['delay'];eq(q['mean_delay']*T,D)
    for k,v in timeline['scores'].items():
        eta=float(k);b=d['scores'][k]
        eq(v['upper'],math.log(7)/eta+eta*(T/8+D/4))
        eq(b['average_expected'],v['expected'])
        eq(b['regret'],T*(timeline['best']-v['expected']))
        eq(b['upper'],math.log(7)/eta+b['hybrid']+b['arrival_TV_penalty'])
        assert b['regret']<=b['upper']+1e-10 and b['upper']<=v['upper']+1e-10
    print('50,819 visible actions. All held-out, prior, timeline and retention invariants agree.')
if __name__=='__main__':run()
