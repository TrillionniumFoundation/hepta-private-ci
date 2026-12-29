#!/usr/bin/env python3
"""Complete Candidate objects compared against both frozen original Rust profiles."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.dont_write_bytecode=True
from control_candidate_digest_raw import Evidence,Probe,PROFILE
from control_candidate_digest_protocol import native_frame
from control_candidate_digest_cases import cases as original_cases,pack_case,canonical_message_size,native_input_size,workspace_size,maximum_nested
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def records(raw):
 result=[];cursor=0
 while cursor<len(raw):
  assert cursor+8<=len(raw)
  count=struct.unpack_from('<Q',raw,cursor)[0];cursor+=8
  assert count<=len(raw)-cursor
  result.append(raw[cursor:cursor+count]);cursor+=count
 assert cursor==len(raw)
 return result

def main():
 p=argparse.ArgumentParser()
 for key in ('native-dir','original-work','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(mode=0o700)
 original=json.loads((a.original_work/'original-candidate-report.json').read_bytes())
 assert original['original_candidate_passed'] and original['original_profiles_equal']
 assert original['original_toolchain']['unchanged'] and original['new_cargo_commands']==0
 corpus=original['candidate_corpus']
 ip=Path(corpus['candidate_input'])
 assert ip.stat().st_size==19889406
 assert sha(ip)==corpus['candidate_input_sha256']=='3fc43451dc22aa7a80e3cd6350c4d0b83d0566cdf5a8ca04f613706046324acf'
 expected=Path(original['original_profiles']['checked']['actual_digest_stream']['path'])
 assert sha(expected)==original['original_profiles']['checked']['actual_digest_stream']['sha256']
 cases=original_cases();digests=records(expected.read_bytes());raw_cases=records(ip.read_bytes())
 assert len(cases)==len(digests)==len(raw_cases)==corpus['case_count']==3261
 assert all(len(value)==32 for value in digests)
 assert all(pack_case(case)==raw for case,raw in zip(cases,raw_cases))
 assert max(native_input_size(case) for case in cases)==4391272
 assert max(workspace_size(case) for case in cases)==1049232
 assert max(len(case.candidates) for case in cases)==8192
 assert max(maximum_nested(case) for case in cases)==65536
 assert sum(native_input_size(case)>1048576 for case in cases)==13
 assert sum(workspace_size(case)>1048576 for case in cases)==2
 length_row=original['original_profiles']['checked']['actual_length_projection']
 length_output=Path(length_row['path'])
 assert sha(length_output)==length_row['sha256']
 assert len(records(length_output.read_bytes()))==15
 e=Evidence(out)
 report={'schema':'hia914-candidate-complete-original-native-comparison-v1',
  'passed':False,'symbols':[],'memory_profile':PROFILE,
  'python_expected_digest_used':False,'typed_planner_executed':False,
  'dedicated_rust_safe_bridge_executed':False,'whole_owner_qualified':False,'whole_product_qualified':False,
  'fresh_current_locked_build_claimed':False,'seed_only_profile_qualified':False,
  'original_1MiB_generic_probe_unchanged':True,
  'original_digest_stream':{'path':str(expected),'sha256':sha(expected)},
  'input':{'path':str(ip),'bytes':ip.stat().st_size,'sha256':sha(ip)},
  'scalar_length_projections_original_Rust_only':15,'native_scalar_projection_calls':0,
  'length_projection_is_not_huge_object_execution':True}
 try:
  for filename,symbol in (
   ('control_candidate_digest.so','f0'),
   ('libcodex_hia_control_candidate_digest.so','codex_hia_control_candidate_digest')):
   path=a.native_dir/filename
   row={'path':str(path),'symbol':symbol,'bytes':path.stat().st_size,'sha256':sha(path)}
   probe=Probe(row,e);actual=bytearray()
   for index,(case,digest) in enumerate(zip(cases,digests)):
    source=native_frame(case)
    needed=workspace_size(case);count=len(case.candidates);canonical_bytes=canonical_message_size(case)
    initial_work=bytes([index%256])*(needed+17)
    initial_output=bytes([0x6D])*81
    got,output,work=probe.invoke(source,initial_output,initial_work,symbol+'-'+case.label,write_output=64,write_work=needed)
    expected_reply=struct.pack('<4Q',1,count,canonical_bytes,needed)+digest
    assert got==64 and output[:64]==expected_reply,(case.label,got,output[:64].hex(),expected_reply.hex())
    assert struct.unpack_from('<5Q',work)==(1,2,canonical_bytes,0,3)
    assert work[40:64]==bytes(24) and work[128:320]==initial_work[128:320]
    assert struct.unpack_from('<4Q',work,608)==(count,canonical_bytes,needed,3)
    returned=b''.join(struct.unpack_from('<Q',work,320+8*i)[0].to_bytes(8,'big') for i in range(4))
    assert returned==digest
    e.checked()
    actual+=struct.pack('<Q',32)+returned
   assert bytes(actual)==expected.read_bytes()
   actual_path=out/(symbol+'-actual-digests.bin');actual_path.write_bytes(actual)
   row.update(whole_original_cases=len(cases),whole_original_equal_bytes=len(actual),
    actual_digest_stream={'path':str(actual_path),'bytes':actual_path.stat().st_size,'sha256':sha(actual_path)},
    source_over_1MiB_cases=13,workspace_over_1MiB_cases=2,
    maximum_actual_source_bytes=4391272,maximum_required_workspace_bytes=1049232)
   report['symbols'].append(row)
  assert e.verified==sum(e.counts.values())==6522
  report.update(passed=True,entire_original_object_input_bytes_equal=True,
   all_six_candidate_fields_executed_by_original=True,stable_outer_ties_and_nested_duplicates_preserved=True)
 finally:
  e.close()
  report.update(native_attempts=sum(e.counts.values()),verified_native_calls=e.verified,groups=dict(e.counts))
  report['evidence']={name:{'path':str(out/name),'bytes':(out/name).stat().st_size,'sha256':sha(out/name)}
   for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
  path=out/'report.json';path.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'verified_native_calls':e.verified,'report':str(path),'sha256':sha(path)}),flush=True)
if __name__=='__main__':main()
