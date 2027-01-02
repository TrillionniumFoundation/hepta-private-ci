"""Read-only post-hoc audit of stored models/results, never inference or training."""
import time
START = time.monotonic()
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import zipfile

signal.alarm(15)
ROOT = Path('/tmp/wsp-20a6-neuron/sealed_baseline_audit_v1')
INPUT = Path('/tmp/hepta-q147-input-rebuild-after-environment-loss-20261202-v1/portable_inputs')
METHOD = Path('/tmp/wsp-20a6-neuron/fresh128_native_v1/reference/original/source/tools/hcsn/wsp_20261122_next/semantic/run_head_edit.py')
ARMS = ('ORIGINAL/KEEP','ORIGINAL/SEALED_DIRECT','ORIGINAL/SEALED_BP_RAW_DESCRIPTIVE')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=sha(raw))

def objf(value):
    return Fraction(int(value['numerator']), int(value['denominator']))

def enc(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator), approximate=float(value))

def signed_summary(values):
    return dict(count=len(values), positive=sum(v>0 for v in values), zero=sum(v==0 for v in values),
                negative=sum(v<0 for v in values), mean=enc(sum(values,Fraction())/len(values)),
                minimum=enc(min(values)), maximum=enc(max(values)))

def typed(value):
    if type(value) is float:
        assert math.isfinite(value)
        return ['float64',struct.pack('>d',value).hex()]
    if type(value) is dict:
        return ['dict',[[k,typed(value[k])] for k in sorted(value)]]
    if type(value) is list:
        return ['list',[typed(v) for v in value]]
    assert type(value) in (str,int,bool,type(None))
    return [type(value).__name__,value]

def qrows(model):
    net=model['network']
    assert len(net['w2'])==len(net['b2'])==4 and all(len(r)==48 for r in net['w2'])
    return [list(row)+[bias] for row,bias in zip(net['w2'],net['b2'])]

def qbytes(rows):
    return struct.pack('<'+'d'*196,*(x for row in rows for x in row))

def nonhead(model):
    x=copy.deepcopy(model)
    del x['network']['w2'],x['network']['b2']
    return typed(x)

manifest=json.loads((INPUT/'EXPORT_PROTOCOL.json').read_bytes())
assert pin(INPUT/'EXPORT_PROTOCOL.json')['sha256']=='c45b8daaa5ffd041afcb31f1bbfcb3df30aa84811c585ee3ee5b2cc38cf2e073'
authority={v['member']:v for v in manifest['files']}
source_inputs=[]
def bound(member):
    p=INPUT/member;v=pin(p);a=authority[member]
    assert v['bytes']==a['bytes'] and v['sha256']==a['sha256']
    source_inputs.append(v)
    return p

archive=bound('original/08_COMPLETE_MODELS.zip')
with zipfile.ZipFile(archive) as z:
    registry=json.loads(z.read('REGISTRY.json'))
    arm_registry={a['id']:a for a in registry['arms'] if a['id'] in ARMS}
    models={a:json.loads(z.read(a.replace('/','_')+'.MODEL.json')) for a in ARMS}
    for a in ARMS:
        raw=z.read(a.replace('/','_')+'.MODEL.json');spec=arm_registry[a]['model_file']
        assert len(raw)==spec['bytes'] and sha(raw)==spec['sha256']
        assert models[a]['fit']==11 and models[a]['family']=='renewal'
rows={a:qrows(models[a]) for a in ARMS};base=rows[ARMS[0]]
q0=[Fraction(x) for row in base[:3] for x in row]
radius=sum(x*x for x in q0)/4
model_results={}
for a in ARMS:
    assert nonhead(models[a])==nonhead(models[ARMS[0]])
    assert typed(rows[a][3])==typed(base[3])
    assert sha(qbytes(rows[a]))==arm_registry[a]['model_identity']['head_f64_le_sha256']
    delta=[Fraction(x)-y for x,y in zip([v for row in rows[a][:3] for v in row],q0)]
    squared=sum(x*x for x in delta)
    model_results[a]=dict(model=arm_registry[a]['model_file'],head_sha256=sha(qbytes(rows[a])),
      nonhead_typed_tree_and_B49_words_equal_to_KEEP=True,
      changed_Q147_words=sum(struct.pack('>d',x)!=struct.pack('>d',y) for x,y in zip([v for row in rows[a][:3] for v in row],[v for row in base[:3] for v in row])),
      exact_delta_squared=enc(squared),exact_original_R0_squared=enc(radius),
      exact_delta_squared_ratio=enc(squared/radius),exact_original_ball_pass=squared<=radius)

worlds=[]; inherited_exact_negative={a:0 for a in ARMS}; stored_f64_negative={a:0 for a in ARMS}
for member in [v['member'] for v in manifest['files'] if v['member'].startswith('original/') and v['member'].endswith('.zip') and v['member']!='original/08_COMPLETE_MODELS.zip']:
    path=bound(member)
    with zipfile.ZipFile(path) as z:
        members=json.loads(z.read('MEMBER_SHA256.json'))
        raw={name:z.read(name) for name in members}
        for name,bs in raw.items():
            assert len(bs)==members[name]['bytes'] and sha(bs)==members[name]['sha256']
        b=json.loads(raw['BINDINGS.json']);r=json.loads(raw['ORIGINAL_WORLD_RESULT.json']);g=json.loads(raw['GRAPH.json'])
        n=b['states'];root=g['initial'];assert r['states']==n and 0<=root<n
        item=dict(id=b['label'],states=n,archive=pin(path),source_frame=b['original_frame'],source_group=b['original_group'],
          roots={},delta_from_KEEP={},expected_gross={},expected_fees={},inherited_exact_negative_state_counts={},
          stored_F64_negative_state_counts={},action_changes_from_KEEP={})
        actions={};values={}
        for a in ARMS:
            prefix=a.replace('/','_');actions[a]=struct.unpack('<'+'q'*n,raw[prefix+'_actions.i64le']);values[a]=struct.unpack('<'+'d'*n,raw[prefix+'_values.f64le'])
            assert all(math.isfinite(v) for v in values[a])
            assert b['metadata'][a]['model_file']==arm_registry[a]['model_file']
            assert b['metadata'][a]['model_identity']==arm_registry[a]['model_identity']
            assert r['head_pins'][a]==model_results[a]['head_sha256']
            v=objf(b['exact_roots'][a]);e=r['reports'][a]['exact'];k=objf(b['exact_roots'][ARMS[0]])
            assert v==objf(r['exact_utilities'][a])==objf(e['new_root'])
            assert k==objf(e['old_root']) and v-k==objf(e['root_delta'])==objf(e['candidate_occupancy_advantage_sum'])
            gross,fee=objf(e['expected_terminal_reward']),objf(e['expected_total_fees'])
            assert v==gross-fee
            assert values[a][root]==r['utilities'][a]
            negative=e['negative_value_states'];assert len(negative)==len(set(negative)) and all(0<=i<n for i in negative)
            flips=sum(x!=y for x,y in zip(actions[a],actions[ARMS[0]]))
            assert flips==r['reports'][a]['action_changes_from_own_keep']
            fn=sum(x<y for x,y in zip(values[a],values[ARMS[0]]))
            item['roots'][a]=enc(v);item['delta_from_KEEP'][a]=enc(v-k)
            item['expected_gross'][a]=enc(gross);item['expected_fees'][a]=enc(fee)
            item['inherited_exact_negative_state_counts'][a]=len(negative)
            item['stored_F64_negative_state_counts'][a]=fn;item['action_changes_from_KEEP'][a]=flips
            inherited_exact_negative[a]+=len(negative);stored_f64_negative[a]+=fn
        worlds.append(item)
assert len(worlds)==16 and sum(w['states'] for w in worlds)==8688
prior= json.loads(bound('original/25_RESULT.json').read_bytes())
summaries={}
for split,selected in [('ALL16',worlds),('IID',[w for w in worlds if w['id'].startswith('IID')]),('OOD',[w for w in worlds if w['id'].startswith('OOD')])]:
    s={}
    for a in ARMS:
        rs=[objf(w['roots'][a]) for w in selected];ds=[objf(w['delta_from_KEEP'][a]) for w in selected]
        assert sum(rs,Fraction())/len(rs)==objf(prior['descriptive_root_means'][split][a]['exact'])
        s[a]=dict(root=signed_summary(rs),gain_from_KEEP=signed_summary(ds),
          negative_root_ids=[w['id'] for w in selected if objf(w['delta_from_KEEP'][a])<0],
          action_flips=sum(w['action_changes_from_KEEP'][a] for w in selected),
          inherited_exact_negative_states=sum(w['inherited_exact_negative_state_counts'][a] for w in selected))
    s['BP_MINUS_DIRECT']=signed_summary([objf(w['roots'][ARMS[2]])-objf(w['roots'][ARMS[1]]) for w in selected])
    summaries[split]=s

result=dict(schema='hepta-sealed-original16-readonly-baseline-audit-v1',status='PASS_STORED_BINDINGS_AND_DESCRIPTIVE_AGGREGATION',
    source=pin(Path(__file__)),inputs=source_inputs,method_source_read_but_not_used_to_infer_sealed_lineage=pin(METHOD),
    original_model_note=prior['model_baseline_note'],models=model_results,worlds=worlds,summaries=summaries,
    scope=dict(original16_seen_dev=True,new_training=0,new_neural_forwards=0,new_RN=0,new_DP=0,new_models=0,new_worlds=0,
      new_parameter_norm_checks=3,stored_exact_roots_and_PDI_inherited_not_recomputed=True,
      all_state_exact_vectors_absent_from_original_archives=True,
      scientific_claim='Same stored checkpoints/support/anchor arithmetic and exact-root summaries; no training lineage or equal selection-cost claim.',
      model_label_BP_not_itself_verified_training_lineage=True,
      run_head_edit_pristine_parent='84c4386d0c8725959da10862cdfaad73b654b80e908f3de8d2383530767a38ac',
      current_anchor='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'))
ROOT.mkdir(exist_ok=True)
with (ROOT/'RESULT.json').open('x') as stream:
    json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')
usage=resource.getrusage(resource.RUSAGE_SELF)
cost=dict(status='COMPLETE_READONLY_AUDIT',CPU_seconds=usage.ru_utime+usage.ru_stime,
  wall_seconds=time.monotonic()-START,maxrss_KiB=usage.ru_maxrss,
  scope='Whole audit process RUSAGE_SELF through final pre-cost-write; no independent child/family accounting.',result=pin(ROOT/'RESULT.json'),
  new_optimizer_calls=0,new_neural_forward=0,new_DP=0)
with (ROOT/'COST.json').open('x') as stream:json.dump(cost,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'result':cost['result'],'cost':cost,'summary':summaries,'model_ball':{a:{k:v for k,v in m.items() if k in ['exact_delta_squared_ratio','exact_original_ball_pass','changed_Q147_words']} for a,m in model_results.items()}}))
