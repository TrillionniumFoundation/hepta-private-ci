"""Exact saved-data premises for the finite gain theorem; no candidate imports."""
from pathlib import Path
from fractions import Fraction as F
import ast
import hashlib
import json

B=Path(__file__).resolve().parents[1];O=Path(__file__).resolve().parent

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path,sha=None):
 raw=path.read_bytes()
 if sha is not None:assert hashlib.sha256(raw).hexdigest()==sha
 return json.loads(raw),pin(raw)
def rational(x):return F(int(x['numerator']),int(x['denominator']))
def pack(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def key(x):return tuple(tuple(y) for y in x)

actual,actualpin=read(B/'root_missing_text_actual_v2/originals/RESULT.original.json',
 '001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1')
old,oldpin=read(B/'repo_audit_actor72_g_readonly_v1/full_readback_originals/SAVED_PAYOFF_WORDS.json',
 '5b4bdbf75125c53177e116f3e1a9ce8be07bd42d63b43354ced9ad970a77506b')
assert actual['passed'] and old['original_G_status']=='FAILED'
raw=(B/'ndu_missing_text_hard_head_profile_v2/source/legacy/vendor/ndu_weighted_driver.py').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd'
tree=ast.parse(raw);limits=None
for n in tree.body:
 if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='COEFFICIENT_LIMITS' for t in n.targets):
  limits=ast.literal_eval(n.value)
assert limits is not None and len(limits)==3
assert F(limits[0][0])>=F(1,20) and F(limits[0][1])==F(1,8)
assert F(limits[1][0])>=F(1,50) and F(limits[1][1])==F(1,16)
assert F(limits[2][0])>=F(1,10) and F(limits[2][1])==F(1,4)
lo,hi=F(-7,20),F(1);rhslo=lo-F(1,4);slope=1+F(1,8)+3*F(1,16)
assert rhslo==F(-3,5) and -(1+F(1,20))<rhslo and 1+F(1,20)>hi
assert slope==F(21,16)
original=[{key(r['path']):rational(r['external_net_reward']) for r in row['terminals']} for row in old['rows']]
rows=[]
for block in actual['hard_scores']['shared_dynamic']:
 p=key(block['key'])
 for i,new in enumerate(block['value']):
  fee=rational(new['fees']['external_total_fee']);before=original[i][p]+fee
  after=rational(new['gross_quality']);delta=after-before
  word_delta=F(float(after))-F(float(before))
  assert F(0)<=before<after<=1 and delta>F(1,5) and word_delta>F(1,5)
  rows.append({'row':i,'path':[list(e) for e in p],'exact_delta':pack(delta),'rounded_word_delta':pack(word_delta)})
assert len(rows)==42 and max(len(r['path']) for r in rows)==2
base=actual['actual_objectives']['base_dynamic'];new=actual['actual_objectives']['shared_dynamic']
assert base['whole_box_diagnostics']==new['whole_box_diagnostics']
for name in ('base_setup_copy_fee','extra_root_fee','emit_fee_f64','refine_fee_f64','row_fixed_fee'):
 assert base[name]==new[name]
gates=0
for block in base['whole_box_diagnostics']:
 for r in block['value']:
  p=rational(r['normalized_min_mass']);dx=rational(r['delta_x']);left=rational(r['left']);right=rational(r['right'])
  assert tuple(map(rational,r['common_box_exact']))==(lo,hi)
  assert left==p*dx*dx and left>right and left-right==rational(r['strictly_positive_margin'])
  assert F(1,10)<=right/(2*(hi-lo))<=F(1,4)
  gates+=1
assert gates==20
delta=min(rational(r['exact_delta']) for r in rows);mu=1/slope
bound=delta*mu**2;wordbound=F(1,5)*mu**2
assert delta==F(96509239,466099200) and bound==F(96509239,802928700)
assert wordbound==F(256,2205)>F(1,2**24)
ce,cr=F(new['emit_fee_f64']),F(new['refine_fee_f64'])
emit=(-ce,1-ce);refine=(lo/F(21,20)-cr,hi/F(21,20)-cr)
assert lo<min(*emit,*refine) and max(*emit,*refine)<hi
out={'schema':'ndu.quantitative-finite-generation-gain.saved-premises.v1','passed':True,
 'actual_result':actualpin,'old_payoff':oldpin,'driver_source':pin(raw),'all_exact_terminal_gains':42,
 'strict_whole_box_M2_gates':20,'maximum_continuation_depth':2,'driver_root_absolute_bound':pack(F(1)),
 'driver_slope_upper':pack(slope),'gain_retention_each_continuation':pack(mu),
 'minimum_exact_terminal_gain':pack(delta),'exact_quality_real_root_gain_lower':pack(bound),
 'rounded_input_real_root_gain_strict_lower':pack(wordbound),'same_fees_verified':True,
 'normalized_real_action_law_common_box_verified':True,'raw_saved_logword_mass_enclosure':False,
 'full_IEEE_graph_error_bound':False,'new_model_native_codec_target_exp_log_tanh_calls':0,
 'candidate_imports':0,'rows':rows}
(O/'ACTUAL_PREMISES.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='rows'}))
