"""Regenerate the main paired summaries and the group-deletion sensitivity table."""
from pathlib import Path
from audit import audit
from check_exit import audit as verify_exit
from counter import HERE,PHASES,ARMS,CUTS
from analyse import net
from forward import KEYS
import json,math


def first_part(data):
    summary={}
    for phase in PHASES:
        analysis=data['analysis'][phase]
        paired=analysis['pairs']['base_both']
        rows=paired['split']
        parts=paired['128']
        natural=net(parts['cells']['correct'])
        common=net(parts['common_answer'])
        reach=parts['only_b_correct']-parts['only_a_correct']
        extension=parts['later_continuation']
        assert common+reach+parts['policy_difference']==natural
        counts={k:v['n'] for k,v in rows.items()}
        different=sum(v for k,v in counts.items() if k!='identical')
        continuing=sum(v for k,v in counts.items() if k not in
                       ('identical','both_end','end_to_continue','continue_to_end'))
        values=[analysis['arms']['128'][arm]['correct'] for arm in ARMS]
        a,l,u,b=values
        summary[phase]=dict(scores=values,natural=natural,always_legal=common,reach=reach,
            restore_natural=parts['policy_difference'],equal_time=natural-extension,
            extension=extension,total_length_change=sum(v['length_change'] for v in rows.values()),
            integrated=sum(v['area'] for v in rows.values()),split=different,
            continuing_change=continuing,counts=counts,
            layers=[(l-a+b-u)/2,(u-a+b-l)/2],interaction=b-l-u+a)
    return summary


def contributions(group):
    data=group['differences']
    return dict(log=[row['mean'] for row in data['log_parts']],
                greedy=[group['greedy']['sixfold_margins'][key]/6 for key in KEYS],
                probability=[group['categorical']['sixfold_margins'][key]/(6*group['n']) for key in KEYS])


def weighted_stop(group):
    # Under the six possible replacement orders the other two factors contribute
    # as [1/3,1/6,1/6,1/3]. The mean of their product is not directly retained.
    n=group['n']
    g0,c0,e0=group['base']['stages_mean']
    g1,c1,e1=group['both']['stages_mean']
    totals=group['categorical']['totals']
    low=sum(v*max(totals[k],totals[k+4]) for k,v in enumerate([2,1,1,2]))/(6*n)
    low=max(low,(g0+g1+c0+c1)*.5-1,0.)
    high=min((g0+g1)*.5,(c0+c1)*.5)
    contribution=group['categorical']['sixfold_margins']['end_given_answer']/(6*n)
    assert low<=high+1e-12
    return dict(mean_weight=[low,high],mean_change=e1-e0,weighted_change=contribution,
                covariance=sorted([contribution-w*(e1-e0) for w in [low,high]]))


def rates(g):
    total=g['categorical']['totals']
    arithmetic=(total[7]-total[0])/g['n']
    log_delta=g['both']['total_log_mean']-g['base']['total_log_mean']
    geometric=math.exp(g['both']['total_log_mean'])-math.exp(g['base']['total_log_mean'])
    return dict(arithmetic=arithmetic,log_delta=log_delta,geometric=geometric,
                correct_wrong_difference=g['differences']['end_interaction']['mean'])


def second_part(data):
    total=contributions(data['groups']['all'])
    families=[contributions(row) for key,row in data['groups'].items() if key!='all']
    assert len(families)==4
    deletion={}
    for metric,values in total.items():
        parts=[]
        for j,v in enumerate(values):
            reduced=[(v-r[metric][j]) if metric=='greedy' else (4*v-r[metric][j])/3 for r in families]
            parts.append([min(reduced),max(reduced)])
        deletion[metric]=parts
    sensitivity={}
    values={k:rates(v) for k,v in data['groups'].items()}
    for key in ('arithmetic','log_delta','correct_wrong_difference'):
        sensitivity[key]={t:(4*values['all'][key]-v[key])/3 for t,v in values.items() if t!='all'}
    return dict(all=total,leave_one_family_range=deletion,values=values,exclude=sensitivity,
                stopping=weighted_stop(data['groups']['all']))


def third_part(doc):
    total=doc['groups']['all']
    result={}
    for m in ('first_digit','canonical','correct','stop','format','tokens'):
        row=total['effects'][m]
        result[m]=dict(totals=[total['totals'][k][m] for k in ['00','01','10','11']],
                      history=row['twice_history']/2,answer=row['twice_answer']/2,interaction=row['interaction'])
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    a,b,c=[json.loads((HERE/(name+'.json')).read_bytes()) for name in ('counter','forward','exit')]
    audit(a,b,HERE.parent/'qwen_full'/'first.json')
    verify_exit(c,a)
    print(json.dumps(dict(pair=first_part(a),mechanisms=second_part(b),exit=third_part(c)),indent=2))
