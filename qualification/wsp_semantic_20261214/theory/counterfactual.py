"""Frozen first-action Bellman residuals on held-out passive-price facts.

The report preserves missing outcomes as intervals. It is retrospective and
cannot be used as a new policy-selection set. No cash is imputed for gaps.
"""
from fractions import Fraction as F
from collections import defaultdict
from pathlib import Path
import argparse,hashlib,json
from pwlin import FiniteLaw,compile_model,rat,clip,shifted_clip


def record():return dict(n=0,known=0,low=F(0),high=F(0),known_residual=F(0),predicted_known=F(0),target_known=F(0))


def add(row,known,predicted,low,high):
    row['n']+=1;row['known']+=known;row['low']+=predicted-high;row['high']+=predicted-low
    if known:
        row['known_residual']+=predicted-low;row['predicted_known']+=predicted;row['target_known']+=low


def describe(row):
    n,k=row['n'],row['known']
    return dict(n=n,known=k,gaps=n-k,mean_residual_low=float(row['low']/n),mean_residual_high=float(row['high']/n),
        known_mean_residual=float(row['known_residual']/k)if k else None,
        known_mean_predicted=float(row['predicted_known']/k)if k else None,
        known_mean_target=float(row['target_known']/k)if k else None,
        exact_low_sum=str(row['low']),exact_high_sum=str(row['high']),
        exact_known_residual_sum=str(row['known_residual']),exact_known_predicted_sum=str(row['predicted_known']),exact_known_target_sum=str(row['target_known']))


def analyze(audit,facts):
    assert facts['schema']=='hepta.wsp.counterfactual-facts.v1' and facts['lag_ms']==250
    assert facts['panel_sha256']==audit['binding']['sources']['panel_sha256']
    m=FiniteLaw(audit['selected_model']);hat=compile_model(m)
    assert rat(facts['fee'])==m.fee and m.objective=='preclipped_cash_instant'
    rows=facts['rows'];assert len({(r['episode'],r['t'])for r in rows})==len(rows)
    phases=defaultdict(record);daily=defaultdict(record);states=defaultdict(record)
    terminal=shifted_clip(0,m.K);residual_max=F(0);wait_max=F(0)
    for r in rows:
        t,c,nxt=int(r['t']),int(r['cell']),int(r['next_cell'])
        assert 0<=t<m.T and c in m.levels[t]and c not in m.unavailable
        if t+1<m.T:assert nxt in m.levels[t+1]
        known=not r['gap'];assert known==(r['gross']is not None and r['cost']is not None)
        gamma=m.gamma**t
        wait=gamma*(hat.first_q[t,c][0]-(m.gamma*hat.V[t+1,nxt]if t+1<m.T else F(0)))
        wait_max=max(wait_max,abs(wait))
        for j,action in((1,1),(2,-1)):
            predicted=gamma*hat.first_q[t,c][j]
            if known:
                pay=clip(action*rat(r['gross'])-rat(r['cost'])-m.fee,-m.K,m.K)
                target=gamma*(terminal if t+1==m.T else hat.W[t,t+1,nxt])(pay)
                lo=hi=target;residual_max=max(residual_max,abs(predicted-target))
            else:lo,hi=-gamma*m.K,gamma*m.K
            for phase in(('F','F_later')if r['F_later']else('F',)):
                add(phases[phase,action],known,predicted,lo,hi)
                add(daily[phase,r['day'],t,c,action],known,predicted,lo,hi)
                add(states[phase,t,c,action],known,predicted,lo,hi)
    out=[]
    for (phase,action),row in sorted(phases.items()):
        values=describe(row)
        groups=[r for(p,t,c,a),r in states.items()if p==phase and a==action]
        values.update(phase=phase,action=action,state_groups=len(groups),
            state_mean_intervals_strictly_negative=sum(r['high']<0 for r in groups),
            state_mean_intervals_strictly_positive=sum(r['low']>0 for r in groups))
        out.append(values)
    return dict(objective=m.objective,fee=str(m.fee),lag_ms=250,panel_sha256=facts['panel_sha256'],
        scope='retrospective first-action residual, frozen selected B law; passive prices and no market impact; no policy fitting or selection',
        sign='predicted minus observed one-step frozen continuation target; negative means underprediction on this sample',
        missing='NDU interval retained, no raw cash imputation',
        statistical_scope='empirical interval means, not confidence bounds; rows/actions/days need not be independent',
        eligible_facts=len(rows),maximum_known_absolute_residual=float(residual_max),maximum_wait_residual=float(wait_max),
        aggregates=out,daily_state_action=[dict(phase=p,day=d,t=t,cell=c,action=a,**describe(v))for(p,d,t,c,a),v in sorted(daily.items())])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('audit',type=Path);parser.add_argument('facts',type=Path)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--native-report',type=Path);args=parser.parse_args()
    ab=args.audit.read_bytes();fb=args.facts.read_bytes()
    out=analyze(json.loads(ab),json.loads(fb));out['audit_sha256']=hashlib.sha256(ab).hexdigest();out['facts_sha256']=hashlib.sha256(fb).hexdigest()
    if args.native_report:
        raw=args.native_report.read_bytes();native=json.loads(raw)['frozen_policy_counterfactual_diagnostics'];observed={}
        for phase in native:
            if phase['phase']not in('F','F_later'):continue
            for r in phase['daily_state_action']:observed[phase['phase'],r['day'],r['t'],r['cell'],r['action']]=r
        exact={(r['phase'],r['day'],r['t'],r['cell'],r['action']):r for r in out['daily_state_action']}
        assert observed.keys()==exact.keys();err=F(0)
        mapping={'residual_low_sum':'exact_low_sum','residual_high_sum':'exact_high_sum','known_residual_sum':'exact_known_residual_sum',
            'known_predicted_sum':'exact_known_predicted_sum','known_observed_target_sum':'exact_known_target_sum'}
        for key,n in observed.items():
            e=exact[key];assert(n['n'],n['known'])==(e['n'],e['known'])
            for k,v in mapping.items():err=max(err,abs(F.from_float(float(n[k]))-rat(e[v])))
        assert err<F(1,10**10)
        out['native_comparison']=dict(report_sha256=hashlib.sha256(raw).hexdigest(),daily_state_action_groups=len(exact),maximum_sum_error=float(err),count_match=True)
    args.output.write_text(json.dumps(out,indent=2)+'\n')
    public={k:v for k,v in out.items()if k!='daily_state_action'}
    for row in public['aggregates']:
        for k in list(row):
            if k.startswith('exact_'):row.pop(k)
    print(json.dumps(public,indent=2))


if __name__=='__main__':main()
