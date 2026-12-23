import hashlib,json,os,sys,zipfile
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin);root=Path(sys.argv[1]);out=Path(sys.argv[2])
assert root.resolve()==root and out.resolve()==out and not out.exists()
def ident(raw):
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def put(name,raw):
 p=out/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:
  assert f.write(raw)==len(raw);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==raw
 return dict(ident(raw),git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
before=(root/'QUALIFICATION_ORIGINALS.private.zip').read_bytes()
assert ident(before)==spec['archive']
with zipfile.ZipFile(root/'QUALIFICATION_ORIGINALS.private.zip') as z:
 names=z.namelist();assert len(names)==len(set(names))==275 and z.testzip() is None
 words={n:z.read(n) for n in names}
 assert sum(map(len,words.values()))==16246068
 files={n:ident(v) for n,v in words.items()}
 control=json.loads(words['CONTROL_FILE_MANIFEST.json'])
 assert control['files']=={n:v for n,v in files.items() if n!='CONTROL_FILE_MANIFEST.json'}
 for n,v in words.items():assert (root/n).read_bytes()==v
 actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
 assert actual==set(words)|{'QUALIFICATION_ORIGINALS.private.zip','CONTROL_TERMINAL.json'}
 terminal=json.loads((root/'CONTROL_TERMINAL.json').read_bytes())
 assert terminal==json.loads(spec['native_stdout'])
 assert terminal['passed'] is True and terminal['finalization_complete'] is True
 assert terminal['archive']['archive']==dict(name='QUALIFICATION_ORIGINALS.private.zip',**spec['archive'])
 assert terminal['candidate_manifest_sha256']==spec['candidate']
 assert terminal['control_manifest_sha256']==spec['control']
 assert spec['native_status']['exit_code']==0 and spec['native_status']['output_durable'] is True
 assert spec['native_status']['output_complete'] is True and spec['native_stderr']==''
 assert spec['native_status']['log_bytes']['stdout']['stored']==len(spec['native_stdout'].encode())
 child={n[len('child_output/'):]:v for n,v in files.items() if n.startswith('child_output/')}
 assert len(child)==172
 def doc(n):return json.loads(words['child_output/'+n])
 ct=doc('TERMINAL.private.json');content=doc('QUALIFICATION_CONTENT.private.json')
 assert ct['passed'] is True and ct['finalization_complete'] is True
 assert content['passed'] is False and content['verification_passed'] is True
 assert content['finalization_pending'] is True and content['failures']==[]
 protocol=doc('source/adapter/QUALIFICATION_PROTOCOL.json')
 cases=content['cases'];assert len(cases)==19 and all(c['passed'] is True for c in cases)
 assert [c['case'] for c in cases]==protocol['case_order']
 for i,c in enumerate(cases):assert doc('cases/%02d.json'%i)==c
 listing=doc('OUTPUT_MANIFEST.json')
 assert set(listing['files'])==set(child)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
 for n,v in listing['files'].items():
  assert {k:v[k] for k in ('bytes','sha256')}==child[n]
  assert v['write_status']=='complete' and v['write_attempt']['created'] is True
  assert v['write_attempt']['durability_confirmed'] is True and v['write_attempt']['intended']==child[n]
 assert len([n for n in child if n.startswith('rejections/')])==26
 assert doc('SOURCE_IDENTITIES_BEFORE.json')==doc('SOURCE_IDENTITIES_AFTER.json')
 assert json.loads(words['ORIGINAL_SOURCE_IDENTITIES_BEFORE.json'])==json.loads(words['ORIGINAL_SOURCE_IDENTITIES_AFTER.json'])
 assert json.loads(words['STAGED_SOURCE_IDENTITIES_BEFORE.json'])==json.loads(words['STAGED_SOURCE_IDENTITIES_AFTER.json'])
 for n,pin in spec['sources'].items():
  actual=files['stage/research/'+n]
  assert actual=={k:pin[k] for k in ('bytes','sha256')}
 for n,pin in spec['controller'].items():
  assert files['controller_source/'+n]=={k:pin[k] for k in ('bytes','sha256')}
 result=doc('fraction_result/RESULT.private.json')
 assert result['passed'] is False and result['arithmetic_completed'] is True
 assert len(result['graphs'])==5 and result['source_manifest_sha256']==spec['candidate']
 exact_endpoints=[]
 for i,row in enumerate(result['graphs']):
  n='scenario_5/graphs/graph_%02d/BINDING.private.json'%i
  record=dict(row);br=record.pop('binding_record')
  assert br==dict(name=n,**child[n]) and doc(n)['summary']==record
  for pair in record['baseline_ce_interval']:
   assert type(pair) is list and len(pair)==2 and all(type(v) is str for v in pair)
   assert int(pair[1])>0
   exact_endpoints.append(pair)
 assert any(int(p[0])%int(p[1]) for p in exact_endpoints)
 trace=words['child_output/fraction_result/LEGACY_SERIALIZER_REJECTION.original.txt']
 assert b'TypeError' in trace and b'Fraction' in trace
 assert (root/'QUALIFICATION_ORIGINALS.private.zip').read_bytes()==before
 report=dict(schema='a16-v4-root-complete-collection-v1',passed=True,
  archive=spec['archive'],files=files,members=275,raw_bytes=16246068,
  child_files=172,cases=19,expected_rejections=26,additional_serializer_rejection=1,
  all_original_namespace_CRC_SHA_checked=True,production_fraction_result_writer_checked=True,
  five_complete_fraction_graph_summaries_equal_saved_bindings=True,nonintegral_fraction_endpoints_retained=True,
  candidate_manifest_sha256=spec['candidate'],control_manifest_sha256=spec['control'],
  original_and_staged_source_before_after_equal=True,source_files=81,
  actual_driver_full_CLI_or_natural_data_qualified=False,numeric_solver_reexecuted=False,
  native_status=spec['native_status'],terminal=terminal,
  prior_failed_actual_archive_still_failed='562587be666ef46b4afbde410553d29940a74c2fd8dee54c0e6b3345f4d63cee')
out.mkdir(mode=0o700)
ids={}
for name,body in {'ROOT_COLLECTION.json':canon(report),'NATIVE_STATUS.original.json':canon(spec['native_status']),
 'NATIVE_STDOUT.original.txt':spec['native_stdout'].encode(),'NATIVE_STDERR.original.txt':spec['native_stderr'].encode(),
 'ROOT_COLLECTION_CHECK.py':spec['checker_source'].encode()}.items():ids[name]=put(name,body)
print(json.dumps({'passed':True,'members':275,'cases':19,'files':ids},sort_keys=True))
