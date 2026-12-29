"""Read a frozen functional result. Emit numeric and equality evidence only."""
from collections import Counter
import hashlib,json,sys
from pathlib import Path
def need(x):
    if not x:raise ValueError('projection')
def project(raw):
    sha=hashlib.sha256(raw).hexdigest()
    need(len(raw)==414184 and sha=='0a7d0a32cd9f8016e067f978147f95a52dd6cde98e3d57aefd05542eb7357b06')
    r=json.loads(raw)
    need(len(r['cases'])==46 and all(x['passed']for x in r['cases']))
    groups=Counter(x['group']for x in r['cases'])
    need(groups==r['group_records'])
    slim=[]
    for item in r['cases']:
        t=item['group']
        if t=='admission':continue
        row=item
        extra=[]
        if t=='short':
            events=[x['event']for x in row['steps']]
            need(row['original_result_object_preserved'] and row['memory_forwards']==row['memory_constructions']==0)
            need(all(s['logit_error']==s['cache_error']==0 for s in row['steps']))
            need(row['baseline_calls']==row['baseline_token_inputs']==len(row['tokens'])==len(events))
            extra=[row['one_shot_vs_stream_logit_error'],row['one_shot_vs_stream_cache_error']]
        elif t=='generation':
            baseline=item['direct'];row=item['wrapped']
            need(baseline['rng_sha256']==row['rng_sha256'] and row['tokens']==baseline['tokens'])
            need(len(row['trace'])==len(baseline['trace'])==16)
            for a,b in zip(row['trace'],baseline['trace']):
                need(all(a[k]==b[k] for k in ('step','input_count','token','logits_sha256','cache_sha256')))
            events=[x['event']for x in row['trace']]
            extra=[len(item['prompt'])]
        elif t=='switch':
            need(row['baseline_calls']==row['baseline_token_inputs']==len(row['tokens'])==12)
            need(row['optional_parameters']==10624 and row['combined_model_parameters']==35712)
            need(row['controller_parameters']==0 and row['optional_parameters_frozen'] and not row['memory_sees_inactive_tokens'])
            need(all(x['fast_cache_error']==x['logit_error']==x['memory_cache_error']==0 for x in row['trace']))
            need(row['memory_calls']==row['memory_token_inputs']==len(row['memory_consumed_positions']))
            events=[x['event']for x in row['trace']]
            extra=[row['memory_consumed_positions'],row['max_active_logit_change']]
        elif t=='fault':events=[x['event']for x in row['trace']]
        elif t=='baseline_failure':events=[row['first_event'],row['failure_event']]
        else:raise ValueError('group')
        b=row['ledger']
        amounts=[b[k]for k in ('base_tokens','base_completed_tokens','memory_attempt_tokens','memory_init_attempts','remaining')]
        trace=[[x[k]for k in ('inputs','budget_before','charged','remaining','base_reserve')]for x in events]
        slim.append([t,item['seed'],amounts,trace,extra])
    return dict(sha256=sha,groups=groups,rows=slim)
if __name__=='__main__':
    print(json.dumps(project(Path(sys.argv[1]).read_bytes()),separators=(',',':'),sort_keys=True))
