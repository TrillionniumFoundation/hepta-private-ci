"""Freeze two complete native comparisons; no native invocation or selection."""
from pathlib import Path
from datetime import datetime,timezone
import base64
import gzip
import hashlib
import io
import json
import tarfile

ROOT=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/state/wsp-joint-q-gradient-native-20261205-v1'
TRAINING='/home/qian-qi/.local/state/wsp-joint-q-gradient-20261205-v1'
TARGET='/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2/output/01.TARGET.json'


def encoded(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    old_raw=(ROOT/'PRIOR_NATIVE_PLAN.json').read_bytes();assert pin(old_raw)['sha256']=='9767a349e4d69deda5201c03e1d743f5aceadb08035ac5c98b3ec44fe06fd277'
    old=json.loads(old_raw)
    training_raw=(ROOT/'TRAINING_RESULT_REFERENCE.json').read_bytes();assert pin(training_raw)['sha256']=='f31f748896541e178b1d499ffa7acf9b7a94cae73bbc516473b6609e47a7f58e'
    training=json.loads(training_raw);assert training['status']=='COMPLETED_REQUIRES_DUAL_NATIVE_COMPARISON' and training['inputs_unchanged']
    names=['PLAN.md','single_compare.py','run_both.py','prepare_plan.py','DERIVATION.patch','prior_joint_native.py',
           'independent_graph.py','independent_ndu.py','joint_ndu.py','owned_cleanup.py','PRIOR_NATIVE_PLAN.json','TRAINING_RESULT_REFERENCE.json']
    sources=[dict(path=REMOTE+'/'+n,**pin((ROOT/n).read_bytes())) for n in names]
    # Retain the already qualified dependency inventory, excluding every target
    # map artifact except the fixed target descriptor; no LP candidate is needed.
    base=[x for x in old['inputs'] if '/wsp-train64-joint-target-map-' not in x['path']]
    base.append({'path':TARGET,'bytes':3092,'sha256':'359566f4bab7e975c0e4687c9ae95a587659bde61f5c711c092db5c685ea5861'})
    base.append(dict(path=TRAINING+'/output/RESULT.json',**pin(training_raw)))
    method_plans={}
    for method in ['fista','adam']:
        record=training['methods'][method]['serialized_exact_check'];assert record['budget_exact'] and record['eligible_for_readonly_native_comparison']
        inputs=base+[record['candidate']]
        assert len({p['path'] for p in inputs+sources})==len(inputs)+len(sources)
        plan={'schema':'hepta.joint-gradient-dual-native-plan.v1','status':'SEALED_BEFORE_NATIVE_CALLS',
              'frozen_utc':datetime.now(timezone.utc).isoformat(),'method':method,'candidate_sha256':record['candidate']['sha256'],
              'candidate':record['candidate'],'serialized_margin_gate':record['final_exact_gate'],
              'serialized_margin_violations':record['exact_violations'],'remote_directory':REMOTE+'/'+method,
              'inputs':inputs,'sources':sources,'new_fit_calls':0,'new_optimizer_calls':0,'new_draws':0,
              'blind256_accessed':False,'fresh64_accessed':False,'candidate_selection_changed':False,
              'linear_calls':32,'NDU_calls':32,'worlds':64,'native_states':29215,'augmented_states':199931,
              'limits':old['limits'],'fixed_target':{'ordinal':7,'state':3164,'action':4}}
        folder=ROOT/method;folder.mkdir(exist_ok=False);raw=encoded(plan)
        with (folder/'PLAN.json').open('xb') as f:f.write(raw)
        method_plans[method]=pin(raw)
    run={'schema':'hepta.joint-gradient-dual-native-orchestration.v1','methods':['fista','adam'],
         'frozen_utc':datetime.now(timezone.utc).isoformat(),'method_plans':method_plans,
         'sources':{n:pin((ROOT/n).read_bytes()) for n in names},'native_calls':128,'outer_timeout_seconds':960,
         'host':'rog','cpu_quota_percent':100,'memory_max_bytes':2*1024**3,'nice':19,'initial_free_bytes':1024**3,
         'no_quality_dependent_selection':True,'new_draws':0,'new_optimizer_calls':0}
    run_raw=encoded(run)
    with (ROOT/'RUN_PLAN.json').open('xb') as f:f.write(run_raw)
    payload=io.BytesIO()
    with tarfile.open(fileobj=payload,mode='w') as tar:
        for n in names+['RUN_PLAN.json','fista/PLAN.json','adam/PLAN.json']:
            data=(ROOT/n).read_bytes();member=tarfile.TarInfo(n);member.size=len(data);member.mode=0o600;member.mtime=0;tar.addfile(member,io.BytesIO(data))
    stage=gzip.compress(payload.getvalue(),mtime=0);(ROOT/'STAGE.tar.gz').write_bytes(stage);(ROOT/'STAGE.b64').write_bytes(base64.b64encode(stage))
    receipt={'run_plan':pin(run_raw),'method_plans':method_plans,'stage':pin(stage),'inputs_per_method':len(base)+1,'sources':len(names),'members':len(names)+3}
    (ROOT/'STAGE.json').write_bytes(encoded(receipt));print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':main()
