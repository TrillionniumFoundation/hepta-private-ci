"""Read pinned source text and perform integer/Fraction bookkeeping only.
No candidate imports, arrays, numerical model, VJP, FD, codec, or target reads.
Outputs are create-only; this is not a science qualification runner.
"""
from pathlib import Path
from fractions import Fraction as Q
import ast
import hashlib
import json

ROOT=Path(__file__).resolve().parent
CONTEXT=Path('/workspace/scratch/29c21622cfa1/root_published_walsh_context')
PINS={
 425:(785333,'31462d396d057f47814fe888f23b4731c984436b3449a8f718c655a86516e002','a194696fee4a692ea9e92a408e82d79f5b8307a2'),
 427:(795741,'e6657929778668a4d406b1d9bf7fe7d5dff3c11d2937884828ce9feae1a82c50','96918b6537ec8251308bec2578cca77eeae5a943')}
SOURCES=[
 ('S1','vendor_c0/legacy/natural400_readout.py','full', ['StateWords.validate','forward','pullback']),
 ('S2','vendor_c0/legacy/qvi_batch.py','full', ['State.validate','step','Rollout.state','Rollout.features','rollout','feature_cotangents','pullback']),
 ('S3','vendor_c0/legacy/natural400_heads.py','full', ['DIMENSIONS','HEAD_PARAMETERS','make_owner','forward','pullback']),
 ('S4','vendor_c0/legacy/natural400_composed.py','full', ['forward','pullback']),
 ('S5','vendor_c0/legacy/natural400_media.py','full', ['compose','exact_reward']),
 ('S6','research/natural400_walsh_core.py','full', ['Owner','actor','Tree.validate','forward','emit_all','work']),
 ('S7','research/natural400_walsh_adjoint.py','full', ['proposal_pullback']),
 ('S8','research/initial_walsh_field.py','selected regions', ['project_pullback','forward','pullback','work']),
 ('S9','vendor_c0/legacy/natural400_kernel.py','selected regions', ['FrozenInnovationKernel.evaluate','FrozenInnovationKernel.pullback']),
 ('S10','vendor_c0/research/native_weighted_adapter.py','selected regions', ['NativeWeightedAdapter.forward','NativeWeightedAdapter.pullback']),
 ('S11','research/natural400_objective_walsh_native.py','selected regions', ['_evaluate','evaluate_independent_inputs','evaluate_actual','cotangents']),
 ('S12','research/walsh_tree_study.py','selected regions', ['_guard','_bind','count_summary','run']),
 ('S13','research/walsh_tree_parameters.py','full', ['NAMES','PARAMETER_WORDS','admit','flatten_gradient']),
 ('S14','vendor_c0/legacy/hcsn_weighted_adapter.py','selected regions', ['HcsnWeightedAdapter.forward','HcsnWeightedAdapter.pullback']),
 ('S15','vendor_c0/legacy/natural400_input.py','selected regions', ['SHAPES','forward','pullback'])]

def digest(raw): return hashlib.sha256(raw).hexdigest()
def git_blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def info(path):
 raw=path.read_bytes()
 return {'path':str(path),'bytes':len(raw),'sha256':digest(raw)}
def save(name,value):
 data=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 path=ROOT/name
 if path.exists():
  if path.read_bytes()!=data:raise ValueError('Existing metadata output differs: '+name)
  return info(path)
 with path.open('xb') as f:f.write(data)
 return info(path)
def rational(value): return {'n':str(value.numerator),'d':str(value.denominator)}
def literal_assignment(text,name):
 for node in ast.parse(text).body:
  if not isinstance(node,ast.Assign):continue
  for target in node.targets:
   if isinstance(target,ast.Name) and target.id==name:return ast.literal_eval(node.value)
   if isinstance(target,ast.Tuple):
    names=[n.id if isinstance(n,ast.Name) else None for n in target.elts]
    if name in names:return ast.literal_eval(node.value.elts[names.index(name)])
 raise ValueError('No literal assignment: '+name)

packets={};packet_records=[]
for stage,(size,sha,commit) in PINS.items():
 path=CONTEXT/f'STAGE_{stage}_SOURCE.json';raw=path.read_bytes()
 if len(raw)!=size or digest(raw)!=sha:raise ValueError('Packet identity differs')
 p=json.loads(raw)
 if p['source_commit']!=commit:raise ValueError('Commit differs')
 files=p['source_files'];mfraw=files['SOURCE_MANIFEST.json'].encode();mf=json.loads(mfraw)
 if set(mf['files'])!=set(files)-{'SOURCE_MANIFEST.json'}:raise ValueError('Manifest membership')
 for name,expected in mf['files'].items():
  b=files[name].encode()
  if expected!={'bytes':len(b),'sha256':digest(b)}:raise ValueError('Member identity: '+name)
 packets[stage]=p
 packet_records.append(dict(info(path),source_commit=commit,git_prefix=p['git_prefix'],
   source_file_count=len(files),manifest_payload_count=len(mf['files']),
   source_manifest_sha256=digest(mfraw),manifest_all_payload_bytes_verified=True))
old=packets[425]['source_files'];new=packets[427]['source_files']
changes=[]
for name in sorted(set(old)|set(new)):
 if old.get(name)==new.get(name):continue
 changes.append({'path':name,'old':None if name not in old else
  {'bytes':len(old[name].encode()),'sha256':digest(old[name].encode())},
  'new':None if name not in new else {'bytes':len(new[name].encode()),'sha256':digest(new[name].encode())}})
rows=[]
for sid,name,scope,symbols in SOURCES:
 b=new[name].encode()
 rows.append({'id':sid,'member_path':name,'bytes':len(b),'sha256':digest(b),'git_blob_sha1':git_blob(b),
   'same_in_425_and_427':old[name]==new[name], 'read_scope':scope,'relevant_symbols':symbols})
if not all(r['same_in_425_and_427'] for r in rows):raise ValueError('Review baseline modules differ')
changed_python=[r['path'] for r in changes if r['path'].endswith('.py')]
if changed_python!=['research/walsh_tree_inputs.py']:raise ValueError('Python delta membership differs')
source_result={
 'schema':'ndu.readout-observability.source-pins.v1','review_type':'source text and mathematics only',
 'inputs':packet_records,'source_rows':rows,'complete_packet_delta':changes,
 'all_425_427_payloads_hashed_but_not_all_semantically_reviewed':True,
 'related_runtime_sources_unchanged':True,'only_changed_python':changed_python,
 'candidate_imports':0,'model_calls':0,'VJP_calls':0,'FD_calls':0,'codec_calls':0,'target_reads':0,
 'git_mutations':0,'new_qualifications':0,
 'peer_adaptive_abi':{'status':'planned; no frozen implementation was supplied or approved',
   'potentials_shape':[8,8,49],'mix_shape':[8],'extra_parameters':3144,'output_features':16,
   'new_gate_as_reported':'exact F64-word per-cell absolute mass sum <= 1+2^-28; actual mixed features <=1+2^-24',
   'gate_not_independently_executed':True}}
save('SOURCE_PINS.json',source_result)

cells,active,age=(literal_assignment(new['vendor_c0/legacy/qvi_batch.py'],x) for x in ('CELLS','ACTIVE','AGE'))
dims=literal_assignment(new['vendor_c0/legacy/natural400_heads.py'],'DIMENSIONS')
head_words=literal_assignment(new['vendor_c0/legacy/natural400_heads.py'],'HEAD_PARAMETERS')
owner_words=literal_assignment(new['research/walsh_tree_parameters.py'],'PARAMETER_WORDS')
ticks=literal_assignment(new['research/natural400_walsh_core.py'],'TICKS')
mass=active+age+1;ambient=cells*(mass+1);tangent=cells*(mass-1+1)
old_width=2*cells;nodes=1+4+16;edges=nodes-1;n=2;examples=n*nodes;D=sum(dims)
assert (ambient,tangent,old_width,D,head_words,owner_words)==(400,392,16,47808,812736,826119)
assert head_words==D*(old_width+1)
H16=D*16;H24=D*24;delta_H=H24-H16
# Eight scalar linear potentials over all 392 mass entries, then average and mix.
potential_products=8*cells*mass;potential_sumadds=8*(cells*mass-1)
potential_scalings=8;mix_mul=16;mix_add=8;mix_sub=8
extra_B_mul=potential_products+potential_scalings+mix_mul
extra_B_add=potential_sumadds+mix_add
mid_mul=cells*(active+age+1)
mid_add=cells*((active-1)+(age-1)+2)
mid_sub=cells;mid_examples=n*edges
weights=[Q(2*j+1,80) for j in range(40)]+[Q(2*k+1,16) for k in range(8)]+[Q(1)]
assert len(weights)==49 and sum(weights)==25 and min(weights)==Q(1,80)
active_nullchecks=[]
for j in range(38):
 value=weights[j]-2*weights[j+1]+weights[j+2]
 if value!=0:raise ValueError('Nominal first-moment null direction')
 active_nullchecks.append({'j':j,'mass_sum':0,'first_moment':rational(value)})
minor=(Q(2,Q(2,5)) * (2*(weights[0]-weights[1])))**8
assert minor==Q(1,65536)
eps=Q(2,10**14);delta=Q(1,10**9)
counts={
 'schema':'ndu.readout-observability.independent-counts.v1',
 'method':'Literal AST reads plus exact integer/Fraction formulas; no source module imports or numerical arrays.',
 'actual_model_observability_rank_measured':False,'actual_singular_values':None,
 'source_dimensions':{'cells':cells,'active_per_cell':active,'age_per_cell':age,'mass_per_cell':mass,
   'ambient_state':ambient,'normalized_interior_tangent':tangent,'head_output_dimensions':dims,
   'head_total_outputs':D,'original_head_parameter_words':head_words,'original_owner_words':owner_words},
 'fixed_tree':{'batch':n,'nodes':nodes,'edges':edges,'ticks_per_edge':ticks,'row_node_examples':examples,
   'tick_examples_full_tree':n*edges*ticks,'max_online_ticks_per_row':2*ticks,
   'heads_per_row_node':4,'individual_modality_head_examples':4*examples},
 'rank_bounds':{
   'instantaneous16':{'upper':16,'interior_nullity_lower':376},
   'single_depth2_path':{'readout_values':48,'upper':48,'interior_nullity_lower':344},
   'all21_endpoints':{'readout_values':336,'upper':336,'interior_nullity_lower':56},
   'hypothetical_path_all_ticks':{'timepoints':33,'output_values':528,'full_rank_not_implied':True},
   'hypothetical_branch_all_ticks':{'timepoints':321,'output_values':5136,'full_rank_not_implied':True},
   'increased24_all_nodes_upper_by_rows':504,'midpoint24_root_duplicate_upper_by_rows':496},
 'head_arithmetic':{'multiplications_per_row_node_width16':H16,'multiplications_per_row_node_width24':H24,
   'new_head_parameter_words':D*25,'added_head_parameter_words':D*8,
   'full_N2_tree_width16_multiplications':H16*examples,'full_N2_tree_width24_multiplications':H24*examples,
   'difference_multiplications':delta_H*examples,'difference_classical_dot_bias_additions':delta_H*examples},
 'learned8_additional_arithmetic':{
   'per_row_node':{'multiply':extra_B_mul,'add':extra_B_add,'subtract':mix_sub},
   'whole_N2_tree':{'multiply':extra_B_mul*examples,'add':extra_B_add*examples,'subtract':mix_sub*examples},
   'potentials_and_mix_words':potential_products+8,
   'formula_order':'h=sum(V*q)/8; r=(1-lambda)*m+lambda*h; real scalar bookkeeping, not a BLAS operation audit'},
 'trajectory_midpoint_additional_arithmetic':{
   'mass_only_rows':mid_examples,'per_row':{'multiply':mid_mul,'add':mid_add,'subtract':mid_sub},
   'whole_N2_tree':{'multiply':mid_mul*mid_examples,'add':mid_add*mid_examples,'subtract':mid_sub*mid_examples}},
 'arms':{
   'A':{'feature_width':16,'parameter_blocks':20,'owner_words':owner_words,'add_mul':0,'add_add':0,'add_sub':0},
   'B':{'feature_width':16,'parameter_blocks':22,'owner_words':owner_words+3144,
      'add_mul':extra_B_mul*examples,'add_add':extra_B_add*examples,'add_sub':mix_sub*examples},
   'C':{'feature_width':24,'parameter_blocks':22,'owner_words':owner_words+3144+D*8,
      'add_mul':(extra_B_mul+delta_H)*examples,'add_add':(extra_B_add+delta_H)*examples,'add_sub':mix_sub*examples},
   'D':{'feature_width':24,'parameter_blocks':20,'owner_words':owner_words+D*8,
      'add_mul':delta_H*examples+mid_mul*mid_examples,'add_add':delta_H*examples+mid_add*mid_examples,'add_sub':mid_sub*mid_examples}},
 'nominal_real_formula_checks':{
   'not_saved_F64_weight_or_Blas_certificates':True,'weight_sum':rational(sum(weights)),
   'minimum_weight':rational(min(weights)),'selected_16_minor_in_nonorthonormal_tangent_coordinates':rational(minor),
   '38_active_threepoint_nulls':active_nullchecks,
   'conditional_exact_mass_domain':{'epsilon':rational(eps),'delta':rational(delta)},
   'l1_mass_upper':rational(1+delta+96*eps),
   'old_feature_lower':rational(-Q(39,40)-delta/40-Q(1951,40)*eps),
   'old_feature_upper':rational(1+2*delta+48*eps)},
 'scope_exclusions':['No measured runtime or cost tariff','No adaptive implementation qualification',
  'No actual observability Gramian or spectrum','No head/model/codec execution','No claim that rank yields hard quality improvement']}
save('INDEPENDENT_COUNTS.json',counts)

parts=[];adjustments=[]
for i in range(1,4):
 p=ROOT/'preparation'/f'part{i:02}.md';s=p.read_text()
 if '\tfrac' in s:
  adjustments.append({'part':p.name,'change':'Restore one typesetting backslash before tfrac; no formula change'})
  s=s.replace('\tfrac',chr(92)+'tfrac')
 if '[S6,S13]' in s:
  adjustments.append({'part':p.name,'change':'Cost scope reference S13 -> S8; S13 is parameter enumeration'})
  s=s.replace('[S6,S13]','[S6,S8]')
 parts.append(s)
theory=''.join(parts)
if any(ord(c)<32 and c!='\n' for c in theory):raise ValueError('Unexpected control character')
with (ROOT/'THEORY_ZH.md').open('xb') as f:f.write(theory.encode())
with (ROOT/'ASSEMBLY_NOTES.json').open('xb') as f:f.write((json.dumps({'draft_parts_preserved':True,'adjustments':adjustments},ensure_ascii=False,indent=2)+'\n').encode())
main=['THEORY_ZH.md','SOURCE_PINS.json','INDEPENDENT_COUNTS.json','inspect_and_count.py','ASSEMBLY_NOTES.json']
member_rows=[info(ROOT/name) for name in main]
manifest={'schema':'ndu.readout-observability.artifact-manifest.v1','files':member_rows,
 'preparation_parts':[info(ROOT/'preparation'/f'part{i:02}.md') for i in range(1,4)]}
mf=save('ARTIFACT_MANIFEST.json',manifest)
hand={'schema':'ndu.readout-observability.handoff.v1','artifact_root':str(ROOT),'main_files':member_rows,
 'manifest':mf,'read_only_source_review':True,'new_science_runs':0,'model_calls':0,'new_VJP_FD':0,
 'targets_reads':0,'git_ref_changes':0,'adaptive_peer_status':'planned interface only; no frozen package reviewed',
 'conclusions':[
  'Existing instantaneous readout rank16 on ideal interior; learned8 retains upper16.',
  'All21 endpoint features have rank upper336 on392 initial tangent; single realized depth2 path upper48.',
  'Actual QVI call/put functions can expose some moment-null active directions on later boundary.',
  'Mid-time mass trajectory VJP needs explicit four-state-by-time input; endpoint learned8 can use existing terminal carry.',
  'Target sufficiency, input representation, finite-cohort separability and gradient reachability are distinct.',
  'Four bounded designs and exact scalar arithmetic/parameter counts are proposals, not measured science.' ]}
h=save('HANDOFF.json',hand)
print(json.dumps({'handoff':h,'manifest':mf,'main_files':member_rows,
 'source_packets_verified':2,'source_payloads_hashed':88+89,'candidate_imports':0,'new_science_runs':0},ensure_ascii=False))
