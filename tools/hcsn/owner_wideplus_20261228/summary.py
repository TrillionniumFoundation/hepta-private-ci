"""Bind independent prefix, model and full-frame checks to their own measured run."""
import json
from pack import REPO
from verify import REPORT,NAMES
from oracle import require,raw_digest


def collect():
    def load(name):
        return json.loads((REPORT/(name+'.json')).read_bytes())
    physical=load('PHYSICAL')
    data=[]
    for size,mode in NAMES.items():
        record=load(mode)
        small=mode=='BRIDGE'
        check=load(mode+'_CHECK')
        proof=load(mode+'_FULL')
        direct=physical[size]
        require(proof['passed'] and proof['mode']==mode and proof['size']==size and
                proof['logits_q24']==record['logits'] and proof['lag_q24']==record['lag'],'source agreement')
        for key in ['frames_matching','intents_matching','prefixes_matching']:
            require(proof[key]==list(range(1,17)),'unmatched evidence')
        count=check['forward_count']
        require(count==16 and check['recurrent_proof']==mode+'_FULL.json' and check['size']==size and
                check['parameters']==direct['elements'] and check['one_weight_bytes']==direct['physical_weight_bytes'],
                'binding')
        require(check['independent_journals']==(record['journals'] if small else [record['journal']]),'histories')
        require((record['weights']==[direct['weights'],direct['child']] and record['patch']==direct['patch'])
                if small else record['weights']==direct['weights'],'physical weights')
        require(record['activated'] is False and record['published'] is False and
                check['production_authority'] is False,'scope')
        stage=record['seconds'] if small else [record['construction_seconds'],*record['child_seconds']]
        data.append(dict(size=size,mode=mode,raw_sha256=raw_digest((REPORT/(mode+'.json')).read_bytes()).hex(),
            model_scalars=direct['elements'],single_model_bytes=direct['physical_weight_bytes'],
            child_scalars_changed=direct['changed'] if small else 0,
            min_host_available=min(r['host'] for r in record['budgets']),
            first_budget=record['budgets'][0]['required'],stage_seconds=stage,
            counts=dict(forwards=count,lag_values=check['matched_lags'],logits=check['matched_logits'],
                independent_recurrent_words=proof['words'],matched_prefixes=check['matched_prefixes'],
                matched_intents=len(proof['intents_matching']),matched_states=len(proof['frames_matching']),
                resumed_without_new_callback=int(check['recovery_callbacks']==0),
                total_confirmations_bytes=check['confirmations_bytes'],
                total_intent_bytes=check['total_intent_bytes'],total_state_bytes=check['all_state_bytes'])))
    previous=load('WIDE_FULL')
    reference=json.loads((REPO/'research/hcsn_owner_wal_20261228/WIDE.json').read_bytes())
    require(previous['passed'] and previous['lag_q24']==reference['lag'] and
            previous['logits_q24']==reference['logits'],'reference')
    return dict(new_runs=data,new_totals={k:sum(row['counts'][k] for row in data) for k in data[0]['counts']},
                previous_excluded='WIDE',distinct_workflows=2,new_holdouts=0,cross_generation_runs=1,
                external_permissions=0)


if __name__=='__main__':
    print(json.dumps(collect(),indent=2))
