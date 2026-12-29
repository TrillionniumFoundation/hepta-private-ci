#!/usr/bin/env python3
"""Compare actual HIA grant digest exports with complete original Rust outputs."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.dont_write_bytecode=True
from control_grant_request_digest_raw import Evidence,Probe,accepted
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def records(data):
 cursor=0;out=[]
 while cursor<len(data):
  assert cursor+8<=len(data)
  count=struct.unpack_from('<Q',data,cursor)[0];cursor+=8
  assert count<=len(data)-cursor
  out.append(data[cursor:cursor+count]);cursor+=count
 assert cursor==len(data)
 return out
def requests(data):
 assert len(data)>=40
 receipt=data[:32];count=struct.unpack_from('<Q',data,32)[0];cursor=40;out=[]
 assert count<=(len(data)-40)//186
 for _ in range(count):
  ids=[]
  for _ in range(2):
   assert cursor+8<=len(data)
   size=struct.unpack_from('<Q',data,cursor)[0];cursor+=8
   assert 1<=size<=128 and size<=len(data)-cursor
   ids.append(data[cursor:cursor+size]);cursor+=size
  assert cursor+168<=len(data)
  digests=data[cursor:cursor+160];cursor+=160
  expiry=struct.unpack_from('<Q',data,cursor)[0];cursor+=8
  out.append((ids[0],ids[1],digests,expiry))
 assert cursor==len(data)
 return receipt,out
def main():
 p=argparse.ArgumentParser()
 for key in ('native-dir','original-work','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(mode=0o700)
 original=json.loads((a.original_work/'original-grant-requests-report.json').read_bytes())
 assert original['original_grant_requests_passed'] and original['original_profiles_equal']
 assert original['original_toolchain']['unchanged'] and original['new_cargo_commands']==0
 corpus=original['grant_requests_corpus']
 ip=Path(corpus['requests_input']);assert sha(ip)==corpus['requests_input_sha256']
 expected=Path(original['original_profiles']['checked']['actual_digest_stream']['path'])
 assert sha(expected)==original['original_profiles']['checked']['actual_digest_stream']['sha256']
 cases=[requests(row) for row in records(ip.read_bytes())];digests=records(expected.read_bytes())
 assert len(cases)==len(digests)==corpus['case_count']==1355
 assert all(len(x)==32 for x in digests)
 assert sum(len(items) for _,items in cases)==40869
 lengths=records(Path(corpus['length_projection_input']).read_bytes())
 lr=original['original_profiles']['checked']['actual_length_projection'];lp=Path(lr['path'])
 assert sha(lp)==lr['sha256'];length_results=records(lp.read_bytes())
 assert len(lengths)==len(length_results)==15 and all(len(x)==4 for x in length_results)
 evidence=Evidence(out)
 report={'schema':'hia914-grant-requests-complete-original-native-comparison-v1','passed':False,
 'python_expected_digest_used':False,'whole_product_qualified':False,'whole_owner_qualified':False,
 'fresh_current_locked_build_claimed':False,'typed_planner_executed':False,'symbols':[],'input':{'path':str(ip),'sha256':sha(ip)},
 'original_digest_stream':{'path':str(expected),'sha256':sha(expected)},'length_projection_is_not_huge_object_execution':True}
 try:
  for filename,symbol in [('control_grant_request_digest.so','f0'),('libcodex_hia_control_grant_request_digest.so','codex_hia_control_grant_request_digest')]:
   lib=a.native_dir/filename
   row={'path':str(lib),'symbol':symbol,'bytes':lib.stat().st_size,'sha256':sha(lib)}
   probe=Probe(row,evidence);actual=bytearray()
   for index,((receipt,items),digest) in enumerate(zip(cases,digests)):
    label=symbol+'-original-'+str(index)
    w,n,total=accepted(probe,0,len(items),0,0,bytes([index%256])*640,receipt,label+'-begin',group='original-grant-requests')
    for j,value in enumerate(items):
     w,n,total=accepted(probe,1,len(items),n,total,w,value,label+'-grant-'+str(j),group='original-grant-requests')
    w,n,total=accepted(probe,2,len(items),n,total,w,None,label+'-finish',digest,group='original-grant-requests')
    returned=b''.join(struct.unpack_from('<Q',w,320+8*i)[0].to_bytes(8,'big') for i in range(4))
    assert returned==digest
    actual.extend(struct.pack('<Q',len(returned))+returned)
   assert bytes(actual)==expected.read_bytes()
   path=out/(symbol+'-actual-digests.bin');path.write_bytes(actual)
   for index,(raw,wanted) in enumerate(zip(lengths,length_results)):
    value=struct.unpack('<Q',raw)[0]
    w,_,_=accepted(probe,0,value,0,0,bytes([0xA7])*640,bytes(32),symbol+'-original-count-prefix-'+str(index),group='original-count-projection')
    assert w[66:70]==wanted
   row.update(whole_original_cases=len(cases),whole_original_equal_bytes=len(actual),actual_digest_stream={'path':str(path),'sha256':sha(path)},original_scalar_count_projections=len(lengths))
   report['symbols'].append(row)
  assert evidence.verified==sum(evidence.counts.values())==87188
  report['passed']=True
 finally:
  evidence.close();report.update(native_attempts=sum(evidence.counts.values()),verified_native_calls=evidence.verified,groups=dict(evidence.counts))
  report['evidence']={name:{'path':str(out/name),'bytes':(out/name).stat().st_size,'sha256':sha(out/name)} for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
  path=out/'report.json';path.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'verified_native_calls':evidence.verified,'report':str(path),'sha256':sha(path)}),flush=True)
if __name__=='__main__':main()
