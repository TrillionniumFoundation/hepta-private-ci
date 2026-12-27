"""Post-run reporting from immutable saved outputs; no science or new inference."""
from pathlib import Path
from fractions import Fraction as F
import copy,hashlib,json,math,struct
ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def j(path):return json.loads((ROOT/path).read_bytes())
def save(path,value):
    with (ROOT/path).open('x') as handle:json.dump(value,handle,sort_keys=True,indent=2);handle.write('\n')
def network(path):
    raw=(ROOT/path).read_bytes();length=struct.unpack('<Q',raw[:8])[0]
    header=json.loads(raw[8:8+length]);arrays={}
    for key in ['w1','b1','w2','b2']:
        row=header['network.'+key];start,end=row['data_offsets']
        arrays[key]=struct.unpack('<'+'f'*((end-start)//4),raw[8+length+start:8+length+end])
    return arrays
def exact_norm_sq(first,second,keys):
    return sum(((F(a)-F(b))**2 for key in keys for a,b in zip(first[key],second[key])),F(0))
def main():
    protocol=j('PROTOCOL_FROZEN.json');result=j('run/RESULT.json');prep=j('ARMS_PREPARED.json')
    assert result['status']=='COMPLETED' and result['new_world_instances']==128 and result['new_entropy_calls']==1
    assert result['statistical_status']['new_alpha_allocated']=='0'
    manifest=j('INPUT_MANIFEST.json')
    for row in manifest['files']:
        raw=(ROOT/row['path']).read_bytes();assert len(raw)==row['bytes'] and sha(raw)==row['sha256']
    for path,pin in protocol['source_pins'].items():assert sha((ROOT/path).read_bytes())==pin
    summary=copy.deepcopy(result['summary'])
    # Exact full moments remain in original RESULT; public report includes the
    # exact means but removes only bulky duplicate squared-moment encodings.
    for domain in summary.values():
        for family in ['arms','planned_pairwise']:
            for row in domain[family].values():
                for law in row['laws'].values():law.pop('sample_variance_exact')
    parent=network(prep['arms']['parent']['path']);norms={}
    for arm,row in prep['arms'].items():
        words=network(row['path']);head=exact_norm_sq(words,parent,['w2','b2']);full=exact_norm_sq(words,parent,['w1','b1','w2','b2'])
        norms[arm]={'head_norm_to_parent_f32':math.sqrt(float(head)),
            'head_norm_squared_exact':str(head),'complete_network_norm_to_parent_f32':math.sqrt(float(full)),
            'complete_network_norm_squared_exact':str(full),
            'changed_stored_f32_words':sum(struct.pack('<f',a)!=struct.pack('<f',b) for key in words for a,b in zip(words[key],parent[key]))}
    import gzip
    exposure=json.loads(gzip.decompress((ROOT/'run/NEW_EXPOSURE_APPENDIX.private.json.gz').read_bytes()))
    old=set(json.loads(line) for line in (ROOT/'inputs/exposure/known_signatures.jsonl').read_bytes().splitlines())
    new={row['signature'] for row in exposure}
    assert len(old)==3568 and len(new)==128 and not (old&new)
    after={'schema':'exposure-ledger-after-prospective128-v1','before_unique':3568,'new_instances':128,
        'new_unique':128,'new_history_intersection':0,'total_unique_known':3696,
        'new_appendix_sha256':sha((ROOT/'run/NEW_EXPOSURE_APPENDIX.private.json.gz').read_bytes()),
        'all_new_worlds_are_now_exposed':True,'unknown_external_history_unverified':True}
    save('EXPOSURE_LEDGER_AFTER.json',after)
    public={'schema':'prospective128-public-result-summary-v1','status':result['status'],
        'protocol_sha256':result['protocol_sha256'],'raw_result_sha256':sha((ROOT/'run/RESULT.json').read_bytes()),
        'world_aggregates_sha256':sha((ROOT/'run/WORLD_AGGREGATES.private.json').read_bytes()),
        'statistical_status':result['statistical_status'],'summary':summary,'f32_norms':norms,
        'bp_design_gate_alias':result['bp_design_gate_alias'],'sampling':result['sampling'],'exposure':after,
        'cost':{'world_instances':128,'entropy_calls':1,'complete_states':result['complete_states'],
            'original_actor_calls':result['new_actor_calls'],**result['value_cost'],
            'science_wall_seconds':result['wall_seconds_including_import'],'science_cpu_seconds':result['cpu_seconds'],
            'archive_bytes':sum(row['bytes'] for row in result['world_archives'])},
        'all_input_and_source_pins_rechecked_after_run':True,'selection_or_weight_adjustment':False,
        'original_complete_results_and_negative_outcomes_retained':True,'reporting_code_sha256':sha(Path(__file__).read_bytes())}
    save('PUBLIC_RESULT_SUMMARY.json',public)
    print(json.dumps({'norms':norms,'after_known_exposure':3696,'public_summary_sha256':sha((ROOT/'PUBLIC_RESULT_SUMMARY.json').read_bytes())}))

if __name__=='__main__':main()
