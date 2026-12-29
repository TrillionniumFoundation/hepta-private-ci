"""Fixed-action decompositions. Additional diagnostic after the registered timing results."""
from timing import (OUT,PLAN,REVERSE,SHIFT,PERMS,first,second,stats,trust,edit,q24,Q,
                    sha,check,argparse,Path,json,np)
from bounded import choose
from itertools import combinations
from collections import Counter,defaultdict
from math import comb


def moments(learning,values):
    # learning and values are integer Q24. Their products are exact binary64 here.
    check(abs(learning).max()<=3*Q//8 and abs(values).max()<=Q,'operand')
    return np.rint(learning[None,:,:]*values[:,:,None]/Q).astype('<i8').sum(axis=1)


def counterfactual(repo,y,elig,residual,h,base,old_row,old_values,earlier,prefix):
    bits=y[1:8]
    obs=Q*bits
    p=obs-residual
    check(np.all((0<=p)&(p<=Q)),'forecast')
    multiple=np.rint(elig/8).astype('<i8')
    m=int(bits.sum())
    patterns=[]
    for positions in combinations(range(7),m):
        labels=np.zeros(7,dtype='<i8')
        labels[list(positions)]=Q
        patterns.append(labels)
    counts=moments(multiple,np.asarray(patterns)-p)
    check(len(counts)==comb(7,m),'support')
    settings={'reverse':PERMS[REVERSE]}
    if earlier is not None:
        settings['shift']=PERMS[SHIFT]
    stats={}
    for name,prm in settings.items():
        effects=np.stack([obs-p,obs[prm]-p,obs-p[prm],obs[prm]-p[prm]])
        raw=moments(multiple,effects)
        delta=trust(raw)
        centered=(multiple.T@(bits-bits[prm]))
        forecast=(multiple.T@(p[prm]-p))/Q
        e0=(multiple.T@(residual-residual[prm]))/Q
        check(np.array_equal(centered+forecast,e0),'exact additive decomposition')
        interaction=raw[0]-raw[1]-raw[2]+raw[3]
        check(np.max(abs(interaction))<=14,'rounding interaction')
        check(np.max(abs(raw[0]-raw[1]-centered))<=7,'label rounding')
        check(np.max(abs(raw[0]-raw[2]-forecast))<=7,'prediction rounding')
        if np.array_equal(obs,obs[prm]):
            check(np.array_equal(delta[0],delta[1]) and np.array_equal(delta[2],delta[3]),'invariance')
        if earlier is None:
            rows=np.stack([edit(base,v) for v in delta])
        else:
            rows=np.stack([choose(base,v,earlier,prefix,True)[0] for v in delta])
        check(np.array_equal(old_row,rows[0]),'identity physical replay')
        q=Q*q24(rows[:,-1])+h@q24(rows[:,:-1]).T
        values=np.sign(q)*(abs(q)//Q)
        check(np.array_equal(values[:,0],old_values),'identity integer replay')
        issued=values.clip(0,Q)/Q
        loss=(issued-y[9:16,None])**2
        arms={}
        for k,key in enumerate(('labels','self_prediction','residual'),start=1):
            relative=loss[:,0]-loss[:,k]
            arms[key]=dict(coefficient_different=bool(np.any(delta[k]!=delta[0])),
                           serialized_different=bool(np.any(q24(rows[k])!=q24(rows[0]))),
                           score_different=int((values[:,0]!=values[:,k]).sum()),
                           decision_different=int((issued[:,0]!=issued[:,k]).sum()),
                           mean_abs_shift=float(abs(issued[:,0]-issued[:,k]).mean()),
                           mean_abs_brier_shift=float(abs(relative).mean()),brier_gain=float(relative.mean()))
        stats[name]=dict(arms=arms,interaction=int(abs(interaction).max()),
                         label_order_moved=bool(np.any(bits!=bits[prm])),
                         label_l1=int(abs(centered).sum()),forecast_l1=float(abs(forecast).sum()),
                         dominant_forecast=bool(abs(forecast).sum()>abs(centered).sum()))
    return dict(repo=repo,m=m,orders=comb(7,m),raw_unique=int(len(np.unique(counts,axis=0))),
                projected_unique=int(len(np.unique(trust(counts),axis=0))),contrasts=stats)


def summarize(rows):
    overview=dict(streams=len(rows),constant_feedback=sum(v['m'] in (0,7) for v in rows),
        counts=dict(sorted(Counter(str(v['m']) for v in rows).items())),
        orders_total=sum(v['orders'] for v in rows),
        support_can_reach_20=sum(v['orders']>=20 for v in rows),
        distinct_raw=sum(v['raw_unique'] for v in rows),
        distinct_after_projection=sum(v['projected_unique'] for v in rows))
    details={}
    for setting in rows[0]['contrasts']:
        parts=[v['contrasts'][setting] for v in rows]
        cases={}
        for key in ('labels','self_prediction','residual'):
            arms=[z['arms'][key] for z in parts]
            group=defaultdict(list)
            for item,arm in zip(rows,arms):
                group[item['repo']].append(arm['brier_gain'])
            diffs=np.array([np.mean(v) for v in group.values()])
            cases[key]=dict(changed_credit=sum(v['coefficient_different'] for v in arms),
                changed_row=sum(v['serialized_different'] for v in arms),
                changed_raw_forecasts=sum(v['score_different'] for v in arms),
                changed_scored_forecasts=sum(v['decision_different'] for v in arms),
                mean_abs_shift=float(np.mean([v['mean_abs_shift'] for v in arms])),
                mean_abs_brier_shift=float(np.mean([v['mean_abs_brier_shift'] for v in arms])),
                paired_minus_counterfactual=float(diffs.mean()),win=int((diffs< -1e-10).sum()),
                loss=int((diffs>1e-10).sum()),tie=int((abs(diffs)<=1e-10).sum()))
        details[setting]=dict(label_order_moved=sum(v['label_order_moved'] for v in parts),
            mean_label_contrast_q24=float(np.mean([v['label_l1'] for v in parts])),
            mean_self_prediction_contrast_q24=float(np.mean([v['forecast_l1'] for v in parts])),
            self_prediction_dominates=sum(v['dominant_forecast'] for v in parts),
            max_interaction_q24=max(v['interaction'] for v in parts),effects=cases)
    return dict(overview=overview,details=details)


def run(repo,weights,packet):
    baseline=json.loads((OUT/'RESULT.json').read_bytes())
    check(baseline['plan']==PLAN and sha((OUT/'LABEL_SCOPE.md').read_bytes())==
          'd1dc8c9577be58879a34be600713dbb3c08e073a98a9603f17cb442eed4491f1','scope')
    result=dict(retrospective=True,changed_selection=False)
    for name,func,args in [('first',first,(repo,packet)),('second',second,(repo,weights))]:
        records=[]
        def capture(*data):
            records.append(counterfactual(*data))
        original=func(*args,capture=capture)
        check(original==baseline[name],'unchanged earlier analysis')
        result[name]=summarize(records)
        for key,detail in result[name]['details'].items():
            a=detail['effects']['residual']['paired_minus_counterfactual']
            b=original['comparisons'][key]['paired_minus_misaligned']
            check(abs(a-b)<1e-14,'residual diagnosis')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('weights',type=Path)
    p.add_argument('packet',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.weights,a.packet),sort_keys=True,indent=2))
