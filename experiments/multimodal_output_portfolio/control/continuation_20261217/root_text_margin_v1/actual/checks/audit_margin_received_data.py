"""Pure existing-data checks; no model, solver, compiler or archived-code execution."""
import hashlib,json,struct,math
from pathlib import Path
from fractions import Fraction as F
P=Path('/tmp/hepta_ndu_722d298732ac')
I=json.loads((P/'MARGIN_RECEIVED_INPUT.json').read_text())
V=json.loads(next(r['body'] for r in I['primary'] if r['name']=='margin_verification.json'))
M=json.loads(next(r['body'] for r in I['primary'] if r['name']=='margin_ARTIFACT_MANIFEST.json'))['files']
C=[]
def ck(n,x):
 C.append({'check':n,'passed':bool(x)})
 if not x:raise ValueError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def rat(x):return F(int(x[0]),int(x[1]))
def val(s):
 x=struct.unpack('>d',bytes.fromhex(s))[0];ck('finite_f64:'+s,math.isfinite(x));return x
O=P/'margin_received_originals';O.mkdir(exist_ok=True)
seen={};proposals={};texts={}
prefix='/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-root-margin-20261218-v1/run_01/'
for f in I['files']:
 ck('root_path',f['path'].startswith(prefix))
 n=f['path'][len(prefix):];b=f['text'].encode()
 ck('safe_path:'+n,'..' not in n.split('/') and not n.startswith('/'))
 ck('H_bytes:'+n,len(b)==f['size'] and sha(b)==f['sha256'] and f['eof'])
 ck('manifest:'+n,len(b)==M[n]['bytes'] and sha(b)==M[n]['sha256'])
 if n in seen:ck('same_repeat:'+n,seen[n]==b)
 seen[n]=b;q=O/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
 if n.endswith('/proposal.json'):proposals[n]=json.loads(b)
 if n.endswith('/text.txt'):texts[n]=b.decode()
ck('49_originals',len(seen)==49);ck('16_proposals',len(proposals)==16);ck('32_texts',len(texts)==32)
targets=['carry bowl','pick up teapot','pick up plate','get plate','stir frying pan contents','walk into the kitchen','enter kitchen','open fridge']
ids=['P06_02','P09_01','P14_03','P08_25','P15_11','P16_02','P12_05','P22_105']
cost=[]
for n,p in sorted(proposals.items()):
 r=p['root_text_repair']
 ck('fixed_method:'+n,(r['driver'],r['dtype'],r['rcond'],r['gamma'],r['combined_edit_radius'],r['equality_target_logit'])==('gelsd','torch.float64','1/1099511627776','1/256','8','1/128'))
 for k in ['applied','after_certified','all_parameters_in_box','all_slots_full_row_rank','all_solutions_finite','radius_passed_exact_f32','nontext_parameters_unchanged','unchanged_tail_exact']:
  ck('reported_'+k+':'+n,r[k] is True)
 ck('reported_exact_radius:'+n,0<=int(r['edit_squared_integer_units_2pow_minus298'])<=int(r['radius_squared_integer_bound'])==64*(1<<298))
 ck('reported_109225_words:'+n,r['edited_words_compared']==109225)
 ck('8_probes:'+n,len(r['before'])==len(r['after'])==8)
 for j,(a,b,t) in enumerate(zip(r['before'],r['after'],targets)):
  raw=bytes.fromhex(b['payload_hex'])
  ck('actual_target:'+n+str(j),raw==t.encode() and sha(raw)==b['payload_sha256']==b['target_sha256'])
  ck('reported_probe:'+n+str(j),b['target_equal'] and b['finite_entire_head'] and b['margin_at_least_1_over_256'])
  ck('reported_margin_integer:'+n+str(j),int(b['minimum_margin_integer_units_2pow_minus149'])>=1<<141)
  ck('fixed_probe_context:'+n+str(j),a['root_h_f32_sha256']==b['root_h_f32_sha256'] and a['video_id']==b['video_id']==ids[j])
 ck('25_solves:'+n,r['lstsq_calls']==r['slots']==len(r['solver_slots'])==25)
 for j,s in enumerate(r['solver_slots']):
  active=[i for i,t in enumerate(targets) if len(t.encode())>=j]
  ck('slot_report:'+n+str(j),s['position']==j and s['active_roots']==active and s['rank']==len(active)==len(s['singular_values_f64_bits']) and s['full_row_rank'] and s['finite_solution'])
  ck('reported_residual:'+n+str(j),val(s['max_abs_equality_residual_f64_bits'])>=0)
 cost.append({'proposal':n,'cpu_seconds_subset':val(r['total_repair_cpu_seconds_f64_bits']),'wall_seconds_subset':val(r['total_repair_wall_seconds_f64_bits'])})
ck('400_solves',V['proposal_lstsq_calls']==400);ck('16_applied',V['proposal_repairs_applied']==16 and V['proposal_repairs_rejected']==0)
chain={a:V['initial_checkpoint']['sha256'] for a in V['final_checkpoints']};decisions=[]
for r in V['rounds']:
 n='calculation/'+r['arm']+'/round_%02d/decision.json'%r['round'];b=(json.dumps(r,sort_keys=True,separators=(',',':'))+'\n').encode()
 ck('reconstructed_original:'+n,len(b)==M[n]['bytes'] and sha(b)==M[n]['sha256'])
 q=O/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
 g=r['gate'];c=r['content_gate'];gains=list(map(rat,c['quality_gain']))
 ck('reported_CE_math:'+n,rat(g['new_minus_old_quantized_ce_lower'])-rat(g['required_unquantized_margin'])==rat(g['unquantized_ce_gain_lower']))
 ck('reported_CE_gate:'+n,rat(g['required_unquantized_margin'])==F(1,1<<32) and g['strictly_accepted']==(rat(g['unquantized_ce_gain_lower'])>0))
 ck('reported_quality_differences:'+n,all(rat(a)-rat(b)==d for a,b,d in zip(c['quality_after'],c['quality_before'],gains)))
 ck('reported_content_gate:'+n,c['all_modalities_strictly_improved']==all(x>0 for x in gains) and c['all_candidate_paths_complete']==(c['candidate_incomplete_path_count']==0) and c['content_gate_passed']==(all(x>0 for x in gains) and c['candidate_incomplete_path_count']==0))
 ck('original_decision_rule:'+n,r['ndu_and_content_passed']==(g['strictly_accepted'] and c['content_gate_passed']) and r['committed']==(r['ungated_control'] or r['ndu_and_content_passed']))
 ck('checkpoint_before:'+n,r['old_checkpoint_sha256']==chain[r['arm']])
 ck('proposal_identity:'+n,proposals[n.replace('decision.json','proposal.json')]['candidate_checkpoint_sha256']==r['proposed_checkpoint_sha256'])
 expected=r['proposed_checkpoint_sha256'] if r['committed'] else r['old_checkpoint_sha256']
 ck('retained:'+n,expected==r['retained_checkpoint_sha256']);chain[r['arm']]=expected
 decisions.append({'path':n,'origin':'H-read and report reconstruction' if n in seen else 'report reconstruction matched original manifest','arm':r['arm'],'round':r['round'],'commit':r['committed'],'CE':g['strictly_accepted'],'content':c['content_gate_passed'],'quality_gain':c['quality_gain']})
for a,f in V['final_checkpoints'].items():ck('final:'+a,chain[a]==f['sha256'])
ck('16_rounds',len(decisions)==16)
R={'schema':'hepta.margin-received-originals.root-data-checks.v1','passed':True,'checks_count':len(C),'checks':C,'H_originals':len(seen),'H_proposals':16,'H_texts':32,'manifest_matched_decisions':16,'scientific_execution':False,'full_490_reception':False,'raw_logits_or_unsaved_soft_checkpoint_replay':False,'scientific_interval_recomputed':False,'reported_repair_cost_subsets':cost,'decisions':decisions,'text_payloads':texts}
(P/'MARGIN_RECEIVED_ROOT_CHECKS.json').write_text(json.dumps(R,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in R.items() if k not in ['checks','reported_repair_cost_subsets','decisions','text_payloads']}))

