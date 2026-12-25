"""Independent group reductions from verified per-case stored value differences."""
from fractions import Fraction as F
LAWS=('independent','learned')
PAIRS=(('direct','baseline'),('bp','baseline'),('direct','bp'))
def pairkey(a,b):return a+'_minus_'+b

def summarize(reports):
    names=['all_exposed_177']+sorted({r['source_group_key'] for r in reports});out={}
    for name in names:
        rows=reports if name=='all_exposed_177' else [r for r in reports if r['source_group_key']==name]
        laws={};actions={}
        for law in LAWS:
            pairs={}
            for a,b in PAIRS:
                key=pairkey(a,b);ss=[r['values'][law]['pairs'][key] for r in rows]
                roots=[F(s['root_delta']) for s in ss];worst=[F(s['worst_delta']) for s in ss]
                wi=min(range(len(rows)),key=roots.__getitem__);si=min(range(len(rows)),key=worst.__getitem__)
                mean=sum(roots,F(0))/len(roots)
                pairs[key]={'worlds':len(rows),'root_sign_counts':{'positive':sum(v>0 for v in roots),
                    'zero':sum(v==0 for v in roots),'negative':sum(v<0 for v in roots)},
                    'root_delta_sum_exact':str(sum(roots,F(0))),'root_delta_mean_exact':str(mean),
                    'root_delta_mean_float_for_display':float(mean),'worst_root_delta_exact':str(roots[wi]),
                    'worst_root_case_id':rows[wi]['case_id'],
                    'all_state_sign_counts':{k:sum(s['sign_counts'][k] for s in ss) for k in ['positive','zero','negative']},
                    'worst_state_delta_exact':str(worst[si]),
                    'worst_state_location':{'case_id':rows[si]['case_id'],'state_index':ss[si]['worst_state_index']}}
            laws[law]=pairs
        for a,b in PAIRS:
            key=pairkey(a,b)
            m=[[sum(r['action_changes'][key]['matrix'][i][j] for r in rows) for j in range(6)] for i in range(6)]
            actions[key]={'rows':b,'columns':a,'matrix':m,'changed':sum(m[i][j] for i in range(6) for j in range(6) if i!=j)}
        out[name]={'worlds':len(rows),'states':sum(r['states'] for r in rows),'laws':laws,'action_changes':actions}
    return out
