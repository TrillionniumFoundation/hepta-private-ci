"""Only verify retained file bytes and ordering; no new matrix applications."""
import json,hashlib,struct,math
from pathlib import Path
from fractions import Fraction as F
ROOT=Path('/tmp/wsp0b80-affine-saved512-delivery-v1/bundle/event')
def sha(raw):return hashlib.sha256(raw).hexdigest()
manifest=json.loads((ROOT/'REMOTE_EVENT_MANIFEST.json').read_bytes())
for r in manifest['files']:
    raw=(ROOT/r['path']).read_bytes()
    assert len(raw)==r['bytes'] and sha(raw)==r['sha256']
protocol=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_bytes())
inputs={}
for key,r in protocol['inputs'].items():
    raw=(ROOT/r['path']).read_bytes()
    assert len(raw)==r['bytes'] and sha(raw)==r['sha256']
    inputs[key]=raw
out=ROOT/'output'
result=json.loads((out/'RESULT.json').read_bytes())
outputs=json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
for r in outputs['files']:
    raw=(out/r['path']).read_bytes()
    assert len(raw)==r['bytes'] and sha(raw)==r['sha256']
word=(out/'affine.matrix.F64.words').read_bytes()
artifact=(out/'affine.matrix.safetensors').read_bytes()
hl=struct.unpack_from('<Q',artifact,0)[0]
header=json.loads(artifact[8:8+hl])
assert header['price_readout.matrix']=={'dtype':'F64','shape':[7,7],'data_offsets':[0,392]}
assert artifact[8+hl:]==word
actual=json.loads(inputs['native_measurements'])['observations'][13:]
M=1<<23
decoded=[F.from_float(v) for v in struct.unpack('<49d',word)]
assert all(decoded[i]==F(o['candidate_native']['values'][0],M*M) for i,o in enumerate(actual))
assert all(sum(decoded[k*7+l] for k in range(7))==1 for l in range(7))
assert all(v>=F(1,M) for v in decoded)
old=list(struct.iter_unpack('<7d',inputs['old_normalized_q']))
new=list(struct.iter_unpack('<7d',(out/'affine.normalized_q.f64le').read_bytes()))
rows=json.loads(inputs['train_index'])+json.loads(inputs['exposed_index'])
assert len(old)==len(new)==len(rows)==512
changes=[];old_zero=[];new_zero=[];hits=[0,0]
for i,(oq,nq,row) in enumerate(zip(old,new,rows)):
    assert all(math.isfinite(v) and 0<v<=1 for v in nq)
    y=row['target_class'];op=max(range(7),key=lambda k:oq[k]);np=max(range(7),key=lambda k:nq[k])
    if op!=np:changes.append(i)
    if oq[y]==0:old_zero.append(i)
    if nq[y]==0:new_zero.append(i)
    if np==y:hits[i>=32]+=1
assert changes==[] and old_zero==[358,359,360,361,362,363,434,511] and new_zero==[]
assert hits==[13,115]
review={'schema':'hepta.research.affine512.independent-byte-review.v1',
    'source':'recovered original bytes only; no scoring producer, optimizer or model imported',
    'source_sha256':sha(Path(__file__).read_bytes()),
    'event_files_verified':len(manifest['files']),'input_files_verified':len(inputs),
    'output_files_verified_excluding_manifest':len(outputs['files']),
    'matrix_F64_words_bound_to_actual_native_returns':49,
    'stored_positive_exact_columns_verified':True,
    'stored_prediction_changes':changes,'stored_old_zero_target_rows':old_zero,
    'stored_new_zero_target_rows':new_zero,'stored_hits_train32_exposed480':hits,
    'matrix_words_sha256':sha(word),'artifact_sha256':sha(artifact),
    'result_sha256':sha((out/'RESULT.json').read_bytes()),
    'new_matrix_applications':0,'new_model_calls':0,'new_NLL_or_Brier_computations':0,
    'published_NLL_and_Brier':'consumed from original ROG result; not recomputed in local profile'}
target=ROOT.parent/'SAVED_BYTES_REVIEW.json'
with target.open('x') as f:json.dump(review,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(review,sort_keys=True))

