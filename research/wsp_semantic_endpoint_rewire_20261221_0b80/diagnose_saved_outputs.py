"""Posthoc arithmetic on saved outputs only. No Actor, fitting, or new DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,json,sys,time
sys.set_int_max_str_digits(50000)
root=Path(__file__).resolve().parent;start=time.monotonic()
raw=(root/'actual/ALL_CASE_SUMMARIES.json').read_bytes();rows=json.loads(raw)
report={'event':'posthoc-saved-semantic177-diagnostic','new_Actor':0,'new_DP':0,'new_training':0,'new_worlds':0,'summary_pin':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'laws':{}}
for law in ('independent','learned'):
    ars=[r['arms']['A_submit_label']['laws'][law] for r in rows]
    best=max(range(len(rows)),key=lambda i:F(ars[i]['probability_diagnostic']['maximum_probability_error_exact']))
    bad=[{'ordinal':r['ordinal'],'case_id':r['case_id'],'root_delta':r['arms']['A_submit_label']['laws'][law]['comparisons']['e6']['root_delta_display']} for r in rows if F(r['arms']['A_submit_label']['laws'][law]['comparisons']['e6']['root_delta_exact'])<0]
    diffs=[F(r['arms']['B_terminal_Q']['laws'][law]['comparisons']['e6']['root_delta_exact'])-F(r['arms']['A_submit_label']['laws'][law]['comparisons']['e6']['root_delta_exact']) for r in rows]
    total={'negative':0,'positive':0,'zero':0}
    for r in rows:
        prefix=str(r['ordinal']).zfill(3)+'_'+r['case_id']
        va=json.loads(gzip.decompress((root/'actual'/prefix/('A_submit_label_'+law+'_VALUES.json.gz')).read_bytes()))['values_exact']
        vb=json.loads(gzip.decompress((root/'actual'/prefix/('B_terminal_Q_'+law+'_VALUES.json.gz')).read_bytes()))['values_exact']
        for a,b in zip(va,vb):
            d=F(b)-F(a);total['negative' if d<0 else 'positive' if d>0 else 'zero']+=1
    report['laws'][law]={'maximum_probability_error':ars[best]['probability_diagnostic'],'maximum_error_world':rows[best]['case_id'],'exact_probability_equal_states':sum(a['probability_diagnostic']['exact_equal_probability_states'] for a in ars),'different_preferred_label_states':sum(a['probability_diagnostic']['different_preferred_label_states'] for a in ars),'A_changed_terminal_rewards':{key:sum(a['changed_terminal_reward_signs'][key] for a in ars) for key in ('negative','positive','zero')},'A_negative_roots':bad,'B_vs_A':{'negative_roots':sum(d<0 for d in diffs),'positive_roots':sum(d>0 for d in diffs),'zero_roots':sum(d==0 for d in diffs),'mean_root_delta':float(sum(diffs,F(0))/177),'states':total}}
report['wall_seconds']=time.monotonic()-start
out=root/'POSTHOC_DIAGNOSTIC.json'
with out.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(report))
