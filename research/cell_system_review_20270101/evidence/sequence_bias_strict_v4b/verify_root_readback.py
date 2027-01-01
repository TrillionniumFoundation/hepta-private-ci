from pathlib import Path, PurePosixPath
import argparse, hashlib, json, tarfile
parser=argparse.ArgumentParser(description='Verify exact archived bias evidence with an independent integer oracle.')
parser.add_argument('--private-root', type=Path, required=True)
parser.add_argument('--archive', type=Path, required=True)
parser.add_argument('--public-root', type=Path, default=Path(__file__).resolve().parent)
parser.add_argument('--output', type=Path)
args=parser.parse_args()
ROOT=args.private_root
PUB=args.public_root
ARC=args.archive
sha=lambda b:hashlib.sha256(b).hexdigest()
expected_arc='b49768f3f4f56bf5c7a15589554f48132e26fec8e26232d7834259cf4016a735'
assert sha(ARC.read_bytes())==expected_arc
manifest_bytes=(ROOT/'PRIVATE_MANIFEST.json').read_bytes()
assert sha(manifest_bytes)=='92c8ee2b70e50215ed74e86a88b5977ae3f85f0d1f5ed1fad342f59eb837b62e'
m=json.loads(manifest_bytes)
with tarfile.open(ARC) as t:
 members=t.getmembers(); assert len(members)==861
 names=[x.name for x in members]; assert len(set(names))==len(names)
 for x in members:
  assert not PurePosixPath(x.name).is_absolute() and '..' not in PurePosixPath(x.name).parts
  assert x.isfile(), (x.name,x.type)
 for e in m['entries']:
  b=t.extractfile('sequence_bias_strict_v4b/'+e['path']).read()
  assert len(b)==e['bytes'] and sha(b)==e['sha256'],e['path']
  assert b==(ROOT/e['path']).read_bytes(),e['path']
 assert t.extractfile('sequence_bias_strict_v4b/PRIVATE_MANIFEST.json').read()==manifest_bytes
assert len(m['entries'])==860 and sum(x['bytes'] for x in m['entries'])==33790202
copies=json.loads((PUB/'PUBLIC_COPY_MAP.json').read_text())['mapping']
def difference(a,b,p='$'):
 if type(a)!=type(b):return [p]
 if isinstance(a,dict):
  assert a.keys()==b.keys(),p
  return sum((difference(a[k],b[k],p+'.'+k) for k in a),[])
 if isinstance(a,list):
  assert len(a)==len(b),p
  return sum((difference(x,y,p+'['+str(i)+']') for i,(x,y) in enumerate(zip(a,b))),[])
 return [] if a==b else [p]
for e in copies:
 a=(ROOT/e['private_bundle_path']).read_bytes();b=(PUB/e['public_path']).read_bytes()
 assert sha(a)==e['original_sha256'] and sha(b)==e['public_sha256']
 if e['transformation']=='identity':assert a==b
 else:assert sorted(difference(json.loads(a),json.loads(b)))==sorted(e['changed_fields'])
assert len(copies)==35 and all((PUB/e['public_path']).is_file() for e in copies)
raw=(ROOT/'v4b_checked_quotient/measurements.json').read_bytes()
assert sha(raw)=='5e96d05729e6649208634b33f7d94c293ae7742a368e0b38bd87a2b4f7489f1b'
obs=json.loads(raw)['observations']; w=json.loads((PUB/'workload_checked_quotient_v4b.json').read_text())['cases']; rows=json.loads((PUB/'INDEPENDENT_VALUE_ROWS.json').read_text())['rows']
U=1<<64; L=1<<27
signed=lambda x:x-U if x>=U//2 else x
valid=0; failures=[]; streams=['baseline_native','candidate_native','baseline_vm','candidate_vm']
assert len(obs)==len(w)==len(rows)==485
assert len({tuple(x['arguments']) for x in obs})==485
for i,(o,c,r) in enumerate(zip(obs,w,rows)):
 B,D,q=o['arguments'];b=signed(B);d=signed(D)
 accept=(abs(b)<=L and d!=0 and q<=2*L and q*256==abs(d) and abs(b+(-q if d<0 else q))<=L)
 y=b+(-q if d<0 else q)+L if accept else U-1
 valid+=accept
 assert o['index']==r['index']==i
 assert o['function']==c['function']=='bias_q' and o['arguments']==c['arguments']==list(map(int,r['arguments_decimal']))
 assert c['expected']=={'status':'returned','values':[y]}
 assert int(r['expected_decimal'])==y and r['all_equal']
 for s in streams:
  assert o[s]['status']=='returned' and o[s]['values']==[y],(i,s)
  assert int(r[s+'_decimal'])==y
assert valid==16
checks={}
for name in ['CORE_VERIFICATION.json','NATIVE_VERIFICATION.json']:
 p=json.loads((PUB/name).read_text())
 for c in p['checks']:checks[c['claim']]=c['status']
assert checks=={'core_admission':'proved','encoding_check':'proved','lowering_refinement':'proved'}
proof=json.loads((PUB/'LOWERING_MODEL_PROOF.json').read_text())
assert proof['artifact_binding']['candidate_core_sha256']=='509927ca3ab9c0141589d8ef7537fed70c8bdc94bc93139b62eb21ee76ecd1e9'
assert proof['artifact_binding']['final_image_sha256']=='e51807e4f690df7c89e4c6db81c4577283b99b41c713c3f9a64ed1e2cd79298a'
assert proof['outcome']=='proved' and not proof['proof_binding']['execution_authority_granted']
result={'schema':'hepta.sequence-bias.root-independent-review.v1','archive_sha256':expected_arc,'archive_members_verified':861,'payload_members_verified':860,'payload_bytes_verified':33790202,'public_files_verified':36,'only_public_value_changes':'Six recorded build path fields','unique_input_cases':485,'raw_observed_values_verified':1940,'valid_updates':16,'rejected_sentinels':469,'independent_oracle':'Unbounded signed integer conditions, q*256 == abs(D), no modulo multiplication','verification_claims':checks,'same_elf_baseline_and_candidate':json.loads(raw)['baseline_artifact']==json.loads(raw)['candidate_artifact'],'old_two_argument_abi_qualified':False,'production_materializer_integration_qualified':False,'performance_improvement_claimed':False,'whole_language_or_hardware_soundness_claimed':False}
if args.output: args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
