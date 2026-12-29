#!/usr/bin/env python3
"""Compare actual HIA NDU evaluation exports with complete original Rust outputs."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.dont_write_bytecode=True
from control_ndu_evaluation_digest_raw import Evidence,Probe,accepted,begin_frame,id_frame,next_frame,finish_frame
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
from control_ndu_evaluation_digest_cases import cases as original_cases,DIGEST_FIELDS,VECTOR_FIELDS,pack_case
def main():
 p=argparse.ArgumentParser()
 for key in ('native-dir','original-work','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(mode=0o700)
 original=json.loads((a.original_work/'original-ndu-evaluation-report.json').read_bytes())
 assert original['original_ndu_evaluation_passed'] and original['original_profiles_equal']
 assert original['original_toolchain']['unchanged'] and original['new_cargo_commands']==0
 corpus=original['ndu_evaluation_corpus']
 ip=Path(corpus['evaluation_input']);assert sha(ip)==corpus['evaluation_input_sha256']=='a74c6d92c1f28cd77f143f3c740c03a9bd24d4564d7c5059bc6a435788b138aa'
 expected=Path(original['original_profiles']['checked']['actual_digest_stream']['path'])
 assert sha(expected)==original['original_profiles']['checked']['actual_digest_stream']['sha256']
 cases=original_cases();digests=records(expected.read_bytes())
 raw_cases=records(ip.read_bytes())
 assert len(raw_cases)==len(cases) and all(pack_case(row)==raw for row,raw in zip(cases,raw_cases))
 assert len(cases)==len(digests)==corpus['case_count']==2261
 assert all(len(x)==32 for x in digests)
 counts={name:sum(len(getattr(row.evaluation,name)) for row in cases) for name in VECTOR_FIELDS}
 assert counts==corpus['vector_id_occurrences']
 assert DIGEST_FIELDS==('objective_digest','evaluation_policy_digest','evaluation_digest','uncertainty_digest')
 assert VECTOR_FIELDS==('evaluated_candidate_ids','rejected_candidate_ids','pareto_candidate_ids')
 lengths=records(Path(corpus['length_projection_input']).read_bytes())
 lr=original['original_profiles']['checked']['actual_length_projection'];lp=Path(lr['path'])
 assert sha(lp)==lr['sha256'];length_results=records(lp.read_bytes())
 assert len(lengths)==len(length_results)==15 and all(len(x)==4 for x in length_results)
 expected_calls=2*(sum(counts.values())+4*len(cases)+6*len(lengths))
 evidence=Evidence(out)
 report={'schema':'hia914-ndu-evaluation-complete-original-native-comparison-v1','passed':False,
 'python_expected_digest_used':False,'whole_product_qualified':False,'whole_owner_qualified':False,
 'fresh_current_locked_build_claimed':False,'typed_planner_executed':False,'symbols':[],'input':{'path':str(ip),'sha256':sha(ip)},
 'original_digest_stream':{'path':str(expected),'sha256':sha(expected)},'length_projection_is_not_huge_object_execution':True,
 'vector_id_occurrences':counts,'expected_native_calls':expected_calls}
 try:
  for filename,symbol in [('control_ndu_evaluation_digest.so','f0'),('libcodex_hia_control_ndu_evaluation_digest.so','codex_hia_control_ndu_evaluation_digest')]:
   lib=a.native_dir/filename
   row={'path':str(lib),'symbol':symbol,'bytes':lib.stat().st_size,'sha256':sha(lib)}
   probe=Probe(row,evidence);actual=bytearray()
   for index,(case,digest) in enumerate(zip(cases,digests)):
    value=case.evaluation
    prefix=(value.body_generation,b''.join(getattr(value,name) for name in DIGEST_FIELDS[:3]))
    vectors=tuple(getattr(value,name) for name in VECTOR_FIELDS)
    label=symbol+'-original-'+str(index)
    total=152
    w=accepted(probe,begin_frame(len(vectors[0]),prefix),bytes([index%256])*640,len(vectors[0]),0,total,0,label+'-begin',group='original-ndu-evaluation')
    for stage,identifiers in enumerate(vectors):
     if stage:
      total+=4
      w=accepted(probe,next_frame(len(identifiers),stage),w,len(identifiers),0,total,stage,label+'-next-'+str(stage),group='original-ndu-evaluation')
     for j,identifier in enumerate(identifiers):
      total+=4+len(identifier)
      w=accepted(probe,id_frame(j,identifier),w,len(identifiers),j+1,total,stage,label+'-id-'+str(stage)+'-'+str(j),group='original-ndu-evaluation')
    tail=(value.advisory_candidate_id,value.uncertainty_digest,value.disposition)
    total+=34+(0 if tail[0] is None else 4+len(tail[0]))
    w=accepted(probe,finish_frame(len(vectors[2]),tail),w,len(vectors[2]),len(vectors[2]),total,2,label+'-finish',digest,group='original-ndu-evaluation')
    returned=b''.join(struct.unpack_from('<Q',w,320+8*i)[0].to_bytes(8,'big') for i in range(4))
    assert returned==digest
    actual.extend(struct.pack('<Q',len(returned))+returned)
   assert bytes(actual)==expected.read_bytes()
   path=out/(symbol+'-actual-digests.bin');path.write_bytes(actual)
   for index,(raw,wanted) in enumerate(zip(lengths,length_results)):
    count=struct.unpack('<Q',raw)[0]
    for target in range(3):
     total=152
     w=accepted(probe,begin_frame(count if target==0 else 0,(1,bytes(96))),bytes([0xA7])*640,count if target==0 else 0,0,total,0,symbol+'-original-count-begin-'+str(target)+'-'+str(index),group='original-count-projection')
     for stage in range(1,target+1):
      total+=4;active=count if stage==target else 0
      w=accepted(probe,next_frame(active,stage),w,active,0,total,stage,symbol+'-original-count-next-'+str(target)+'-'+str(stage)+'-'+str(index),group='original-count-projection')
     start=64+(total-4)%64
     assert w[start:start+4]==wanted
   row.update(whole_original_cases=len(cases),whole_original_equal_bytes=len(actual),actual_digest_stream={'path':str(path),'sha256':sha(path)},original_scalar_count_cases=len(lengths),native_vector_count_projections=3*len(lengths),scalar_projection_native_calls=6*len(lengths))
   report['symbols'].append(row)
  assert evidence.verified==sum(evidence.counts.values())==expected_calls
  report.update(passed=True,entire_original_object_input_bytes_equal=True,public_ndu_binding_admission_claimed=False,all_twelve_fields_executed_by_original=True)
 finally:
  evidence.close();report.update(native_attempts=sum(evidence.counts.values()),verified_native_calls=evidence.verified,groups=dict(evidence.counts))
  report['evidence']={name:{'path':str(out/name),'bytes':(out/name).stat().st_size,'sha256':sha(out/name)} for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
  path=out/'report.json';path.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'verified_native_calls':evidence.verified,'report':str(path),'sha256':sha(path)}),flush=True)
if __name__=='__main__':main()
