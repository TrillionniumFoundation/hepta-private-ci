"""Secondary diagnostics. Read both sealed artifacts after scoring. No controller writes."""
from collections import Counter
from pathlib import Path
import json
import sys
from mobile_next_nl_bound import evaluate as bound
from mobile_next_nl_eval import parse_reference,evaluate
from mobile_next_nl_trial import stock,SEED,CONTROL
from mobile_next_nl_text import analyze
from mobile_next_runtime import check


def review(prediction,reference,stats):
    verified=evaluate(prediction,reference,stats['prediction_sha256'],stats['reference_sha256'])
    check(verified==stats,'score report')
    requests=[s['q'] for s in parse_reference(reference)]
    for q,_,_,_ in CONTROL:
        requests.extend([q]*4)
    data=json.loads(prediction)
    events=Counter()
    veto=Counter()
    misses=[]
    for i,(q,p) in enumerate(zip(requests,data['plans'],strict=True)):
        if not p['completed']:
            continue
        lex=p['parse']
        rows=stock(i,SEED)
        mock=[dict(kind='EditText',label=r[0]) for r in rows]
        mock.extend(dict(kind='Button',label=b) for b in ('Save','Undo'))
        check(analyze(q,mock)==(lex['bits'],lex['slot'],lex['n']),'lexical replay')
        events['semantic_inputs']+=1
        events['semantic_scores']+=len(lex.get('scores',[]))
        events['intent_hia']+=lex['hia']
        events['binding_hia']+=int('binding' in p)
        for key in ('edit','save','retry','undo'):
            if key in p:
                events['control_events']+=p[key]['events']
                events['control_hia']+=p[key]['hia']
        events['writes']+=int(p['dispatch'])
        events['physical_ack_states']+=2*int(p['dispatch'])
        if i>=36:
            continue
        trace=verified['traces'][i]
        if trace['acted'] and not trace['correct']:
            events['wrong_action_with_internal_match']+=int(p['status']['state'][-1]==1)
        if not trace['acted'] and trace['positive']:
            misses.append(i)
            tags=('site','amount','hazard','unknown','reserve_scope','no_action','conflict')
            factors=[tag for tag,bit in zip(tags,lex['bits'][5:],strict=True) if bit]
            veto.update(factors or [lex['why']])
    return dict(events=events,missed_case_indices=misses,overlapping_miss_flags=veto,gate_bound=bound())


if __name__=='__main__':
    a,b,c=map(Path,sys.argv[1:])
    print(json.dumps(review(a.read_bytes(),b.read_bytes(),json.loads(c.read_bytes())),sort_keys=True))
