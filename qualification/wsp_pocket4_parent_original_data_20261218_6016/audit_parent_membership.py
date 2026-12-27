"""Read-only identity and row-membership audit; never import a model or tokenizer."""
from pathlib import Path
import ast,collections,hashlib,importlib.util,json,os,resource,signal,stat,sys,time,types
sys.dont_write_bytecode=True
resource.setrlimit(resource.RLIMIT_CPU,(5,5));resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2));signal.alarm(15)
START=time.monotonic();CPU=time.process_time();ROOT=Path(__file__).resolve().parent;RESEARCH=ROOT.parent
PINS={
 'dataset':(ROOT/'PARENT_ORIGINAL_DATASET.private.json','de7b1621262bf818e01402f51808fd8a7f54811ccbf1d9cdb6336325224b8fa9'),
 'bootstrap':(ROOT/'BOOTSTRAP_FREEZE_MANIFEST.private.json','60a7d4db242addeaf16abe5fc7e8b13c72b603153d960785faa45610ba5b7ce1'),
 'parent':(RESEARCH/'pocket4_parent_temporal_scope_20261218/inputs/parent_candidate.json','e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904'),
 'dataset_source':(ROOT/'source/dataset_b0d9d909.py','c5e303be8d4aae6aa62f06fc8c571d6f497e2d46a3cf3a8f9687fea73b2a90b3'),
 'integrity_source':(ROOT/'source/integrity_b0d9d909.py','071720ababa752545772ac5f5faf8a48cf38fc6136444eebc32a4dfeb32443c1'),
 'train_source':(ROOT/'source/train_ffec655e.py','67fa9638278ec899afc7df6547539ffbae1f42df6619d6763362e2c7d5c4a7df'),
 'observed62':(RESEARCH/'pocket4_historical_independent_audit_20261218/public/OBSERVED_SAMPLE_INDEX.json','3b9ca6b4b52dd285836f226d1bcc14c85cf37494fc045fb9e19c32ed480d8d0b'),
 'current32':(RESEARCH/'pocket4_historical_independent_audit_20261218/public/CURRENT_PRICE_TRAINING_INDEX.json','66e7274eed75b4948dc43760814fc15da7cdce07e1ff79ed0e6112ce99ed7e1d'),
 'act394':(RESEARCH/'pocket4_historical_independent_audit_20261218/public/ACT_SOURCE_394_INDEX.json','fd0b9fe20ddcba22a67e73ee0d9b4aeed89c5c12731726a5f9f0345503e886ee'),
}
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p,expected):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and not p.is_symlink() and s.st_size<=2*1024**2
 b=p.read_bytes();assert stamp(s)==stamp(p.stat()) and sha(b)==expected
 return b
raw={k:read(*v) for k,v in PINS.items()}
def unique(items):
 d={}
 for k,v in items:
  assert k not in d,'duplicate JSON key';d[k]=v
 return d
def parse(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(v):return sha(canonical(v))
dataset=parse(raw['dataset']);bootstrap=parse(raw['bootstrap']);parent=parse(raw['parent'])
assert digest(dataset)==parent['dataset_id']=='6be938c77498bc7f35a2f42d8f0d312d7b4b9eb19a65302de8ff854b9aaff854'
assert digest(bootstrap)==parent['frozen_bootstrap_id']=='7b9d10064d30ea3fee356ea32e16d34d901d93bce9833af774ef626b0e2934c2'
assert bootstrap['inventory_sha256']['datasets/'+parent['dataset_id']+'.json']==sha(raw['dataset'])
pc=dict(parent);cid=pc.pop('candidate_id');assert digest(pc)==cid
for key,name in [('dataset_source','dataset.py'),('integrity_source','integrity.py'),('train_source','train.py')]:assert sha(raw[key])==parent['source_sha256'][name]
objective=None
for node in ast.parse(raw['train_source']).body:
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='OBJECTIVE' for t in node.targets):objective=ast.literal_eval(node.value)
assert objective==parent['objective'] and objective['max_steps']==16 and objective['max_rows']==64
# Execute only the hash-bound, reviewed stdlib modules and their pure selection
# function. encode_rows, verify_source_prefixes, model imports and train.py are
# never called. Loading dataset.py defines encode_rows but does not import Laya.
pkg=types.ModuleType('_parent_bound_metadata');pkg.__path__=[str(ROOT/'source')];sys.modules[pkg.__name__]=pkg
for name,key in [('integrity','integrity_source'),('dataset','dataset_source')]:
 spec=importlib.util.spec_from_file_location(pkg.__name__+'.'+name,PINS[key][0]);mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
selector=sys.modules[pkg.__name__+'.dataset']
rows,exclusions=selector.rows_for_training(dataset,parent['window'])
selected=rows[-objective['max_rows']:]
assert len(selected)==parent['measurement']['scored_rows']
steps=min(objective['max_steps'],len(selected));assert steps==len(parent['measurement']['steps'])
presentations=collections.Counter(i for offset in range(steps) for i in range(offset,min(offset+2,len(selected))))
assert len(presentations)==parent['measurement']['optimizer_rows_unique']
by_sample={s['sample_id']:s for s in dataset['samples']};assert len(by_sample)==len(dataset['samples'])
assert all(digest(s['input_snapshot'])==s['sample_id'] for s in dataset['samples'])
index=[]
for i,r in enumerate(selected):
 s=by_sample[r['sample_id']];j=selector.HORIZONS.index(r['horizon_sec']);out=s['outcome_receipts'][j]
 index.append({'selected_index':i,'sample_id':r['sample_id'],'source_input_id':s['source_input_id'],'anchor_ms':r['anchor_ms'],'horizon_sec':r['horizon_sec'],'state_canonical_sha256':digest(r['state']),'question_canonical_sha256':digest(r['question']),'quotes_canonical_sha256':digest(s['input_snapshot']['quotes']),'target_class':r['target_class'],'outcome_receipt_digest':r['outcome_receipt_digest'],'outcome_observed_at_ms':out['observed_at_ms'],'outcome_available_at_ms':out['available_at_ms'],'teacher_probs_present':r['teacher_probs'] is not None,'optimizer_input_by_bound_source':i in presentations,'gradient_presentations_derived_from_original_16_steps':presentations[i]})
observed=parse(raw['observed62']);current=parse(raw['current32']);act=parse(raw['act394']);assert (len(observed),len(current),len(act))==(62,32,394)
parent_pairs={(r['anchor_ms'],r['horizon_sec']) for r in selected};parent_anchors={r['anchor_ms'] for r in selected}
overlap={'observed62_exact_anchor_horizon':sorted(parent_pairs & {(r['anchor_ms'],r['horizon_sec']) for r in observed}),'current32_anchor_only':sorted(parent_anchors & {r['anchor_ms'] for r in current}),'act394_anchor_only':sorted(parent_anchors & {r['anchor_ms'] for r in act}),'actual_act_training_subset_anchor_only':sorted(parent_anchors & {r['anchor_ms'] for r in act if r['selected_for_actual_act_training']})}
result={'schema':'hepta.pocket4-parent-original-dataset-membership-audit.v1','passed':True,'raw_dataset_recovered':True,'raw_dataset_sha256':sha(raw['dataset']),'parsed_dataset_digest':digest(dataset),'bootstrap_raw_sha256':sha(raw['bootstrap']),'parsed_bootstrap_digest':digest(bootstrap),'parent_candidate_id':cid,'parent_original_config_recovered':False,'source_prefix_contents_reverified_in_this_audit':False,'original_window':parent['window'],'counts':{'raw_samples':len(dataset['samples']),'raw_sample_horizon_opportunities':len(dataset['samples'])*2,'selected_scored_rows':len(selected),'excluded_sample_horizon_rows':len(exclusions),'optimizer_unique_rows_derived':len(presentations),'original_step_receipts':steps,'original_applied_step_receipts':sum(bool(r['applied']) for r in parent['measurement']['steps']),'gradient_presentations_derived':sum(presentations.values()),'pure_metadata_selector_calls':1,'new_model_forward':0,'new_tokenizer':0,'new_backward':0,'new_optimizer':0,'new_weight_edit':0,'new_Actor':0,'new_DP':0},'original_raw_sample_anchor_min_max':[min(s['anchor_ms'] for s in dataset['samples']),max(s['anchor_ms'] for s in dataset['samples'])],'selected_anchor_min_max':[min(r['anchor_ms'] for r in selected),max(r['anchor_ms'] for r in selected)],'target_class_counts':dict(sorted(collections.Counter(r['target_class'] for r in selected).items())),'exclusion_reason_counts':dict(collections.Counter(r['reason'] for r in exclusions)),'intersections':overlap,'comparison_key_scope':'Exact anchor/horizon for observed62; anchor-only for current32 and ACT indexes, whose input-hash namespaces are not silently equated. These timestamp nonoverlaps do not imply statistical independence or lack of model-selection exposure.','parent_action_head_trained':parent['action_head_trained'],'rows':index,'exclusions':exclusions,'declared_source_prefixes':dataset['source_prefixes'],'input_bindings':{k:{'path':str(PINS[k][0]),'bytes':len(b),'sha256':sha(b)} for k,b in raw.items()},'limitations':['Original config bytes and original runtime execution attestation are not recovered by this metadata audit.','Source-prefix payloads are declared but not read or reverified here.','The two historical jobs were already exposed and rejected; no fresh or promotion dataset is established.','Upstream pretrained exposure, statistical dependence, hidden-vector collisions and later model selection are not excluded.'],'python':sys.version,'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
out=ROOT/'PARENT_DATASET_MEMBERSHIP_RESULT.json'
with out.open('xb') as f:f.write((json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({k:result[k] for k in ['passed','raw_dataset_sha256','parsed_dataset_digest','counts','intersections','CPU_seconds','wall_seconds']},sort_keys=True))
