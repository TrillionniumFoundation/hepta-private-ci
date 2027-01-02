#!/usr/bin/env python3
"""Verify actual paired runner receipts and numerical outputs; report observed timing only."""
from pathlib import Path
import argparse,hashlib,json,math,struct
from instrumentation_binding import bind,pair,decode
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--old',type=Path,required=True)
p.add_argument('--grouped',type=Path,required=True)
p.add_argument('--build-result',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
def ident(path):
 b=path.read_bytes();return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
r={'schema':'hepta.six-group.actual-pair.v1','passed':False,'full_suite_passed':False,'hmx_executed':False,
   'benchmark_repetitions':1,'statistical_speedup_claim':False,'error':None,'inputs':[]}
try:
 build_raw=a.build_result.read_bytes()
 if hashlib.sha256(build_raw).hexdigest()!='eb0fe3b3c49e3046d3a72be0303a1d7a85b35574547f68226d2047338ffd19e1':raise ValueError('Exact same-owner r6 native build required')
 build=decode(build_raw)
 if not build['passed']:raise ValueError('Runner build did not pass')
 pins={x['mode']:x['sha256']for x in build['outputs']if x.get('mode')in ['old11','grouped6']}
 old_folder,old_binding=bind(a.old.resolve(), 'old11',pins['old11'])
 grouped_folder,grouped_binding=bind(a.grouped.resolve(), 'grouped6',pins['grouped6'])
 pair(old_binding,grouped_binding);r['ordinary_app_bindings']={'old11':old_binding,'grouped6':grouped_binding}
 reports={};blobs={};r['inputs'].append(ident(a.build_result))
 for mode,folder,groups in[('old11',old_folder,11),('grouped6',grouped_folder,6)]:
  for name in['RESULT.json','RECEIPTS.jsonl','NUMERIC.f64']:r['inputs'].append(ident(folder/name))
  d=decode((folder/'RESULT.json').read_bytes());reports[mode]=d
  if d['mode']!=mode or not d['passed']or d['self_sha256']!=pins[mode]or d['uid']<10000 or not d['cleanup_known']or d['hmx_executed']or d['cpu_dense_fallback']:raise ValueError('Unqualified actual runner: '+mode)
  n=d['events_completed']
  if n!=d['selected_events']or d['compared_scalars']!=443*n or d['violations']or d['exact_metadata_violations']:raise ValueError('Numerical gate mismatch')
  if d['atol']!=3e-5 or d['rtol']!=3e-5:raise ValueError('Tolerance changed')
  if d['physical_groups_per_event']!=groups or d['logical_dense_per_event']!=11:raise ValueError('Schedule changed')
  expected=1+(n+1)*groups
  for key in['graph_execute_calls_including_affine_and_warmup','graph_execute_successes','profile_free_calls','profile_free_successes']:
   if d[key]!=expected:raise ValueError('Physical/free count mismatch: '+key)
  lines=[decode(x)for x in(folder/'RECEIPTS.jsonl').read_text().splitlines()]
  if len(lines)!=n+2 or lines[0]['kind']!='affine'or lines[0]['code']!=0:raise ValueError('Trace phase cardinality')
  if lines[0]['physical']['group']!=groups or lines[0]['physical']['output_elements']!=32:raise ValueError('Wrong affine graph or tensor size')
  limit=d['events_per_case_limit']
  expected_coordinates=[(c,e)for c,count in enumerate([128,64,256,64,64,768])for e in range(min(limit,count)if limit else count)]
  if len(expected_coordinates)!=n:raise ValueError('Selected fixture event count changed')
  physical_rows=[64]*9+[28,28]if mode=='old11'else[64,192,64,192,64,56]
  receipts=[lines[0]['physical']]
  for i,event in enumerate(lines[1:]):
   if event['kind']!='event'or event['phase']!=('warmup'if i==0 else'qualification')or event['code']or event['logical_calls']!=11 or event['physical_receipts']!=groups or len(event['physical'])!=groups:raise ValueError('Incomplete event trace')
   if event['event_id']!=i+1:raise ValueError('Event identity discontinuity')
   if(event['case'],event['event'])!=((0,0)if i==0 else expected_coordinates[i-1]):raise ValueError('Trace fixture coordinate changed')
   for group,q in enumerate(event['physical']):
    if q['group']!=group or q['output_elements']!=physical_rows[group]:raise ValueError('Wrong physical graph order or tensor size')
   if mode=='grouped6':
    slices=event['slices'];shape=[(0,0,64),(1,0,64),(1,64,64),(1,128,64),(2,0,64),(3,0,64),(3,64,64),(3,128,64),(4,0,64),(5,0,28),(5,28,28)]
    if len(slices)!=11:raise ValueError('Missing logical slices')
    for slot,(s,(group,offset,rows))in enumerate(zip(slices,shape)):
     if(s['slot'],s['group'],s['row_offset'],s['rows'])!=(slot,group,offset,rows)or not s['output_admitted']or s['physical_sequence']!=event['physical'][group]['physical_sequence']or s['physical_fresh']!=(offset==0):raise ValueError('Slice receipt is not tied to its physical execution')
   receipts+=event['physical']
  if len(receipts)!=expected:raise ValueError('Missing actual graph execution')
  for sequence,q in enumerate(receipts,1):
   if q['physical_sequence']!=sequence or not all(q[k]for k in['raw_present','graph_execute_called','profile_free_called','output_accepted','hardware_execute_observed','profile_complete']):raise ValueError('Missing real execution/admission receipt')
   if any(q[k]for k in['graph_execute_rc','profile_free_rc','raw_execute_rc','raw_profile_rc','output_discarded','retired','deadline_expired','hmx_executed']):raise ValueError('Rejected execution was reported as accepted')
   if not q['positive_3004_us']or any(not isinstance(x,int)or x<=0 for x in q['positive_3004_us']):raise ValueError('Missing positive accelerator timing')
   if q['positive_3004_count']!=len(q['positive_3004_us'])or q['requested_profile']!=3232 or q['tensor_bits']!=32 or q['math_bits']!=32 or not q['math_contract_documented']or q['hardware_precision_observed']or not q['output_payload_finite']:raise ValueError('Physical precision or output contract changed')
   if not(0<q['graph_execute_monotonic_entered_ns']<=q['graph_execute_monotonic_returned_ns']<=q['profile_free_entered_ns']<=q['profile_free_returned_ns']):raise ValueError('Physical call clock order')
   if not(0<q['raw_started_boottime_ns']<=q['raw_returned_boottime_ns']<=q['raw_admission_boottime_ns']<d['deadline_boottime_ns']):raise ValueError('Original deadline not respected')
   if q['output_elements']!=q['finite_output_elements']:raise ValueError('Incomplete output tensor')
  for name in['context','device','backend','log']:
   q=d['releases'][name]
   if q['calls']!=1 or q['qnn_rc']or not(0<q['monotonic_entered_ns']<=q['monotonic_returned_ns']):raise ValueError('Missing final release receipt: '+name)
  blob=(folder/'NUMERIC.f64').read_bytes();magic,count,scalars=struct.unpack_from('<8sII',blob)
  if magic!=b'HGQNUM01'or count!=n or scalars!=443 or len(blob)!=272+n*3580:raise ValueError('Numeric binary framing mismatch')
  for j,key in enumerate(['model_sha256','phone_head_sha256','fixture_sha256','phone_reference_sha256']):
   if blob[16+j*64:80+j*64].decode()!=d[key]:raise ValueError('Numeric identity mismatch')
  for i,coordinate in enumerate(expected_coordinates):
   if struct.unpack_from('<II',blob,272+i*3580)!=coordinate:raise ValueError('Numeric event does not match its trace coordinate')
  blobs[mode]=blob
 old,new=reports['old11'],reports['grouped6']
 for key in['uid','boot_id','events_completed','events_per_case_limit','model_sha256','phone_head_sha256','fixture_sha256','phone_reference_sha256']:
  if old[key]!=new[key]:raise ValueError('Paired execution identity differs: '+key)
 bitdiff=violations=metadata=0;maximum=0.0
 for i in range(old['events_completed']):
  offset=272+i*3580
  if blobs['old11'][offset:offset+36]!=blobs['grouped6'][offset:offset+36]:metadata+=1
  for j in range(443):
   at=offset+36+j*8;xbytes=blobs['old11'][at:at+8];ybytes=blobs['grouped6'][at:at+8]
   x,y=struct.unpack('<d',xbytes)[0],struct.unpack('<d',ybytes)[0]
   if xbytes!=ybytes:bitdiff+=1
   delta=abs(x-y);maximum=max(maximum,delta)
   if not math.isfinite(x)or not math.isfinite(y)or delta>3e-5+3e-5*abs(x):violations+=1
 r.update({'events_compared':old['events_completed'],'scalars_compared':old['events_completed']*443,'different_scalar_bits':bitdiff,'pair_tolerance_violations':violations,'metadata_mismatches':metadata,'maximum_absolute_difference':maximum})
 r['timings']={key:{'old11_ns':old[key],'grouped6_ns':new[key],'old11_over_grouped6':old[key]/new[key]if new[key]else None}for key in['identity_and_reference_ns','runtime_load_ns','bank_graph_build_ns','affine_check_ns','warmup_event_ns','steady_state_events_ns','steady_state_p50_ns','steady_state_p95_ns','steady_state_graph_execute_wall_ns','steady_state_logical_wrapper_ns','cleanup_ns']}
 r['passed']=bitdiff==violations==metadata==0
 r['full_suite_passed']=r['passed']and old['full_suite_passed']and new['full_suite_passed']and old['events_completed']==1344
except Exception as e:r['error']=str(e)
with a.out.open('x')as f:json.dump(r,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(r,indent=2,sort_keys=True))
raise SystemExit(0 if r['passed']else 1)
