"""Check saved originals only; no model or reference recurrence replay."""
import hashlib,json
from collections import Counter
from fractions import Fraction
from pathlib import Path
P=Path('/tmp/a053-markov-box-qualification-v1'); A=Path('/tmp/a053-markov-box-first-v1')
W=Path('/workspace/scratch/a05362eb1284/markov_box_recovery_v1'); Q=65536; M=1<<30
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def js(p):return json.loads(p.read_bytes())
C=Counter()
def need(cat,ok):
 assert ok,cat
 C[cat]+=1
plan=js(P/'RUN_PLAN_V1.json'); r=js(A/'RESULT.json'); f=js(A/'FINAL_EVENT.json')
c=js(A/'child/RESULT.json'); cf=js(A/'child/FINAL_EVENT.json')
need('controller terminal',r['success_before_final_store'] and f['success'] and r['child_exit_code']==0 and r['launches']==1 and r['retry']==0 and not r['timed_out'] and r['failure']is None)
o=r['owned_cleanup'];need('owned lifecycle',o['normal_stage_may_succeed'] and o['group_empty'] and o['direct_child_reaped'] and not o['signals'] and not o['errors'] and not r['remaining_child_witness'])
need('controller final binding',f['result_pin']==pin((A/'RESULT.json').read_bytes()))
need('child final binding',cf['result_pin']==pin((A/'child/RESULT.json').read_bytes()) and cf['success'])
need('fixed counts',c['counts']==plan['expected_counts'])
need('source guard sets',r['input_pins_before']==r['input_pins_after']==c['input_pins_before']==c['input_pins_after']==plan['inputs'])
for n,e in r['child_original_outputs'].items():need('original output identity',pin((A/n).read_bytes())==e)
for n,e in plan['inputs'].items():need('current source identity',pin((P/n).read_bytes())==e)
fixed=list(map(json.loads,(P/'EXPANDED_BOX_INPUTS_V1.jsonl').read_bytes().splitlines()))
rows=list(map(json.loads,(A/'child/TRANSITIONS.original.jsonl').read_bytes().splitlines()))
need('complete original rows',len(rows)==len(fixed)==116)
decisions=Counter();cases=Counter();nt=0;ns=0
for row,e in zip(rows,fixed):
 need('fixed row input',{k:row[k]for k in e}==e)
 L,U=row['bounds'];b=row['box'];d=row['decision']
 need('Q30 endpoints',0<=L<=U<=M)
 enc=b'MIB1'+b''.join(x.to_bytes(4,'little')for x in b+[row['cursor'],L,U])
 need('independent MIB1 layout',bytes.fromhex(row['codec_hex'])==enc and len(enc)==32)
 ed=1 if L>=M//2+1 else (-1 if U<=M//2 else 0)
 need('decision tie and fallback',d==ed and row['choices']==([-1,1]if d==0 else[d,d]))
 lo,hi=[Fraction(*x)for x in row['interval_reference']['posterior']]
 need('stored interval outward rounding',L==(lo.numerator*M)//lo.denominator and U==-((-hi.numerator*M)//hi.denominator))
 need('interval enclosure',Fraction(L,M)<=lo<=hi<=Fraction(U,M))
 if b[0]<Q//2<b[1]:
  ns+=1;need('strict-cross saved fallback',d==0 and Fraction(U-L,M)>=Fraction(b[1]-b[0],Q))
 for t in row['truths']:
  p,h,q=Fraction(*t['p']),Fraction(*t['h']),Fraction(*t['posterior'])
  w0,w1=map(lambda x:Fraction(*x),t['joint_weights'])
  need('saved joint-weight normalization',w0>=0 and w1>=0 and w0+w1>0 and q==w0/(w0+w1))
  need('true parameter in declared box',Fraction(b[0],Q)<=p<=Fraction(b[1],Q) and Fraction(b[2],Q)<=h<=Fraction(b[3],Q))
  need('true posterior enclosed',Fraction(L,M)<=q<=Fraction(U,M))
  for baseline,a,key in zip([-1,1],row['choices'],['risk_delta_minus','risk_delta_plus']):
   ra=(q if a==-1 else 1-q);rb=(q if baseline==-1 else 1-q)
   need('saved same-information risk exact',Fraction(*t[key])==ra-rb<=0)
  nt+=1
 decisions[str(d)]+=1;cases[row['interval_reference']['product_case']]+=1
need('truth count',nt==228)
need('all nine product cases',dict(cases)==c['metrics']['product_case_counts'] and len(cases)==9 and min(cases.values())>0)
ctrl=js(A/'child/CONTROLS.original.json')
for x in ctrl['ratios']:need('saved ratio boundary',x['actual']==x['expected'])
need('saved rejection count',len(ctrl['rejections'])==52 and len({x['id']for x in ctrl['rejections']})==52)
fw=ctrl['format_only_witness'];need('format is not history',fw['format_accepted'] and fw['outside_loaded_interval'] and fw['candidate_steps_from_invalid_restore']==0)
need('resource readback',c['resources']=={'affinity':[r['chosen_cpu']],'as':[536870912,536870912],'cpu':[30,35],'fsize':[16777216,16777216]})
need('finite scope',c['V1_algorithm_calls']==0 and c['model_calls']==0 and c['native_calls']==0 and not c['parameter_coverage_calibrated'] and not c['ordinary_owner_connected'])
out={'schema':'a053.box.root-saved-output-reconciliation.v1','checks_by_category':dict(C),'passed':sum(C.values()),'failed':0,'rows':len(rows),'truth_rows':nt,'decisions':dict(decisions),'strict_cross_rows_inspected':ns,'product_cases':dict(cases),'controller_after_result_seconds':f['after_result_seconds'],'child_after_result_seconds':cf['after_result_seconds'],'transition_pin':pin((A/'child/TRANSITIONS.original.jsonl').read_bytes()),'candidate_calls':0,'reference_algorithm_calls':0,'recurrence_replays':0,'new_observations':0,'scope':'independent layout, saved rational arithmetic, identity and runtime result reconciliation; not a new algorithm execution or calibration qualification'}
target=W/'ROOT_BOX_ACTUAL_RECONCILIATION_V1.json'
with target.open('x')as stream:stream.write(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({'path':str(target),'pin':pin(target.read_bytes()),**out}))
