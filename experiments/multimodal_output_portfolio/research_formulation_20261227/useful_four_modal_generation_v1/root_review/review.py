"""Independent saved-data algebra and complete design-byte review, no science."""
from pathlib import Path
from fractions import Fraction as F
import ast
import hashlib
import json

B=Path(__file__).resolve().parent.parent
P=B/'ndu_four_modal_useful_generation_design_v1'
O=Path(__file__).resolve().parent

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def ratio(x):return F(int(x['numerator']),int(x['denominator']))
def pack(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def path(x):return tuple(tuple(e) for e in x)

def main():
 h=json.loads((P/'HANDOFF.json').read_bytes());mf=json.loads((P/'MANIFEST.json').read_bytes())
 assert pin((P/'MANIFEST.json').read_bytes())==h['manifest']
 raw=(P/'SOURCE_PACKET.json').read_bytes();assert pin(raw)=={k:h['packet'][k] for k in ['bytes','sha256']}
 packet=json.loads(raw);assert len(packet['files'])==12
 for name,text in packet['files'].items():assert (P/name).read_bytes()==text.encode()
 for row in mf['files']:
  raw=(P/row['name']).read_bytes();assert pin(raw)=={k:row[k] for k in ['bytes','sha256']}
  if row['name'].endswith('.py'):ast.parse(raw,filename=row['name'])
 sourcepins=json.loads((P/'SOURCE_PINS.json').read_bytes())['pins']
 for row in sourcepins:assert pin(Path(row['path']).read_bytes())=={k:row[k] for k in ['bytes','sha256']}
 raw=(B/'root_missing_text_actual_v2/originals/RESULT.original.json').read_bytes()
 assert pin(raw)=={'bytes':290444,'sha256':'001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'}
 actual=json.loads(raw);assert actual['passed'] is True
 old=json.loads((B/'repo_audit_actor72_g_readonly_v1/full_readback_originals/SAVED_PAYOFF_WORDS.json').read_bytes())
 gains=json.loads((P/'ACTUAL_MONOTONIC_GAIN_PREMISES.json').read_bytes())
 ceiling=json.loads((P/'ACTUAL_PERFECT_TERMINAL_CEILING.json').read_bytes())
 assert gains['passed'] is True and ceiling['passed'] is True
 scored={path(row['key']):row['value'] for row in actual['hard_scores']['shared_dynamic']}
 original=[{path(v['path']):ratio(v['external_net_reward']) for v in row['terminals']} for row in old['rows']]
 seen=set();deltas=[]
 for row in gains['rows']:
  i,p=row['row'],path(row['path']);assert (i,p) not in seen;seen.add((i,p))
  current=scored[p][i];fee=ratio(current['fees']['external_total_fee']);q=[ratio(x) for x in current['quality']['per_modality']]
  g=sum(q,F())/8+min(q)/2;before=original[i][p]+fee;delta=g-before
  assert g==ratio(current['gross_quality'])==ratio(row['new_exact_gross']) and 0<=before<g<=1
  assert delta==ratio(row['exact_gross_gain']) and before==ratio(row['old_gross_recovered_from_original_net_and_unchanged_fee'])
  assert F(float(g))-F(float(before))==ratio(row['rounded_gross_word_gain'])>0
  deltas.append(delta)
 assert len(seen)==42 and min(deltas)==F(96509239,466099200)==ratio(gains['minimum_exact_gross_gain'])
 base=actual['actual_objectives']['base_dynamic'];new=actual['actual_objectives']['shared_dynamic']
 assert base['whole_box_diagnostics']==new['whole_box_diagnostics']
 for name in gains['unchanged_fee_fields']:assert base[name]==new[name]
 gate_count=0
 for block in base['whole_box_diagnostics']:
  for i,row in enumerate(block['value']):
   found=[r for r in gains['whole_box_gates'] if r['node_action']==block['key'] and r['row']==i]
   assert len(found)==1;r=found[0]
   p=ratio(row['normalized_min_mass']);dx=ratio(row['delta_x']);amp=ratio(r['A_saved_word_recovered'])
   assert p==ratio(r['normalized_min_mass']) and dx==ratio(r['delta_x'])
   assert 0<p<=F(1,2) and dx!=0 and F(1,10)<=amp<=F(1,4)
   assert p*dx*dx==ratio(row['left'])
   assert 2*amp*F(27,20)==ratio(row['right'])
   assert p*dx*dx-2*amp*F(27,20)==ratio(r['exact_positive_derivative_gate_margin'])==ratio(row['strictly_positive_margin'])>0
   gate_count+=1
 assert gate_count==20
 ce,cr=F(new['emit_fee_f64']),F(new['refine_fee_f64']);lo,hi=F(-7,20),F(1)
 assert ce-F(9,2000)==F(19,36028797018963968000)
 assert cr-F(18,2000)==F(19,18014398509481984000)
 inv=gains['normalized_real_law_invariant_interval']
 emit=(-ce,1-ce);refine=(lo/F(21,20)-cr,hi/F(21,20)-cr)
 assert list(map(ratio,inv['emit_bounds']))==list(emit)
 assert list(map(ratio,inv['refine_bounds_from_monotonicity_and_rho_min']))==list(refine)
 assert lo<min(*emit,*refine)<=max(*emit,*refine)<hi
 assert F(21,20)*F(15,16)+F(1,50)*F(15,16)**3==F(8199,8192)>1-ce
 assert F(15,16)-F(18,2000)+F(9,2000)-F(1,2000)==F(373,400)
 static=actual['actual_objectives']['shared_static'];stop_margins=[]
 for i,row in enumerate(ceiling['rows']):
  q=actual['hard_scores']['shared_static'][0]['value'][i];g=ratio(q['gross_quality'])
  d=F(new['base_setup_copy_fee'][i])-F(static['base_setup_copy_fee'][i]);threshold=F(15,16)-cr+ce-d
  assert d==F(576460752303423,1152921504606846976)>0
  assert g==ratio(row['static_gross_exact']) and g-threshold==ratio(row['saved_exact_gross_above_cubic_threshold'])>d
  assert threshold==ratio(row['saved_component_real_contract']['cubic_static_gross_threshold'])
  assert d+(g-ce-(F(15,16)-cr))/8==ratio(row['saved_floor_real_law_dynamic_loss_lower_bound'])
  stop_margins.append(pack(g-threshold))
 # These are exact algebraic premises, not a new C0 or floating graph run.
 result={'schema':'ndu.root-useful-generation-design-review.v1','passed':True,
  'source_packet':h['packet'],'complete_packet_members':12,'bound_external_source_files':len(sourcepins),
  'actual_RESULT':pin((B/'root_missing_text_actual_v2/originals/RESULT.original.json').read_bytes()),
  'strict_terminal_gains':42,'minimum_terminal_gain':pack(min(deltas)),'distinct_strict_monotone_box_checks':20,
  'matching_old_new_diagnostic_rows':40,'normalized_real_invariant_box':[pack(lo),pack(hi)],
  'perfect_terminal_nominal_static_threshold':pack(F(373,400)),
  'actual_saved_component_stop_margins':stop_margins,
  'theoretical_review':'Strictly positive child derivatives on the common invariant box propagate all hard terminal improvements to root under the fixed normalized real-law contract. The perfect-terminal upper bound makes immediate emission optimal for both current rows under that same contract.',
  'new_model_native_codec_target_or_transcendental_calls':0,'exact_saved_logword_mass_enclosure':False,
  'global_IEEE_graph_bound_claimed':False,'new_real_root_quantitative_margin_claimed':False,
  'new_independent_original_payload_validation_by_this_script':False}
 (O/'ROOT_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'passed':True,'members':12,'source_pins':len(sourcepins),'terminal_gains':42,'box_gates':gate_count,'new_scientific_calls':0}))

if __name__=='__main__':main()
