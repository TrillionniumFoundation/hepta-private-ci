"""Seal two complete comparisons after both final training candidates are fixed."""
from pathlib import Path
from datetime import datetime, timezone
import base64
import gzip
import hashlib
import io
import json
import tarfile

ROOT=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/state/wsp-terminal-gradient-native-20261205-v1'
TRAINING='/home/qian-qi/.local/state/wsp-terminal-q-gradient-20261205-v1'
COMPILER='/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1'
TRAINING_PLAN_SHA='153106413edebbac3c29ceaeafcb0bafcc4e30c96bc4c0bd3cc0eceb3c44e082'


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    old_raw=(ROOT/'PRIOR_NATIVE_PLAN.json').read_bytes()
    assert pin(old_raw)['sha256']=='35c13567c3dba8b8c8dcaa5276265459f63cb0cbedfc72d33ae8d01b2c70cbcb'
    old=json.loads(old_raw)
    training_raw=(ROOT/'TRAINING_RESULT_REFERENCE.json').read_bytes()
    training=json.loads(training_raw)
    assert training['plan_sha256']==TRAINING_PLAN_SHA
    assert training['status']=='COMPLETED_REQUIRES_DUAL_NATIVE_COMPARISON' and training['inputs_unchanged']
    assert training['constraint_rows']==34878 and training['fixed_comparisons']==38214
    assert set(training['methods'])=={'fista','adam'} and training['new_model_calls']==0 and training['new_draws']==0
    names=['PLAN.md','single_compare.py','run_both.py','prepare_plan.py','DERIVATION.patch','prior_terminal_native.py',
           'independent_graph.py','independent_ndu.py','joint_ndu.py','independent_all_cost.py',
           'independent_finite_primitives.py','owned_cleanup.py','PRIOR_NATIVE_PLAN.json','TRAINING_RESULT_REFERENCE.json']
    sources=[dict(path=REMOTE+'/'+name,**pin((ROOT/name).read_bytes())) for name in names]
    # The original compiler proposal and menu result are not required to measure
    # gradient candidates; retain only the fixed masks/target and their sources.
    excluded={COMPILER+'/output/RESULT.json',COMPILER+'/output/SELECTION.json',COMPILER+'/output/02.CANDIDATE_MODEL.json'}
    base=[item for item in old['inputs'] if item['path'] not in excluded]
    assert not any('CANDIDATE_MODEL' in item['path'] or 'SOLVER' in item['path'] for item in base)
    assert sum(item['path']==COMPILER+'/output/02.TARGET.json' for item in base)==1
    assert sum(item['path']==COMPILER+'/output/CONSTRUCTION_SEAL.json' for item in base)==1
    base.append(dict(path=TRAINING+'/output/RESULT.json',**pin(training_raw)))
    plans={}
    for method in ['fista','adam']:
        record=training['methods'][method]['serialized_exact_check']
        assert record['budget_exact'] and record['eligible_for_readonly_native_comparison']
        assert record['exact_constraints']==34878
        assert record['candidate']['path']==TRAINING+'/output/'+method+'/CANDIDATE.json'
        inputs=base+[record['candidate']]
        assert len({item['path'] for item in inputs+sources})==len(inputs)+len(sources)
        plan={'schema':'hepta.terminal-gradient-all-cost-native-plan.v1','status':'SEALED_BEFORE_NATIVE_CALLS',
              'frozen_utc':datetime.now(timezone.utc).isoformat(),'method':method,
              'candidate_sha256':record['candidate']['sha256'],'candidate':record['candidate'],
              'serialized_margin_gate':record['final_exact_gate'],'serialized_margin_violations':record['exact_violations'],
              'training_plan_sha256':TRAINING_PLAN_SHA,'training_result_sha256':pin(training_raw)['sha256'],
              'remote_directory':REMOTE+'/'+method,'inputs':inputs,'sources':sources,
              'new_fit_calls':0,'new_optimizer_calls':0,'new_draws':0,'blind256_accessed':False,'fresh64_accessed':False,
              'candidate_selection_changed':False,'linear_calls':32,'all_cost_NDU_calls':32,
              'worlds':64,'native_states':29215,'original_C0_mask_closure_count':199931,
              'limits':old['limits'],'all_cost_qualification':old['all_cost_qualification'],
              'fixed_target':{'ordinal':43,'state':19506,'action':5}}
        folder=ROOT/method;folder.mkdir(exist_ok=False)
        raw=encoded(plan)
        with (folder/'PLAN.json').open('xb') as stream:stream.write(raw)
        plans[method]=pin(raw)
    run={'schema':'hepta.terminal-gradient-all-cost-native-orchestration.v1','methods':['fista','adam'],
         'frozen_utc':datetime.now(timezone.utc).isoformat(),'method_plans':plans,
         'sources':{name:pin((ROOT/name).read_bytes()) for name in names},'native_calls':128,
         'outer_timeout_seconds':960,'host':'rog','cpu_quota_percent':100,'memory_max_bytes':2*1024**3,
         'nice':19,'initial_free_bytes':1024**3,'no_quality_dependent_selection':True,
         'new_draws':0,'new_optimizer_calls':0}
    raw=encoded(run)
    with (ROOT/'RUN_PLAN.json').open('xb') as stream:stream.write(raw)
    payload=io.BytesIO()
    with tarfile.open(fileobj=payload,mode='w') as archive:
        for name in names+['RUN_PLAN.json','fista/PLAN.json','adam/PLAN.json']:
            data=(ROOT/name).read_bytes();member=tarfile.TarInfo(name)
            member.size=len(data);member.mode=0o600;member.mtime=0
            archive.addfile(member,io.BytesIO(data))
    stage=gzip.compress(payload.getvalue(),mtime=0)
    (ROOT/'STAGE.tar.gz').write_bytes(stage);(ROOT/'STAGE.b64').write_bytes(base64.b64encode(stage))
    receipt={'run_plan':pin(raw),'method_plans':plans,'stage':pin(stage),'inputs_per_method':len(base)+1,
             'sources':len(names),'members':len(names)+3}
    (ROOT/'STAGE.json').write_bytes(encoded(receipt));print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':main()
