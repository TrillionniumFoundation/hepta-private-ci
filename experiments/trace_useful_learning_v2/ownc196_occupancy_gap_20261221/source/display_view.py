from pathlib import Path
import csv,gzip,hashlib,io,json,time
start=time.monotonic();cpu=time.process_time()
src=Path('/home/qian-qi/ownc196-regret-occupancy-gap-d01ae8c518bc-v1')
out=Path('/home/qian-qi/ownc196-regret-occupancy-gap-display-d01ae8c518bc-v1')
assert not out.exists()
manifest_raw=(src/'OUTPUT_MANIFEST.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest()=='e3e17f931570722db2e7e6aed263cfc247399efdf8df1ce07cd5ed3373dfca02'
manifest=json.loads(manifest_raw)
for name,pin in manifest.items():
 b=(src/name).read_bytes()
 assert len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256']
aggregate=json.loads(gzip.decompress((src/'AGGREGATE_EXACT.json.gz').read_bytes()))
result=json.loads((src/'RESULT.json').read_bytes())
assert result['completed'] and 'error' not in result
def view(x):
 if isinstance(x,dict):
  if set(x)=={'exact','display'}:return x['display']
  return {k:view(v) for k,v in x.items()}
 if isinstance(x,list):return [view(v) for v in x]
 return x
summary={'schema':'hepta.ownc196-occupancy-gap.display-view.v1','new_evaluation':False,'values_are_views_of_saved_exact_results':True,'source_sha256':manifest['AGGREGATE_EXACT.json.gz']['sha256'],'aggregate':view(aggregate)}
out.mkdir(mode=0o700)
files={}
def put(name,b):
 (out/name).write_bytes(b);files[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
put('DISPLAY_SUMMARY.json',(json.dumps(summary,sort_keys=True,separators=(',',':'))+'\n').encode())
groups=('all','development177','previous_validation64','new_confirmation64','old','train','validation','iid','ood')
arms=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
channels=('terminal','continuation','total')
metrics=('delta','e6_anchor_occupancy','e6_anchor_masked_gap','symmetric_occupancy','symmetric_masked_gap','interaction')
buf=io.StringIO(newline='');w=csv.writer(buf);w.writerow(['group','worlds','arm','channel',*metrics,'negative_delta_worlds','e6_anchor_negative_occupancy_worlds','e6_anchor_negative_masked_gap_worlds','symmetric_negative_occupancy_worlds','symmetric_negative_masked_gap_worlds'])
for group in groups:
 for arm in arms:
  entry=summary['aggregate'][group][arm]
  for channel in channels:
   c=entry['channels'][channel]
   w.writerow([group,entry['worlds'],arm,channel,*[c['mean'][m] for m in metrics],c['negative_delta_worlds'],c['sign_counts']['e6_anchor']['negative_occupancy_worlds'],c['sign_counts']['e6_anchor']['negative_masked_gap_worlds'],c['sign_counts']['symmetric']['negative_occupancy_worlds'],c['sign_counts']['symmetric']['negative_masked_gap_worlds']])
put('ALL_GROUP_CHANNELS.csv',buf.getvalue().encode())
buf=io.StringIO(newline='');w=csv.writer(buf);w.writerow(['group','worlds','arm','action_channel_transition','state_rows','mean_terminal_delta','mean_continuation_delta','mean_total_delta'])
for group in groups:
 for arm in arms:
  entry=summary['aggregate'][group][arm]
  for transition in ('T_to_T','T_to_C','C_to_T','C_to_C'):
   t=entry['action_channel_transitions'][transition]
   w.writerow([group,entry['worlds'],arm,transition,t['state_rows'],*[t['mean_delta'][c] for c in channels]])
put('ALL_GROUP_TRANSITIONS.csv',buf.getvalue().encode())
metadata={'schema':'hepta.ownc196-occupancy-gap.display-extraction-result.v1','new_scientific_evaluation':False,'original_exact_files_verified':len(manifest),'manifest_self_pin_verified':True,'csv_channel_rows':189,'csv_transition_rows':252,'source_aggregate_sha256':manifest['AGGREGATE_EXACT.json.gz']['sha256'],'files':files,'CPU_seconds_before_metadata_write':time.process_time()-cpu,'wall_seconds_before_metadata_write':time.monotonic()-start}
put('DISPLAY_VIEW_RESULT.json',(json.dumps(metadata,sort_keys=True,indent=2)+'\n').encode())
brief={'output':str(out),'files':files,'joint_by_group':{g:summary['aggregate'][g]['direct_joint196'] for g in groups},'all_arm_transitions':{a:summary['aggregate']['all'][a]['action_channel_transitions'] for a in arms}}
print(json.dumps(brief,separators=(',',':')))
