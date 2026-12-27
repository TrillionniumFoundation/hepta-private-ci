"""Authorized after-only constraint-identity audit. No head, dot, candidate or solver."""
from pathlib import Path
import json,hashlib,struct,zipfile
from fractions import Fraction as F
S=Path('/tmp/wsp601614-six-root-Q147-single-lp-execution-20261221-v2/work/scientific')
C=Path('/tmp/wsp601614-q147-lp-v2-closeout-20261221')
O=Path('/tmp/wsp601614-q147-lp-originals-recovery-v62/recovered/common/execution/work/wsp601614-q147-same939b-common-20261220-v1')
I=Path('/tmp/wsp601614-q147-lp-byte-inputs-v3/SAVED_SUPPORT.zip')
def pin(d):return {'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
def dy(x):return F(int(x[0],16),1<<x[1])
targets={(66,251):(1,4),(75,117):(3,5),(80,20):(2,1),(90,8):(1,2),(104,116):(2,1),(112,30):(2,1)}
with zipfile.ZipFile(I) as z:
 axis=z.read('data/AXIS.u32le');H=z.read('data/H48_SELECTED.f64le')
pairs=list(struct.iter_unpack('<II',axis))
assert len(pairs)==1569 and len(H)==1569*384
qrows=[]
ix=json.loads((S/'NEW_COMPARISON_ROWS_INDEX.json').read_bytes())
for p in ix['parts']:
 raw=(S/p['name']).read_bytes();assert pin(raw)=={k:p[k] for k in ('bytes','sha256')}
 qrows.extend(json.loads(line) for line in raw.splitlines())
assert len(qrows)==5086
new={}
for i,r in enumerate(qrows):
 k=(r['state'][0],r['state'][2])
 if k in targets:new.setdefault(k,{})[r['opponent']]=(i,r)
def canon(b):
 words=struct.unpack('<48Q',b)
 return struct.pack('<48Q',*(0 if (x&0x7fffffffffffffff)==0 else x for x in words))
wanted={}
for k in targets:
 pos=pairs.index(k);raw=H[pos*384:(pos+1)*384]
 wanted[k]={'position':pos,'raw':raw,'canonical':canon(raw),'aliases':[]}
raw0=(O/'scientific/SHARED_H_OLD.f64le').read_bytes()
raw1=(O/'scientific/SHARED_H_NEW.f64le').read_bytes()
gids=list(struct.unpack('<4448i',(O/'scientific/SHARED_NEW_GROUP_IDS.i32le').read_bytes()))
assert len(raw0)==8202*392 and len(raw1)==4448*392
canon_rows=0
for origin,raw,groups in [(0,raw0,range(8202)),(1,raw1,gids)]:
 for position,gid in enumerate(groups):
  row=raw[position*392:(position+1)*392]
  assert row[-8:]==struct.pack('<Q',0x3ff0000000000000)
  key=canon(row[:384]);canon_rows+=1
  for k,v in wanted.items():
   if key==v['canonical']:
    v['aliases'].append({'origin':origin,'group':gid,'stored_H_position':position,
                         'full48_raw_words_equal':row[:384]==v['raw']})
identities=list(struct.iter_unpack('<5i',(O/'scientific/SHARED_ROW_IDENTITIES.i32le').read_bytes()))
assert len(identities)==13165
selected=[];relations=[]
for k,v in wanted.items():
 aliases={(x['origin'],x['group']) for x in v['aliases']}
 for active,row in enumerate(identities):
  origin,row_id,gid,w,u=row
  if (origin,gid) in aliases and u==targets[k][1] and w in new[k]:
   new_index,new_row=new[k][w]
   relations.append({'target_state':list(k),'old_active_index':active,'old_origin':origin,
    'old_original_row_id':row_id,'old_group':gid,'old_witness':w,'old_competitor':u,
    'new_row_index':new_index,'new_target':new_row['target'],'new_opponent':new_row['opponent'],
    'new_strict':new_row['strict'],'new_rhs_exact':str(dy(new_row['rhs_dyadic']))})
   selected.append(active)
with zipfile.ZipFile(O/'scientific/SHARED_EXACT_CONTRACT.zip') as z:
 contract=json.loads(z.read('CONTRACT.json'));raw=z.read('EXACT_VALUES.rationals')
 old_choices=json.loads(z.read('OLD_GROUP_CHOICES.json'))
 witnesses=json.loads(__import__('gzip').decompress(z.read('NEW_WITNESSES_BEFORE_LP.private.json.gz')))
 selected_old=json.loads(z.read('OLD_SELECTED_TARGET.json'))
 selected_new=json.loads(z.read('NEW_FIXED_TARGET.private.json'))
assert raw[:8]==b'HQ147FR1'
total=struct.unpack_from('<I',raw,8)[0];assert total==38483
at=12;rhs={};wanted_indices=set(selected)
for i in range(total):
 sign,ns,ds=struct.unpack_from('<BII',raw,at);at+=9
 if i in wanted_indices:
  n=int.from_bytes(raw[at:at+ns],'little');d=int.from_bytes(raw[at+ns:at+ns+ds],'little')
  assert sign in (0,1) and d>0;rhs[i]=F(-n if sign else n,d)
 at+=ns+ds
assert at==len(raw)
contradictions=[]
for r in relations:
 a=rhs[r['old_active_index']];b=F(r['new_rhs_exact']);summed=a+b
 r.update(old_rhs_exact=str(a),opposite_row_rhs_sum_exact=str(summed),
   direct_contradiction=bool(summed>0 or(summed==0 and r['new_strict'])),
   premise='old A and new -A agree as exact real coefficients; only +/-zero canonicalized')
 if r['old_origin']==0:r['old_choice']=old_choices[r['old_group']]
 else:r['old_choice']=next(x for x in witnesses if x['group_index']==r['old_group'])
 if r['direct_contradiction']:contradictions.append(r)
result={'scope':'six fixed new labels versus exact opposite existing original46686 active rows only',
 'same_parent_or_world_assumed_without_provenance':False,
 'cross_platform_hidden_approximate_equality_used':False,'bias_is_exact_one':True,
 'identity_rule':'all48 literal F64 words, canonicalizing signed zeros only; exact real row identity',
 'six_targets':[{'ordinal':k[0],'state':k[1],'E6_action':targets[k][0],'target_action':targets[k][1],
  'selected_position':v['position'],'H48_pin':pin(v['raw']),'matching_old_H_groups':v['aliases']}
  for k,v in wanted.items()],
 'old_active_rows':13165,'opposite_row_pairs':relations,'direct_contradictions':contradictions,
 'no_direct_match_is_not_global_feasibility':True,
 'numeric_work':{'H49_byte_rows_examined':canon_rows,'exact_target_H_key_count':6,
  'rational_headers_skipped_or_read':total,'selected_RHS_Fractions_decoded':len(rhs),
  'exact_RHS_sums':len(relations),'new_dot_or_head_or_forward_or_solver':0},
 'source_pins':{n:pin((O/'scientific'/n).read_bytes()) for n in
  ['SHARED_H_OLD.f64le','SHARED_H_NEW.f64le','SHARED_NEW_GROUP_IDS.i32le',
   'SHARED_ROW_IDENTITIES.i32le','SHARED_EXACT_CONTRACT.zip']},
 'producer_source':pin((O/'source/compile_same_q147_rows.py').read_bytes()),
 'existing_gate_semantics':{
  'R4_radius_and_fixed_B_trust':'domain; not substitute for runtime or action/value validation',
  'old_19943':'a fixed chosen-safe witness beats unsafe actions with original positive margin',
  'old_extra16':'fixed prior selected target/path comparisons',
  'new10322':'ordinary safe witness beats unsafe actions; five forced keys beat every other legal action',
  'new_tie_rule':'positive original margin 2^-20 if competitor index < witness, otherwise weak',
  'numeric_RN_reserves_and_guard':'used in historical proposal, excluded from current original46686 posterior',
  'fixed_terminal_constants':'17116 comparisons, inherited only with all non-Q unchanged',
  'removing_behaviour_rows_to_make_new_labels_work_is_contract_change':True}}
p=C/'SIX_TARGETS_OLD46686_DIRECT_CONSTRAINT_AUDIT.json'
with p.open('x') as f:f.write(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps({'path':str(p),**pin(p.read_bytes()),'six_targets':result['six_targets'],
 'opposite_pairs':len(relations),'contradictions':len(contradictions),'numeric_work':result['numeric_work']}))

