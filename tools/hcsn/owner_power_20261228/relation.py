"""Compare the same state history across two binaries, and avoid double-counting observations."""
import json

from audit import REPORT
from verify import REPORT as PRIOR
from oracle import raw_digest,require


def correlate():
    def previous(label):
        return json.loads((PRIOR/(label+'.json')).read_bytes())
    old=previous('BRIDGE')
    new=json.loads((REPORT/'POWER.json').read_bytes())
    check=json.loads((REPORT/'VERIFIED.json').read_bytes())
    verified=check['state_reconstruction']
    prior=previous('BRIDGE_FULL')
    require(prior==verified and verified['passed'],'all numerical state words')
    for key in ('weights','inputs','lag','logits','hidden','patch'):
        require(old[key]==new[key],key)
    require(old['binary']!=new['binary'] and set(old['identities']).isdisjoint(new['identities']),'binary-scoped ID')
    changed=[k for k in old['example'] if new['example'][k]!=old['example'][k]]
    require(changed==['host.rs'] and old['additions']==new['additions'],'changed example')
    rows=[]
    for i,k in enumerate((1,2)):
        part=slice(8*i,8*i+8)
        pair=list(zip(old['committed'][part],new['committed'][part],strict=True))
        require(all(a['anchor']==b['anchor'] and a['journal']==b['journal'] and a['frame']!=b['frame']
                    for a,b in pair),'scoped frame comparison')
        rows.append(dict(generation=k,positions=[8*i+1,8*i+8],weights=new['weights'][i],
                         matching_anchors=8,matching_journal_prefixes=8,
                         matching_complete_frames=0,new_identity=new['identities'][i],
                         old_identity=old['identities'][i],final_anchor=pair[-1][1]['anchor']))
    events=set()
    instances=set()
    intents=set()
    existing=previous('SUMMARY')
    for data in existing['new_runs']+[dict(mode='POWER',size='0.1B')]:
        if data['mode']=='POWER':
            record=new
        else:
            record=previous(data['mode'])
            require(raw_digest((PRIOR/(data['mode']+'.json')).read_bytes()).hex()==data['raw_sha256'],'archive')
        weights=record['weights']
        for i,frame in enumerate(record['committed']):
            weight=weights[i//8] if isinstance(weights,list) else weights
            events.add((data['size'],record['inputs'],i+1,weight,frame['anchor']))
            instances.add(frame['frame'])
        intents.update(record['intents'] if 'intents' in record else record['seals'])
    require(len(events)==48 and len(instances)==len(intents)==64,'distinctness')
    return dict(old_summary_excluding_earlier_wide=existing['new_totals']['forwards'],
                new_runs=1,new_executions=16,merged_executions=64,unique_numeric_positions=len(events),
                unique_full_frame_digests=len(instances),unique_intent_digests=len(intents),
                merged_state_words_rebuilt=existing['new_totals']['independent_recurrent_words']+verified['words'],
                merged_readouts=existing['new_totals']['logits']+448,
                merged_lags=existing['new_totals']['lag_values']+128,new_workflows=0,
                repeated_model_states=verified['words'],changed_example=changed,generations=rows,
                interruption_during_second_generation=9,
                calls_before_death=9,new_forward_calls_after_reopening=7)
    

if __name__=='__main__':
    print(json.dumps(correlate(),indent=2))
