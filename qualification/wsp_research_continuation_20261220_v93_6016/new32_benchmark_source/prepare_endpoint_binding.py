"""Bind only C82 endpoint bytes and identity manifests; forbidden quality remains unopened."""
import base64,hashlib,json,os,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'source'))
from candidate_words import validate_candidate

def sha(b):return hashlib.sha256(b).hexdigest()
def enc(o):return (json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':sha(b)}
def write_new(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
 r=ROOT/'C82_recovery';x=r/'endpoint_only'
 recovery=json.loads((r/'ENDPOINT_RECOVERY.private.json').read_bytes())
 if recovery['archive_sha256']!='604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee':raise ValueError('original C82 archive')
 rows={}
 for name in ('MODEL_BEFORE.json','MODEL_CANDIDATE.json','MODEL_RESTORED.json','MODEL_FINAL.json'):
  rows[name]=json.loads((x/name).read_bytes())
 before=rows['MODEL_BEFORE.json'];candidate=rows['MODEL_CANDIDATE.json']
 if rows['MODEL_RESTORED.json']!=before or rows['MODEL_FINAL.json']!=before:raise ValueError('whole-identity restoration')
 for v in rows.values():
  if sha(enc(v['parameters']))!=v['canonical_parameter_manifest_sha256'] or v['unique_numel']!=494032768 or v['unique_raw_bytes']!=1976131072:raise ValueError('canonical parameter record')
 if before['canonical_parameter_manifest_sha256']!='391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1':raise ValueError('same full original parent')
 if candidate['aliases']!=before['aliases'] or candidate['buffers']!=before['buffers']:raise ValueError('alias or buffer change')
 a={z['name']:z for z in before['parameters']};b={z['name']:z for z in candidate['parameters']}
 support={'model.layers.14.mlp.'+q+'.weight' for q in ('gate_proj','up_proj','down_proj')}
 if set(a)!=set(b):raise ValueError('parameter structure')
 for name,record in b.items():
  if name in support:
   if record['non_edit_bytes_sha256']!=a[name]['sha256']:raise ValueError('outside support identity')
   if {k:v for k,v in record.items() if k not in ('sha256','non_edit_bytes_sha256')}!={k:v for k,v in a[name].items() if k!='sha256'}:raise ValueError('support structural identity')
  elif record!=a[name]:raise ValueError('unselected parameter identity')
 cfg=json.loads((ROOT.parent/'wsp_E3_eight_subsets_v90/CONFIG_D8_FROZEN.json').read_bytes())
 original=base64.b64decode(cfg['inputs']['ORIGINAL_2688.f32le']['base64'],validate=True)
 adam=(x/'ADAM_C82_2688.f32le').read_bytes()
 budget=validate_candidate(original,adam,'28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28')
 if not budget['admitted']:raise ValueError('fixed global coordinate/L2 gate')
 write_new(ROOT/'inputs.private/ADAM_C82_2688.f32le',adam)
 p={'schema':'c82-opaque-endpoint-provenance-v1','archive':{'bytes':3210826,'sha256':recovery['archive_sha256']},
    'endpoint':pin(x/'ADAM_C82_2688.f32le'),'endpoint_layout':recovery['edit_layout'],
    'endpoint_member_source':'EDIT_SLICES.bin [10752,21504), as declared by the fixed C82 worker before/candidate/restored saves',
    'edit_slices':pin(x/'EDIT_SLICES.bin'),'training_state_opaque':pin(x/'TRAINING_STATE.bin'),
    'training_state_numeric_values_or_losses_read':False,'quality_members_read':[],
    'identity_manifest_files':{n:pin(x/n) for n in rows},'whole_identity_restored':True,
    'parent_support_sha256':recovery['parent_support_sha256'],'restored_support_sha256':recovery['restored_support_sha256'],
    'parent_parameter_manifest_sha256':before['canonical_parameter_manifest_sha256'],
    'candidate_parameter_manifest_sha256':candidate['canonical_parameter_manifest_sha256'],
    'changed_parameter_names':sorted(support),'non_support_checks_from_retained_full_parameter_manifest':True,
    'whole_model_binary_not_reloaded_in_this_recovery':True,'budget':budget,
    'actual_C82_protocol':pin(ROOT.parent/'root_wsp_v88_recovery/C82_endpoint_projection/artifacts/PROTOCOL.json'),
    'C82_source_input_config':pin(ROOT.parent/'root_wsp_v72/matched_budget_adam_v82_input_contract/CONFIG_C_PROPOSED.json'),
    'source_exposure_union':pin(ROOT/'inputs.private/EXPOSURE_UNION160.json'),
    'selected_endpoint':'Root fixed original completed C82, not earlier failed v81; no endpoint selected using C quality in this branch',
    'new_target_or_training_calls':0}
 write_new(ROOT/'inputs.private/C82_ENDPOINT_PROVENANCE.json',enc(p))
 endpoints={'schema':'pre-existing-three-endpoint-identities-v1','arm_order':['parent','E3','Adam_C82'],
  'model':'Qwen/Qwen2.5-0.5B','revision':'060db6499f32faf8b98477b0a26969ef7d8b9987',
  'support':{'layer':14,'unit':4234,'layout':'gate-row/up-row/down-column','elements':2688,'dtype':'f32le'},
  'global_budget':{'max_abs_change':0.25,'max_L2_change':2.0,'same_actual_norm_not_claimed':True},
  'endpoints':{'parent':{'bytes':10752,'sha256':sha(original),'parameter_manifest':before['canonical_parameter_manifest_sha256']},
   'E3':{'bytes':10752,'sha256':'7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c','parameter_manifest':'fd74261363cf33328939137dcf93ea45cb6598c2ba4f8992b949f9459abaca09'},
   'Adam_C82':{'bytes':10752,'sha256':sha(adam),'parameter_manifest':candidate['canonical_parameter_manifest_sha256']}},
  'C82_quality_read':False,'new_candidate_editor_training_or_target_calls':0}
 write_new(ROOT/'ENDPOINTS_FROZEN.json',enc(endpoints))
 print(json.dumps({'candidate_sha256':sha(adam),'candidate_manifest':candidate['canonical_parameter_manifest_sha256'],
                   'budget_admitted':budget['admitted'],'identity_files_equal_after_restore':True,'quality_read':False}))

if __name__=='__main__':main()
