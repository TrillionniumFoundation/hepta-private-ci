"""Exact postprocessing of a collected execution; never imports the solver."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,time,resource
ROOT=Path(__file__).resolve().parent
COL=ROOT/'collected_v1'
EXPECTED={'delay0_grid80':(0,80,20,True),'delay3_grid80':(3,80,50,True),'delay0_grid8_short':(0,8,2,False)}
TARGET=(F(1050881,16810000),F(0));REF=(F(1,16),F(-1,16400))
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def rat(x):
 v=F(int(x[0]),int(x[1]));assert [str(v.numerator),str(v.denominator)]==x;return v
def wire(x):return [str(x.numerator),str(x.denominator)]
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def physical(z):
 a,b=z;c=(a+b)/8;return a+c*c/4,b+a*c/8
def row(i,z):
 a,b=z;return a+(a+b)**2/256 if i==0 else b+a*(a+b)/64
def nearest_even(x,bits):
 k,r=divmod(x.numerator*(1<<bits),x.denominator)
 if 2*r>x.denominator or (2*r==x.denominator and k%2):k+=1
 return F(k,1<<bits)
def main():
 start,cpu=time.monotonic(),time.process_time()
 report=dict(schema='hepta.async-cells.postrun-audit.v1',status='started',scientific_reruns=0,solver_imports=0,real_model_forwards=0,stored_history_states_checked=0,stored_events_checked=0,new_postprocessing_physical_F_evaluations=0,new_postprocessing_scalar_row_evaluations=0,canonical_query_reply_pairs_reconstructed=0,source_files_checked=0,runs={})
 series=[];out=ROOT/'postrun_v1';out.mkdir(exist_ok=False)
 try:
  for item in json.loads((ROOT/'COLLECTED_LOCAL_IDENTITIES_V1.json').read_bytes())['files']:
   assert identity((COL/item['local_name']).read_bytes())=={k:item[k]for k in ('bytes','sha256')}
  raw=(COL/'result/ASYNC_RESULTS.json').read_bytes()
  assert hashlib.sha256(raw).hexdigest()=='3bd0517ef3ec942eb46d37336852e60beb211749cb193beddd5501b10b6b1386'
  data=json.loads(raw);bundle=json.loads((COL/'result/BUNDLE_EXECUTION.json').read_bytes())
  freeze_raw=(ROOT/'SOURCE_FREEZE.json').read_bytes();freeze=json.loads(freeze_raw);fid=hashlib.sha256(freeze_raw).hexdigest()
  assert data['status']=='passed' and data['attempted']==data['passed']==8 and not data['errors']
  assert data['freeze_sha256']==bundle['source_freeze_sha256']==fid
  assert data['source_unchanged'] and bundle['source_unchanged']
  assert data['source_before']==data['source_after']==freeze['files']
  wanted=dict(freeze['files']);wanted['SOURCE_FREEZE.json']=identity(freeze_raw)
  assert bundle['source_before']==bundle['source_after']==wanted
  for name,pin in wanted.items():
   assert identity((ROOT/name).read_bytes())==pin;report['source_files_checked']+=1
  assert bundle['science_completed'] and bundle['child_exit_code']==0 and bundle['child_terminal_received']
  assert not bundle['terminal_unknown'] and not bundle.get('wall_budget_exhausted',False) and not bundle['errors']
  assert bundle['process_start_attempted']==bundle['process_started']==1
  assert not bundle['scientific_retry_performed'] and bundle['cleanup_kill_sent']==0
  assert set(data['async_runs'])==set(EXPECTED)
  for label,(tau,bits,n,success) in EXPECTED.items():
   run=data['async_runs'][label];hist=[tuple(map(rat,z))for z in run['history']];trace=run['trace']
   eps=F(1,1<<(bits+1));q=F(1,64);floor=eps/(1-q)
   assert len(hist)==n+1 and len(trace)==n and hist[0]==(0,0)
   assert run['input']==dict(tau=tau,bits=bits,tolerance=wire(F(1,10**18)))
   assert run['target_met'] is success and rat(run['contract']['epsilon'])==eps
   context=canon(run['context_payload']);assert hashlib.sha256(context).hexdigest()==run['context']
   query_bytes=reply_bytes=0
   for k,z in enumerate(hist):
    m=k//(2+tau);bound=q**m/2+(1-q**m)*floor;y=physical(z)
    report['new_postprocessing_physical_F_evaluations']+=1
    residual=max(abs(y[i]-TARGET[i])for i in range(2));distance=max(abs(z[i]-REF[i])for i in range(2))
    assert max(map(abs,z))<=F(1,4) and distance<=bound and residual<=(1+q)*bound
    series.append(dict(run=label,event=k,residual=wire(residual),error=wire(distance),residual_bound=wire((1+q)*bound),error_bound=wire(bound),residual_display=float(residual),residual_bound_display=float((1+q)*bound)))
    report['stored_history_states_checked']+=1
   for k,t in enumerate(trace):
    owner=k%2;stamps=[k if j==owner else max(0,k-tau)for j in range(2)]
    read=tuple(hist[stamps[j]][j]for j in range(2))
    assert t['event']==k and t['owner']==owner and t['timestamps']==stamps and tuple(map(rat,t['read']))==read
    raw_next=TARGET[owner]+read[owner]-row(owner,read);report['new_postprocessing_scalar_row_evaluations']+=1
    rounded=nearest_even(raw_next,bits)
    assert raw_next==rat(t['raw_update']) and rounded==rat(t['rounded_update']) and abs(rounded-raw_next)<=eps
    assert hist[k+1][owner]==rounded and hist[k+1][1-owner]==hist[k][1-owner] and tuple(map(rat,t['state']))==hist[k+1]
    query=dict(schema='hepta.nonlinear-async-query.v1',context=run['context'],event=k,owner=owner,reads=[dict(coordinate=j,state_index=stamps[j],value=wire(read[j]))for j in range(2)])
    reply=dict(schema='hepta.nonlinear-async-reply.v1',context=run['context'],event=k,owner=owner,state_index=k+1,value=wire(rounded))
    for kind,msg in (('query',query),('reply',reply)):
     b=canon(msg);assert len(b)==t[kind+'_bytes'] and hashlib.sha256(b).hexdigest()==t[kind+'_sha256']
    query_bytes+=t['query_bytes'];reply_bytes+=t['reply_bytes']
    report['canonical_query_reply_pairs_reconstructed']+=1;report['stored_events_checked']+=1
   c=run['counts'];assert c['events_completed']==c['update_rows_completed']==c['query_reads_completed']==n
   assert c['row_evaluations_completed']==n+2 and c['messages_serialized']==2*n
   assert c['logical_query_bytes']==c['query_bytes_read']==query_bytes and c['logical_reply_bytes']==reply_bytes
   assert c['context_serialized_once_bytes']==len(context) and c['logical_initial_context_bytes_two_recipients']==2*len(context)
   assert tuple(map(rat,run['final_z']))==hist[-1]
   last=series[-1];assert rat(run['residual_inf'])==rat(last['residual'])
   assert rat(run['posterior_distance_bound'])==rat(last['residual'])/(1-q)
   assert success==(rat(last['residual'])<=F(1,10**18))
   life=data['async_call_lifecycle'][label];assert life['completed']
   for key in ('history','trace','work','counts'):assert life['progress'][key]==run[key]
   report['runs'][label]=dict(events=n,target_met=success,residual=last['residual'],residual_display=last['residual_display'],protected_output=run['protected_output'],logical_query_bytes=query_bytes,logical_reply_bytes=reply_bytes,initial_context_bytes_two_recipients=2*len(context),logical_total_bytes_including_initial=2*len(context)+query_bytes+reply_bytes,arithmetic=run['work'],nested_solve_cpu_seconds=life['cpu_seconds'],nested_solve_wall_seconds=life['wall_seconds'])
  counts=data['counts'];assert counts['async_attempted']==counts['async_completed']==3
  assert counts['async_preflight_calls_attempted']==counts['async_preflight_calls_rejected']==5
  assert counts['expected_rejections']==16 and counts['history_checks']==75
  assert report['stored_history_states_checked']==75 and report['stored_events_checked']==72
  assert data['model_checkpoint_reads']==data['old_solver_calls']==data['old_qualification_suites_rerun']==0
  report.update(status='passed',source_freeze_sha256=fid,whole_child_cost={k:bundle[k]for k in ['whole_child_tree_cpu_seconds','whole_child_tree_wall_seconds','waited_process_peak_rss_kib']},cost_scope='Postprocessing is additional CPU work, not an extra scientific execution; source run costs are separate.')
  with (out/'TRAJECTORY_DATA.json').open('x')as f:json.dump(series,f,sort_keys=True,indent=2)
 except BaseException as error:
  report.update(status='failed',error_type=type(error).__name__,error=str(error));raise
 finally:
  report.update(postprocessing_cpu_seconds_before_report_write=time.process_time()-cpu,postprocessing_wall_seconds_before_report_write=time.monotonic()-start,postprocessing_process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
  with (out/'POSTRUN_AUDIT.json').open('x')as f:json.dump(report,f,sort_keys=True,indent=2)
  print(json.dumps(report,sort_keys=True))
if __name__=='__main__':main()
