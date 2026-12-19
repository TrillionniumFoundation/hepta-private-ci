"""Build a separately sealed six-head ablation harness; no model evaluation."""
from pathlib import Path
import ast
import difflib
import hashlib
import json

HERE = Path(__file__).resolve().parent
PRIOR = Path('/workspace/scratch/119312d02645/wsp_safe_gradient_comparison_20261204/native_compare.py')


def main():
    raw = PRIOR.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '9e75750c6e581b19f1b1ce4e9d7bc845c084f00999c2f1f845d7163087cc172d'
    source = raw.decode()
    def replace(a, b):
        nonlocal source
        assert source.count(a) == 1, a
        source = source.replace(a, b)
    replace('"""One full read-only comparison of both predeclared gradient candidates."""',
            '"""Six frozen head masks of the existing safe Q edit; no optimization."""')
    replace('from fractions import Fraction as F', 'from fractions import Fraction as F\nfrom datetime import datetime, timezone\nimport copy')
    replace("TRAIN=Path('/home/qian-qi/.local/state/wsp-safe-q-gradient-20261204-v1')", "COMPILED=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')\nFULL_NATIVE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1')")
    replace("TRAIN_RESULT='3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e'\nMETHODS=('fista','adam')\nCAP=256*1024**2", "FULL_MODEL='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'\nMETHODS=('wait_only','read_only','repair_only','without_wait','without_read','without_repair')\nHEADS=((0,),(1,),(2,),(1,2),(0,2),(0,1))\nEXPECTED_CHANGED=(40,29,10,39,50,69)\nCAP=768*1024**2")
    begin, end = source.index('def prepare():'), source.index('def run():')
    preparation = '''def word_list(model):
    n=model['network']; values=[x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    assert len(values)==4324
    return [struct.pack('<d',x) for x in values]


def prepare():
    os.umask(0o077)
    source_raw=(HERE/'SOURCE_PLAN.json').read_bytes(); source_plan=json.loads(source_raw)
    PINS.update({p['path']:p for p in source_plan['inputs']+source_plan['sources']})
    assert len(PINS)==len(source_plan['inputs'])+len(source_plan['sources'])
    for path in PINS:read(Path(path))
    original_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json')
    full_raw=read(COMPILED/'output/PROPOSAL_MODEL.json')
    assert sha(original_raw)==MODEL and sha(full_raw)==FULL_MODEL
    original=json.loads(original_raw);full=json.loads(full_raw)
    old_words=word_list(original);full_words=word_list(full)
    changed=[i for i in range(4324) if old_words[i]!=full_words[i]]
    allowed=set(range(4128,4272))|{4320,4321,4322}
    assert len(changed)==79 and set(changed)<=allowed
    old_result=json.loads(read(FULL_NATIVE/'output/RESULT.json'))
    assert old_result['native_quality_qualified'] and old_result['candidate_sha256']==FULL_MODEL
    model_dir=HERE/'models';model_dir.mkdir(mode=0o700,exist_ok=False)
    inputs=list(source_plan['inputs']); candidates=[];mask_rows=[]
    for name,heads,expected in zip(METHODS,HEADS,EXPECTED_CHANGED,strict=True):
        candidate=copy.deepcopy(original)
        for h in heads:
            candidate['network']['w2'][h]=list(full['network']['w2'][h])
            candidate['network']['b2'][h]=full['network']['b2'][h]
        cpin=save(model_dir/(name+'.json'),candidate)
        actual=json.loads((model_dir/(name+'.json')).read_bytes());words=word_list(actual)
        selected={i for h in heads for i in list(range(4128+48*h,4176+48*h))+[4320+h]}
        assert all(words[i]==(full_words[i] if i in selected else old_words[i]) for i in range(4324))
        actual_changed=[i for i in range(4324) if words[i]!=old_words[i]]
        assert len(actual_changed)==expected and set(actual_changed)==set(changed)&selected
        delta=[F(struct.unpack('<d',words[i])[0])-F(struct.unpack('<d',old_words[i])[0]) for i in sorted(allowed)]
        l1=sum(abs(x) for x in delta);linf=max(abs(x) for x in delta);l2sq=sum(x*x for x in delta)
        assert l1<=128 and linf<=16
        candidates.append(cpin);inputs.append(cpin)
        mask_rows.append({'name':name,'heads':list(heads),'changed_words':expected,'changed_indices':actual_changed,
                         'delta_l1_exact':str(l1),'delta_linf_exact':str(linf),'delta_l2_squared_exact':str(l2sq)})
    sources=list(source_plan['sources'])+[pin(HERE/'SOURCE_PLAN.json')]
    plan={'schema':'hepta.safe-q.six-head-native-plan.v1','status':'SEALED_BEFORE_ANY_NATIVE_CALL',
        'frozen_utc':datetime.now(timezone.utc).isoformat(),'source_plan_sha256':sha(source_raw),
        'inputs':inputs,'sources':sources,'methods':list(METHODS),'head_masks':mask_rows,'native_calls':192,
        'worlds_per_candidate':64,'ordered_pairs':[[i,i+1] for i in range(0,64,2)],
        'all_six_candidates_retained':True,'new_draws':0,'optimizer_calls':0,
        'fresh64_accessed':False,'evidence_cap_bytes':CAP,'minimum_free_bytes':1024**3,
        'overall_wall_seconds':420,'parent_cpu_seconds':300,'memory_bytes':2147483648,
        'candidate_pins':candidates}
    for path in PINS:read(Path(path))
    print(json.dumps({'status':plan['status'],'plan':save(HERE/'PLAN.json',plan),
                      'candidate_pins':candidates,'new_native_calls':0}))


'''
    source = source[:begin] + preparation + source[end:]
    replace('resource.setrlimit(resource.RLIMIT_CPU,(180,182))', 'resource.setrlimit(resource.RLIMIT_CPU,(300,302))')
    replace("'schema':'hepta.safe-q.matched-native-comparison.v1'", "'schema':'hepta.safe-q.six-head-native-comparison.v1'")
    replace("'native_calls':0,'new_optimizer_calls':0", "'started_utc':datetime.now(timezone.utc).isoformat(),'native_calls':0,'new_optimizer_calls':0")
    replace('assert time.perf_counter()-start<240', 'assert time.perf_counter()-start<420')
    replace('assert evidence_bytes+32*1024**2<CAP and shutil.disk_usage(HERE).free>32*1024**2', 'assert evidence_bytes+64*1024**2<CAP and shutil.disk_usage(HERE).free>64*1024**2')
    replace('240.-(time.perf_counter()-start)', '420.-(time.perf_counter()-start)')
    replace("old=json.loads(gzip.decompress(read(FEATURE/f'extraction/{first:02d}.response.json.gz')))", "old=json.loads(gzip.decompress(read(FEATURE/f'extraction/{first:02d}.response.json.gz')))\n                full_response=json.loads(read(FULL_NATIVE/f'output/{first:02d}.response.json'))\n                assert full_response['candidate_sha256']==FULL_MODEL and full_response['original_sha256']==MODEL and full_response['environment_reference_sha256']==REFERENCE")
    replace("baseline=baseline_dp(nodes);after,delta,outside=pair_dp(nodes,selected,baseline)", "baseline=baseline_dp(nodes);after,delta,outside=pair_dp(nodes,selected,baseline)\n                    full_world=full_response['worlds'][pos]\n                    assert full_world['public_sha256']==world['public_sha256'] and full_world['environment_graph_sha256']==world['environment_graph_sha256']\n                    assert len(full_world['rows'])==len(nodes)\n                    full_nodes=[]\n                    for node,old_row,full_row in zip(nodes,prior['rows'],full_world['rows'],strict=True):\n                        assert full_row['state']==old_row['state'] and full_row['legal']==old_row['legal']\n                        assert full_row['baseline_scores_f64_le_hex']==old_row['baseline_scores_f64_le_hex']\n                        assert full_row['branches']==old_row['branches']\n                        full_action=full_row['candidate_action'];assert full_row['legal'][full_action]\n                        full_nodes.append({**node,'baseline':full_action})\n                    full_value=baseline_dp(full_nodes);_,delta_full,_=pair_dp(full_nodes,selected,full_value)")
    replace("'baseline_root_value':display(baseline[0]),'candidate_root_value':display(after[0])", "'baseline_root_value':display(baseline[0]),'candidate_root_value':display(after[0]),\n                        'versus_full_edit_root_gain':display(delta_full[0]),\n                        'versus_full_edit_negative_states':sum(hi<0 for lo,hi in delta_full),\n                        'versus_full_edit_unresolved_states':sum(lo<0<=hi for lo,hi in delta_full)")
    replace("'negative_roots':sum(F(w['independent_root_gain']['hi'])<0 for w in worlds)}", "'negative_roots':sum(F(w['independent_root_gain']['hi'])<0 for w in worlds),\n                'versus_full_edit_mean_root_gain':display(tuple(sum((F(w['versus_full_edit_root_gain'][key]) for w in worlds),F())/64 for key in ('lo','hi'))),\n                'versus_full_edit_negative_states':sum(w['versus_full_edit_negative_states'] for w in worlds),\n                'versus_full_edit_unresolved_states':sum(w['versus_full_edit_unresolved_states'] for w in worlds)}")
    replace("assert result['native_calls']==64;result['status']='COMPLETE_BOTH_CANDIDATES_RETAINED'", "assert result['native_calls']==192;result['status']='COMPLETE_ALL_SIX_FIXED_ABLATIONS'")
    replace("result.update(wall_seconds=time.perf_counter()-start,parent_cpu_seconds=time.process_time()-cpu,", "result.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start,parent_cpu_seconds=time.process_time()-cpu,")
    replace("assert full_row['branches']==old_row['branches']", "assert full_row['branches']==old_row['branches']\n                        assert full_row['reference_endpoint_f64_le_hex']==old_row['reference_endpoint_f64_le_hex']")
    replace("full_action=full_row['candidate_action'];assert full_row['legal'][full_action]", "full_action=full_row['candidate_action'];assert full_row['legal'][full_action]\n                        full_scores=struct.unpack('<6d',bytes.fromhex(full_row['candidate_scores_f64_le_hex']))\n                        assert full_action==max((a for a in range(6)if full_row['legal'][a]),key=lambda a:(full_scores[a],-a))")
    replace("receipt=save(out/'RESULT.json',result)", "result['retained_evidence_bytes_before_final_result']=sum(p.stat().st_size for p in out.rglob('*')if p.is_file())\n        result['evidence_cap_bytes']=CAP\n        result['evidence_cap_satisfied']=False\n        if result['retained_evidence_bytes_before_final_result']+len(encoded(result))<=CAP:\n            result['evidence_cap_satisfied']=True\n        else:\n            result.update(status='FAIL_EVIDENCE_CAP',evidence_error='final complete retained bytes exceed fixed cap')\n        receipt=save(out/'RESULT.json',result)")
    ast.parse(source)
    for name, data in [('ablation_once.py',source.encode()),('PRIOR_GRADIENT_NATIVE_SOURCE.py',raw),
                       ('SOURCE_DERIVATION.patch',''.join(difflib.unified_diff(raw.decode().splitlines(True),source.splitlines(True),fromfile='qualified_gradient_native',tofile='six_head_ablation')).encode())]:
        with (HERE/name).open('xb') as stream:stream.write(data)
    result={'source_parent_sha256':hashlib.sha256(raw).hexdigest(),'source_sha256':hashlib.sha256(source.encode()).hexdigest(),
            'source_parent_role':'qualified generic native readback and independent graph code, not gradient results or candidates',
            'new_model_calls':0,'new_fits':0,'new_draws':0}
    with (HERE/'SOURCE_DERIVATION.json').open('x') as stream:json.dump(result,stream,indent=2)
    print(json.dumps(result))


if __name__ == '__main__':main()
