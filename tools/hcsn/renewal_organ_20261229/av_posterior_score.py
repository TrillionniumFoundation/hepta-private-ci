"""Second evaluation with a separate seed domain, independent of initial scores."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_posterior_gate import PosteriorSelector,PeriodSelector,g,need,RANGES
from av_period_gate import pack
import av_posterior_env as e
from av_period_score import replay_pair,recommend
from av_period_env import CONTROLS
PLAN='309ca476838bdb273cb5595f3838ea181e9dbc2a2f1e6ba1f5ff6d655738c490'
NAMES=CONTROLS+('period','posterior')


def verify():
    path=ROOT/'av_posterior_plan.json'
    need(sha256(path.read_bytes()).hexdigest()==PLAN,'second plan')
    plan=json.loads(path.read_bytes())
    for k,v in plan['files'].items():need(sha256((ROOT/k).read_bytes()).hexdigest()==v,k)
    need(plan['schedules']==e.schedules(),'second schedules')
    proof=json.loads((ROOT/'av_period_proof.json').read_bytes())
    for m in e.MODES:
        lo,hi,f,g0=RANGES[m]
        for name,sign,a,b in [('local',1,lo,hi),('far',-1,f,g0)]:
            d=proof[m][name]
            for w in d['fresh_mean_bounds']:
                advantage=sign*(F(*w)-F(*d['transfer_mean']))
                need(a<=4*advantage<=b,'rounded drift')


def live(initial,world,m,model,assembly=False):
    engine=g.h.CarryAssembly() if assembly else g.IntegerCheck()
    sel=model(initial,m,engine=engine)
    rows=[]
    for t,(hidden,clocks) in enumerate(world):
        a=sel.begin()
        bits=[]
        while (q:=sel.next_query()) is not None:
            i,j=q
            obs=int((hidden[i]==j)^(len(bits)+1==clocks[a]))
            sel.observe(obs)
            bits.append([i,j,obs])
            if assembly and len(bits)==4:
                snap=sel.snapshot()
                sel=model.restore(json.loads(pack(snap)),engine,snap['sha256'])
        item=sel.finish()
        need(item['child']==hidden and len(bits)==item['cost'] and not item['replayed_runs'],'accuracy')
        rows.append([a,len(bits),int(item['local']),int(item['override']),item['wrong'],item['reset'],
            item['writes'],item['row_edits'],*item.get('posterior',[0,1]),*item.get('advantage',[0,1]),
            sha256(bytes(j for x in bits for j in x)).hexdigest(),sel.snapshot()['sha256']])
    need(engine.calls==(2+int(assembly))*len(world),'calls')
    return rows,engine.calls


def panel(family,m):
    trials=[]
    logs=Counter()
    checks=[]
    prior_diffs=[]
    sample=None
    for z in range(e.N):
        initial,world=e.case(family,z,m)
        base,n=live(initial,world,m,PeriodSelector)
        new,k=live(initial,world,m,PosteriorSelector)
        logs['integer_steps']+=n+k
        if z==0:
            hia,v=live(initial,world,m,PosteriorSelector,True)
            need(hia==new,'HIA posterior')
            logs['interpreter_steps']+=v
            logs['prefix_restores']+=len(hia)
            logs['prefix_replay_bits']+=4*len(hia)
            sample=new
        checks.append(sha256(pack([base,new])).hexdigest())
        reference=replay_pair(initial,world)
        history=[]
        scores=[0]*len(NAMES)
        for b,r,(y,prices) in zip(base,new,reference,strict=True):
            picks=recommend(history)
            for i,j in enumerate(picks):scores[i]+=prices[j]
            for j,obj in [(-2,b),(-1,r)]:
                need(obj[1]==prices[obj[0]] and obj[2]==y,'paired costs')
                scores[j]+=obj[1]
            need((picks[2]!=r[0])==bool(r[3]),'change of action')
            logs['generations']+=1
            logs['changes']+=r[3]
            logs['wrong_class_changes']+=r[4]
            logs['resets']+=r[5]
            logs['gate_writes']+=r[6]
            logs['mapping_changes']+=r[7]
            logs['margin_sum_micro']+=(r[10]*10**6)//r[11]
            logs['transfer']+=r[0]
            history.append(y)
        trials.append(scores)
        prior_diffs.append(scores[2]-scores[-1])
    if family in e.FAMILIES[:4]:need(logs['resets']==0,'unexpected shift')
    agg=list(map(sum,zip(*trials)))
    return dict(costs=dict(zip(NAMES,agg)),per_sequence=trials,log=logs,
               strict_original=agg[-1]<min(agg[:4]),strict_all=agg[-1]<min(agg[:-1]),
               individual_strict_wins=sum(a[-1]<min(a[:4]) for a in trials),
               versus_prior=[sum(x>0 for x in prior_diffs),sum(x==0 for x in prior_diffs),sum(x<0 for x in prior_diffs)],
               margin_range=[min(prior_diffs),max(prior_diffs)],first_seed=sample,
               digest=sha256(pack(checks)).hexdigest())


def main():
    verify()
    out={f:{m:panel(f,m) for m in e.MODES} for f in e.FAMILIES}
    return dict(columns=NAMES,panels=out,plan=PLAN,
      strict_main=all(out[f][m]['strict_original'] for f in e.FAMILIES[:3] for m in e.MODES),
      receipt_columns=['action','cost','local','override','wrong_class_change','reset','row_writes','mapping_changes',
                       'posterior_num','posterior_den','advantage_num','advantage_den','observed_queries','state'],
      matched_posterior_model='mixture',counterfactual_updates=0,external_actions=0,live_application=False)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
