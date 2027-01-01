"""Run the reviewed recentering postprocessor on the one actual saved training trial."""
from pathlib import Path
import hashlib, importlib.util, json, os, resource
from fractions import Fraction
resource.setrlimit(resource.RLIMIT_CPU,(10,15))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
BASE=Path('/home/agent/ndu-r399-recovery')
OUT=BASE/'recenter_actual_context_one_update_v1'
OUT.mkdir(mode=0o700)
def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def write(name,raw):
    with (OUT/name).open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if (OUT/name).read_bytes()!=raw: raise ValueError('whole readback')
def enc(o): return (json.dumps(o,sort_keys=True,separators=(',',':'))+'\n').encode()
def packet(path,expected):
    raw=path.read_bytes()
    if pin(raw)!=expected: raise ValueError('original packet pin')
    obj=json.loads(raw); result={}
    for m in obj.get('files',obj.get('members')):
        name=m.get('name',m.get('filename')); data=m['content'].encode()
        if name in result or pin(data)!={k:m[k] for k in ('bytes','sha256')}:
            raise ValueError('member pin')
        result[name]=data
    return result
actual=packet(BASE/'audit/training_context_actual_v1/R399_TRAINING_PRIORITY_ACTUAL.packet.json',
 dict(bytes=635526,sha256='ecf4c0cc4299234d48fc3461666d66690361a0c97fdf4759b077aa59d83de36a'))
source=packet(BASE/'proof/recenter_saved_trial_source_v1/RECENTER_SAVED_TRIAL_SOURCE.complete.json',
 dict(bytes=691892,sha256='b1dc0dd81bdb0179add93d7148cca16337b254f5423b93da8f78fb31971d7dfb'))
code=source['source/recenter_saved_trial.py']
if pin(code)!=dict(bytes=22136,sha256='f88c15683c9df634a13daa8bf8e3543fbbadab4ab2bfa2fdb3e8daecc5cde9e1'):
    raise ValueError('reviewed postprocessor')
report=json.loads(actual['RESULT.original.json']);arm,=report['arms'];update,=arm['updates'];trial,=update['trials']
raw=actual['DYADIC.context_ndu.update.0.trial.0.json'];witness=json.loads(raw)
if not (report['passed'] and report['execution_complete'] and arm['accepted_updates']==1
        and trial['accepted'] and trial['trial']==0 and trial['exact_observed_improvement']
        and trial['dyadic_witness']==dict(file='DYADIC.context_ndu.update.0.trial.0.json',**pin(raw))
        and witness['old_generation']==update['generation']
        and witness['candidate_generation']==trial['generation']):
    raise ValueError('original training decision join')
run=json.loads(actual['RUN_RECEIPT.json'])
if not (run['passed'] and run['whole_tree_quiescent_before_artifact_io']
        and run['input_before']==run['input_after'] and run['source_before']==run['source_after']):
    raise ValueError('original source and input join')
gate=[v for k,v in run['source_before'].items() if k.endswith('/training_dyadic_gate.py')]
if len(gate)!=1 or gate[0]['sha256']!='c741e95db1edd93f2ffc2e9595ef83286d5a3b176d0f58eec8eca7085c416c6a':
    raise ValueError('actual original gate source')
binding=dict(witness_sha256=pin(raw)['sha256'],gate_source_sha256=gate[0]['sha256'],
 trial_label=witness['trial_label'],old_generation=witness['old_generation'],
 candidate_generation=witness['candidate_generation'])
write('recenter_saved_trial.py',code);write('DYADIC.original.json',raw);write('BINDING.json',enc(binding))
spec=importlib.util.spec_from_file_location('reviewed_recenter_actual',OUT/'recenter_saved_trial.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
journal={};result=None;error=None
try: result=module.recenter_saved_trial(raw,binding,journal)
except BaseException as e: error=dict(type=type(e).__name__,message=str(e))
out=dict(schema='hepta.root.actual-one-trial-recentering.v1',
 original_training_job='1a2d36f4e93-5600-28fb',status='PASS' if error is None else 'FAILED',
 source=pin(code),input=pin(raw),binding=binding,result=result,journal=journal,first_error=error,
 model_calls=0,new_H_calls=0,new_root_calls=0,training_decision_changed=False)
data=enc(module.exact_json(out))
if len(data)>4194304: raise ValueError('complete journal cap')
write('ACTUAL_RECENTER_RESULT.json',data)
brief=dict(status=out['status'],first_error=error,report=pin(data),
 checks=len(journal['checks']),operations=journal['operations'],max_bits=journal['maximum_fraction_bits'])
if result is not None:
    brief['approximate_display']={k:float(result[k]) if result[k] is not None else None for k in
      ('mean_shift','old_gap_upper','same_pair_improvement_lower','centering_bonus','recentered_improvement_lower','bonus_over_old_gap')}
write('SUMMARY.json',enc(brief)); print(json.dumps(brief,sort_keys=True))
raise SystemExit(0 if error is None else 1)
