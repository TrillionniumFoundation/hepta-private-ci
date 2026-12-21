"""Copy four already computed group records and map original row identities."""
from pathlib import Path
import gzip,hashlib,json,time
HERE=Path(__file__).resolve().parent
RUN=Path('/tmp/hepta-wsp4f65-bp4-common-safe-20261221/execution_v1')
BASE=Path('/workspace/scratch/4f65de059a71/owner_inputs/bp4_joint_policy_preparation')
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def main():
 c0=time.process_time();w0=time.monotonic();out=HERE/'EMPTY_GROUP_RECORDS_WITH_IDENTITIES.json';assert not out.exists()
 parent=json.loads((RUN/'PARENT_RESULT.json').read_text());pins={x['path']:x for x in parent['files_before_parent_result']}
 cases=json.loads((BASE/'SUPPORT_BINDING.json').read_text())['cases'];ranges=[];offset=0
 for c in cases:ranges.append((offset,offset+c['states'],c));offset+=c['states']
 records=[];sources=[];cache={}
 for gid in (1070,5468,5469,8626):
  start=gid//256*256;name='worker/groups/%06d_RECORDS.json.gz'%start;p=RUN/name
  if start not in cache:
   x=pin(p);expected=pins[name];assert (x['bytes'],x['sha256'])==(expected['bytes'],expected['sha256']);sources.append(x)
   cache[start]=json.loads(gzip.decompress(p.read_bytes()))
  r=cache[start][gid-start];assert r['group']==gid and r['protected_mask']==0
  rows=[]
  for index in r['members']:
   low,high,c=next(x for x in ranges if x[0]<=index<x[1])
   rows.append(dict(global_row=index,ordinal=c['ordinal'],case_id=c['case_id'],state=index-low,source_group_key=c['source_group_key']))
  records.append(dict(saved_record=r,member_identities=rows))
 value=dict(status='COPIED_SAVED_EMPTY_GROUP_RECORDS',records=records,input_pins=sources+[pin(BASE/'SUPPORT_BINDING.json'),pin(RUN/'PARENT_RESULT.json')],saved_group_blocks_read=len(cache),new_Fraction_Actor_DP_Q_head_solver_training_native_calls=0,CPU_seconds=time.process_time()-c0,wall_seconds=time.monotonic()-w0)
 out.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(dict(output=pin(out),identities=[x['member_identities'] for x in records],CPU_seconds=value['CPU_seconds']),ensure_ascii=False))
if __name__=='__main__':main()
