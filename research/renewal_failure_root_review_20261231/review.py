"""Independent retained-evidence arithmetic; no target imports or replays."""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip,hashlib,io,json,math,zipfile
from pathlib import Path
import numpy as np
ARCHIVE_SHA='d52794ed7611cefff97bb0180fc57712398345be9a65b8af09a8386e6d0d0afd'
def sha(x):return hashlib.sha256(x).hexdigest()
def key(x):return x['family'],x['pair'],x['mirror']
def good(x,a):return (1 if x['scores'][a]>0 else -1)==x['label']
def close(a,b):assert math.isclose(a,b,rel_tol=2e-12,abs_tol=2e-12),(a,b)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def review(archive,root):
 raw=archive.read_bytes();assert sha(raw)==ARCHIVE_SHA
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  def read(n):return json.loads(z.read(n))
  names=z.namelist();manifest=read('MANIFEST.json')
  assert len(set(names))==len(names)==58 and set(manifest)==set(names)-{'MANIFEST.json','README.txt'}
  for n,m in manifest.items():
   data=z.read(n);assert len(data)==m['bytes'] and sha(data)==m['sha256']
  plan=read('evidence/renewal-posthoc-selection01/PLAN.json');result=read('run/RESULT.json');start=read('run/START.json')
  summary=read('evidence/renewal-posthoc-replay01/MECHANISM_SUMMARY.json')
  assert plan['frozen_before_replay_utc']<start['started_utc']<result['completed_utc']
  assert result==read('evidence/renewal-posthoc-replay01/RESULT.json')
  for name,field in [('evidence/renewal-posthoc-selection01/PLAN.json','plan_sha256'),('run/TRACE.jsonl.gz','trace_sha256')]:assert sha(z.read(name))==result[field]
  for name,field in [('retained_science/RECORDS.jsonl.gz','records_sha256'),('retained_science/RESULT.json','result_sha256'),('frozen_confirmation/PROTOCOL.json','protocol_sha256')]:assert sha(z.read(name))==plan[field]
  sources=dict(plan['scientific_source_hashes'],**plan['source_hashes'])
  for n,digest in sources.items():assert sha(z.read(n))==sha((root/n).read_bytes())==digest
  records=[json.loads(s) for s in gzip.decompress(z.read('retained_science/RECORDS.jsonl.gz')).splitlines()]
  assert len(records)==len({key(r) for r in records})==2560
  selected_raw=z.read('evidence/renewal-posthoc-selection01/SELECTED_RECORDS.jsonl');assert sha(selected_raw)==plan['selected_records_sha256']
  selected=[json.loads(s) for s in selected_raw.splitlines()]
  for chosen,rule in zip(selected,plan['selection_rules'],strict=True):
   eligible=[r for r in records if r['family']==rule['family'] and r['mirror']==1 and good(r,'renewal')==rule['candidate_correct'] and good(r,rule['comparator'])!=rule['candidate_correct'] and (not rule['require_lower_nll_than_base'] or r['prequential_log_loss']['renewal']<r['prequential_log_loss']['base'])]
   assert len(eligible)==rule['eligible'] and min(eligible,key=lambda r:r['pair'])==chosen
  assert [r['pair'] for r in selected]==[16,12,21,1]
  counts=read('evidence/renewal-posthoc-selection01/CONTINGENCIES.json')['families']
  for family,expected in counts.items():
   group=[r for r in records if r['family']==family];assert len(group)==256
   assert expected['correct']=={a:sum(good(r,a) for r in group) for a in ('base','renewal','hcsn_fast')}
   for comp,values in expected['comparisons'].items():
    for label,ca,cb in [('both_correct',True,True),('candidate_only_correct',True,False),('comparator_only_correct',False,True),('both_wrong',False,False)]:assert values[label]==sum(good(r,'renewal')==ca and good(r,comp)==cb for r in group)
    assert values['net_correct']==values['candidate_only_correct']-values['comparator_only_correct']
   for label,ca in [('base_nll_improved_but_terminal_lost',False),('base_nll_improved_and_terminal_repaired',True)]:assert expected[label]==sum(good(r,'renewal')==ca and good(r,'base')!=ca and r['prequential_log_loss']['renewal']<r['prequential_log_loss']['base'] for r in group)
  assert sum(v['comparisons']['base']['net_correct'] for v in counts.values())==-10
  traces=[json.loads(s) for s in gzip.decompress(z.read('run/TRACE.jsonl.gz')).splitlines()]
  assert len(traces)==644;series=defaultdict(list)
  for row in traces:
   series[key(row)].append(row);state=row['complete_log_state']
   b=[[math.exp(x) for x in p] for p in state['base']];r=[math.exp(x) for x in state['renewal']];g=[math.exp(x) for x in state['gate']]
   assert len(b)==12 and all(len(p)==2 for p in b) and len(r)==128 and len(g)==2
   close(math.fsum(math.fsum(p) for p in b),1);close(math.fsum(r),1);close(math.fsum(g),1)
   bs=math.fsum(p[0]-p[1] for p in b);rs=math.fsum(r[i]-r[i+1] for i in range(0,128,2))
   close(bs,row['branch_scores']['base']);close(rs,row['branch_scores']['renewal_branch'])
   close(g[0]*bs,row['weighted_signed_mass']['base']);close(g[1]*rs,row['weighted_signed_mass']['renewal_branch']);close(g[0]*bs+g[1]*rs,row['score'])
   for v,w in zip(g,row['gate'],strict=True):close(v,w)
   for m in range(8):close(math.fsum(r[j*16+m*2+s] for j in range(8) for s in range(2)),row['renewal_clock_posterior'][m])
   for j in range(8):close(math.fsum(r[j*16:(j+1)*16]),row['renewal_reliability_posterior'][j])
   close(math.fsum((17+2*j)/32*math.fsum(r[j*16:(j+1)*16]) for j in range(8)),row['renewal_expected_p'])
   close(math.fsum(2.**-m*r[j*16+m*2+s] for j in range(8) for m in range(8) for s in range(2)),row['renewal_expected_reset_probability'])
   losses=row['cumulative_nll'];close(losses['renewal']-state['gate'][0]+math.log(.5),losses['base']);close(losses['renewal']-state['gate'][1]+math.log(.5),losses['renewal_branch'])
  phase_gains=[]
  for terminal,chosen,mechanism in zip(result['selected_cases'],selected,summary['selected_cases'],strict=True):
   states=series[key(chosen)];assert [s['cursor'] for s in states]==list(range(len(chosen['observations'])+1));last=states[-1]
   assert last['complete_log_state']==terminal['complete_log_state']
   assert last['score']==chosen['scores']['renewal'] and last['branch_scores']['base']==chosen['scores']['base']
   for a in ('base','renewal'):assert last['cumulative_nll'][a]==chosen['prequential_log_loss'][a]
   bcp=dict(schema='hepta.numeric-belief-state.v1',model_id=plan['model_ids']['base'],runtime_id=plan['runtime_ids']['base'],cursor=last['cursor'],log_joint=last['complete_log_state']['base'])
   rcp=dict(schema='hepta.renewal-belief-state.v1',model_id=plan['model_ids']['renewal'],runtime_id=plan['runtime_ids']['renewal'],cursor=last['cursor'],base=bcp,log_renewal=last['complete_log_state']['renewal'],log_gate=last['complete_log_state']['gate'])
   assert sha(json.dumps(bcp,sort_keys=True,allow_nan=False).encode())==chosen['terminal_checkpoint_sha256']['base']
   assert sha(canonical(rcp))==chosen['terminal_checkpoint_sha256']['renewal']
   gains=[]
   for phase in mechanism['phase_nll']:
    l,h=phase['start_cursor'],phase['stop_cursor'];losses={a:states[h]['cumulative_nll'][a]-states[l]['cumulative_nll'][a] for a in ('base','renewal','renewal_branch')}
    assert losses==phase['cumulative_nll_difference'];gain=losses['base']-losses['renewal'];assert gain==phase['gain_vs_base'];gains.append(gain)
   phase_gains.append(dict(family=chosen['family'],pair=chosen['pair'],gains=gains))
  witness=read('evidence/renewal-posthoc-replay01/QUERY_FORECAST_WITNESS.json')
  weights=z.read('frozen_confirmation/renewal.npz');assert sha(weights)==result['candidate_weights_sha256']==witness['weights_sha256']
  with np.load(io.BytesIO(weights),allow_pickle=False) as w:
   rt=[[F(float(x)) for x in row] for row in w['transition']];re=[[F(float(x)) for x in row] for row in w['emission']]
   clock=[F(float(x)) for x in w['clock']];reset=[F(float(x)) for x in w['reset']];base=w['base_npz'].tobytes();rr=w['readout'].copy()
  assert base==z.read('frozen_confirmation/base.npz') and sha(base)==result['original_base_file_preserved_sha256']
  with np.load(io.BytesIO(base),allow_pickle=False) as w:
   bt=[[[F(float(x)) for x in row] for row in t] for t in w['transition']];be=[[[F(float(x)) for x in row] for row in e] for e in w['emission']];br=w['readout'].copy()
  assert np.array_equal(rr[0]-rr[1],np.tile([1,-1],64)) and np.array_equal(br[0]-br[1],np.tile([1,-1],12))
  t=[[F(0)]*152 for _ in range(152)];ep=[F(0)]*152
  for k in range(12):
   for i in range(2):
    ep[2*k+i]=be[k][1][i]
    for j in range(2):t[2*k+i][2*k+j]=bt[k][i][j]
  for i in range(128):t[i+24][24:]=rt[i];ep[i+24]=re[1][i]
  coefficients=[sum((2*ep[i]-1)*t[i][j] for i in range(152)) for j in range(152)]
  expected=[(2*be[k][1][0]-1)*(1-2*bt[k][0][1]) for k in range(12)]+[(2*re[1][u]-1)*(1-clock[u]) for u in range(0,128,2)]
  assert coefficients[::2]==expected==list(map(F,witness['exact_fraction_forecast_coefficients'])) and coefficients[1::2]==[-x for x in expected]
  assert min(expected)==0 and max(expected)==F(1905,2048)
  a,b=(list(map(F,witness[n])) for n in ('strictly_positive_belief_a','strictly_positive_belief_b'))
  assert sum(a)==sum(b)==1 and min(a+b)>0 and a!=b and sum(a[:24])==sum(b[:24])==F(1,2)
  assert [row[24] for row in t]==[row[25] for row in t]
  predicted=[[sum(x*y for x,y in zip(row,belief)) for row in t] for belief in (a,b)]
  assert predicted[0]==predicted[1] and all(sum(x*y for x,y in zip(ep,p))==F(1,2) for p in predicted)
  assert [sum(v if i%2==0 else -v for i,v in enumerate(belief)) for belief in (a,b)]==[F(1,256),-F(1,256)]
  assert all(0<x<1 for x in ep)
  normal=sum(p/r for p,r in zip(reset,clock));stationary=[p/r/normal for p,r in zip(reset,clock)]
  assert [sum(x*y for x,y in zip(row,stationary)) for row in rt]==stationary
  assert normal==F(255,8) and sum(x*y for x,y in zip(stationary,clock))==F(8,255) and sum(x*y for x,y in zip(reset,clock))==F(255,1024)
  assert sum(len(r['observations']) for r in selected)==640
  assert result['actual_direct_calls']==dict(additional_base_forecasts=640,saved_complete_state_frontiers=644,terminal_model_output_calls=4,top_level_renewal_forecasts=640,top_level_renewal_steps=640)
  return dict(schema='hepta.renewal-failure-root-review.v1',status='passed',archive_sha256=ARCHIVE_SHA,source_sha256=sha(Path(__file__).read_bytes()),archive_members_verified=56,pinned_current_sources_verified=len(sources),original_records=2560,fixed_selection_rules_verified=4,complete_state_frontiers_reviewed=644,terminal_checkpoint_bytes_reconstructed=8,phase_nll_gains=phase_gains,exact_static_transition_products=3,exact_coefficient_pullbacks=1,witness_future_law_equal=True,witness_current_query_opposite=True,canonical_history_reachability_claim=False,candidate_adopted=False,new_actor_steps=0,new_actor_forecasts=0,new_native_calls=0,new_scientific_samples=0,parameter_edits=0)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--source-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 result=review(a.archive,a.source_root)
 with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
 print(json.dumps(result,indent=2,sort_keys=True))
