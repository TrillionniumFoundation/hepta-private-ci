#!/usr/bin/env python3
"""Compare actual HIA plan-receipt digest exports with complete original Rust outputs."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.dont_write_bytecode=True
from control_plan_receipt_digest_raw import Evidence,Probe,accepted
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
from control_plan_receipt_digest_cases import cases as original_cases,BEGIN_DIGEST_FIELDS,FINISH_DIGEST_FIELDS,pack_case
def main():
 p=argparse.ArgumentParser()
 for key in ('native-dir','original-work','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(mode=0o700)
 original=json.loads((a.original_work/'original-receipt-report.json').read_bytes())
 assert original['original_receipt_passed'] and original['original_profiles_equal']
 assert original['original_toolchain']['unchanged'] and original['new_cargo_commands']==0
 corpus=original['receipt_corpus']
 ip=Path(corpus['receipt_input']);assert sha(ip)==corpus['receipt_input_sha256']=='5cbf319a87fe304e51e7326826b56bd9418013be714db1f7244669d29d33565d'
 expected=Path(original['original_profiles']['checked']['actual_digest_stream']['path'])
 assert sha(expected)==original['original_profiles']['checked']['actual_digest_stream']['sha256']
 cases=original_cases();digests=records(expected.read_bytes())
 raw_cases=records(ip.read_bytes())
 assert len(raw_cases)==len(cases) and all(pack_case(row)==raw for row,raw in zip(cases,raw_cases))
 assert len(cases)==len(digests)==corpus['case_count']==2400
 assert all(len(x)==32 for x in digests)
 assert sum(len(row.receipt.resource_rejected_candidate_ids) for row in cases)==78870
 lengths=records(Path(corpus['length_projection_input']).read_bytes())
 lr=original['original_profiles']['checked']['actual_length_projection'];lp=Path(lr['path'])
 assert sha(lp)==lr['sha256'];length_results=records(lp.read_bytes())
 assert len(lengths)==len(length_results)==15 and all(len(x)==4 for x in length_results)
 evidence=Evidence(out)
 report={'schema':'hia914-plan-receipt-complete-original-native-comparison-v1','passed':False,
 'python_expected_digest_used':False,'whole_product_qualified':False,'whole_owner_qualified':False,
 'fresh_current_locked_build_claimed':False,'typed_planner_executed':False,'symbols':[],'input':{'path':str(ip),'sha256':sha(ip)},
 'original_digest_stream':{'path':str(expected),'sha256':sha(expected)},'length_projection_is_not_huge_object_execution':True}
 try:
  for filename,symbol in [('control_plan_receipt_digest.so','f0'),('libcodex_hia_control_plan_receipt_digest.so','codex_hia_control_plan_receipt_digest')]:
   lib=a.native_dir/filename
   row={'path':str(lib),'symbol':symbol,'bytes':lib.stat().st_size,'sha256':sha(lib)}
   probe=Probe(row,evidence);actual=bytearray()
   for index,(case,digest) in enumerate(zip(cases,digests)):
    receipt=case.receipt
    value=(receipt.plan_id,receipt.body_generation,b''.join(getattr(receipt,name) for name in BEGIN_DIGEST_FIELDS))
    identifiers=receipt.resource_rejected_candidate_ids
    tail=(receipt.expires_at_micros,receipt.evaluation_disposition,receipt.search_disclosure,receipt.chosen_candidate_id,receipt.chosen_plan_digest,b''.join(getattr(receipt,name) for name in FINISH_DIGEST_FIELDS))
    label=symbol+'-original-'+str(index)
    w,n,total=accepted(probe,0,len(identifiers),0,0,bytes([index%256])*640,value,label+'-begin',group='original-receipt')
    for j,identifier in enumerate(identifiers):
     w,n,total=accepted(probe,1,len(identifiers),n,total,w,identifier,label+'-id-'+str(j),group='original-receipt')
    w,n,total=accepted(probe,2,len(identifiers),n,total,w,tail,label+'-finish',digest,group='original-receipt')
    returned=b''.join(struct.unpack_from('<Q',w,320+8*i)[0].to_bytes(8,'big') for i in range(4))
    assert returned==digest
    actual.extend(struct.pack('<Q',len(returned))+returned)
   assert bytes(actual)==expected.read_bytes()
   path=out/(symbol+'-actual-digests.bin');path.write_bytes(actual)
   for index,(raw,wanted) in enumerate(zip(lengths,length_results)):
    count=struct.unpack('<Q',raw)[0]
    w,_,_=accepted(probe,0,count,0,0,bytes([0xA7])*640,(b'P',1,bytes(256)),symbol+'-original-count-prefix-'+str(index),group='original-count-projection')
    start=64+(310+1-4)%64
    assert w[start:start+4]==wanted
   row.update(whole_original_cases=len(cases),whole_original_equal_bytes=len(actual),actual_digest_stream={'path':str(path),'sha256':sha(path)},original_scalar_count_projections=len(lengths))
   report['symbols'].append(row)
  assert evidence.verified==sum(evidence.counts.values())==167370
  report.update(passed=True,entire_original_object_input_bytes_equal=True,public_finalization_admission_claimed=False,all_twenty_two_receipt_fields_executed_by_original=True,original_independent_optional_fields_preserved=True)
 finally:
  evidence.close();report.update(native_attempts=sum(evidence.counts.values()),verified_native_calls=evidence.verified,groups=dict(evidence.counts))
  report['evidence']={name:{'path':str(out/name),'bytes':(out/name).stat().st_size,'sha256':sha(out/name)} for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
  path=out/'report.json';path.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'verified_native_calls':evidence.verified,'report':str(path),'sha256':sha(path)}),flush=True)
if __name__=='__main__':main()
