"""Independent source/archive and direct normal readback, without candidate import."""
from pathlib import Path
import ast, hashlib, json, struct, sys, zipfile
B=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(B))
from review_stage449_actuals import pin,tool,normal
R=Path(__file__).resolve().parent
W=B/'runtime_hia_bounded_numeric_worker_v1'

def main():
 packet=W/'artifacts/SOURCE_PACKET_v4.zip';raw=packet.read_bytes()
 assert pin(raw)=={'bytes':745924,'sha256':'41b2f584b49a0334f355286e198ab4eebc90c34f6c6e509af4e1f327e612cbf8'}
 end=raw.rfind(b'PK\x05\x06');assert end>=0 and end+22+struct.unpack_from('<H',raw,end+20)[0]==len(raw)
 with zipfile.ZipFile(packet) as z:
  names=z.namelist();assert len(names)==len(set(names))==226 and z.testzip() is None
  mf=json.loads(z.read('SOURCE_MANIFEST.json'));rows={x['path']:x for x in mf['members']}
  assert set(names)==set(rows)|{'SOURCE_MANIFEST.json'}
  originals={}
  for name in names:
   data=z.read(name);originals[name]=pin(data)
   if name in rows:assert pin(data)=={k:rows[name][k] for k in ['bytes','sha256']}
   assert (W/name).read_bytes()==data
  pins=json.loads(z.read('PINNED_SOURCE_MANIFEST.json'))
  assert pins['commit']=='26eb2d635916be55600fdd1c47cc4d07d24e2805'
  for row in pins['members']:
   data=z.read('pinned_main/'+row['path'])
   assert pin(data)=={k:row[k] for k in ['bytes','sha256']}
   assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==row['git_blob']
   assert data==(B/'runtime_hia_main_real_types_compile_v1/pinned_main'/row['path']).read_bytes()
  for name in ['research_contract.rs','runtime_envelope.rs']:
   assert z.read('rust/src/'+name)==(B/'runtime_hia_main_real_types_compile_v1/proposal'/name).read_bytes()
  vm=json.loads(z.read('vendor_science/SOURCE_MANIFEST.json'))
  assert len(vm['files'])==135
  for name,ref in vm['files'].items():
   data=z.read('vendor_science/'+name);assert pin(data)==ref
   assert data==(B/'root_isolated_readout_native_v1/source'/name).read_bytes()
  assert z.read('vendor_science/SOURCE_MANIFEST.json')==(B/'root_isolated_readout_native_v1/source/SOURCE_MANIFEST.json').read_bytes()
  new_py=[n for n in names if n.startswith(('python/','pure/','compile/')) and n.endswith('.py')]
  for name in new_py:ast.parse(z.read(name).decode(),filename=name)
 streams=normal(tool(R/'STATUS_TOOL.original.json'),tool(R/'LOGS_TOOL.original.json'),'1a2b5a3cfe9-d253-39489',(256,0))
 ret=json.loads(streams['stdout']);assert ret['passed'] and ret['finalization_errors']==[]
 originals_read={}
 for item in tool(R/'SMALL_TOOL.original.json')['files']:
  data=item['text'].encode();assert item['eof'] and pin(data)=={'bytes':item['size'],'sha256':item['sha256']}
  name=Path(item['path']).name;originals_read[name]=data;(R/name).write_bytes(data)
 result=json.loads(originals_read['RESULT.json']);out=originals_read['CARGO_TEST.stdout.original']
 assert result['passed'] and result['error'] is None and result['finalization_errors']==[]
 assert result['result']['tests_passed']==17 and result['result']['cargo_test']['exit_code']==0
 assert result['result']['compiled_real_types'] and not result['result']['stub_types']
 assert result['result']['scientific_backend_dispatches']==0
 assert b'test result: ok. 17 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' in out
 assert sum(x.startswith(b'test ') and x.endswith(b' ... ok') for x in out.splitlines())==17
 assert pin(originals_read['RESULT.json'])=={k:ret['result'][k] for k in ['bytes','sha256']}
 for stream in ['stdout','stderr']:
  assert pin(originals_read['CARGO_TEST.'+stream+'.original'])=={k:result['result']['cargo_test'][stream][k] for k in ['bytes','sha256']}
 report={'schema':'ndu.worker.root-source-and-normal-review.v4','passed':True,
  'source_packet':pin(raw),'source_members':len(originals),'all_source_members_crc_sha_eof_and_local_words_verified':True,
  'pinned_main_originals':len(pins['members']),'unchanged_original_science_members_including_manifest':136,
  'unchanged_previously_compiled_rust_contracts':2,'new_python_AST_only':new_py,
  'actual_normal':'1a2b5a3cfe9-d253-39489','normal_complete_durable_bytes':[256,0],
  'actual_real_types_interface_tests':17,'actual_cargo_wall_seconds':result['result']['cargo_test']['wall_seconds'],
  'source_review_findings':['Forced Emit log-policy -inf domain failure found before first scientific execution; V4 preserves original words and exact zero-policy mask.',
   'Numeric path calls unchanged one-tree learned22 forward/native recursive NDU/whole VJP, with a per-request local continuous anchor.',
   'No hard-output quality improvement or common-objective cross-request FD is implied.',
   'Actual original artifact bodies and runtime types are used; unsupported MP1 TAIV and Q24 inputs are refused.',
   'Complete scientific runtime execution and registration remain to be exercised.'],
  'complete_actual_interface_archive_review':'pending separate complete or compact evidence delivery',
  'root_candidate_imports_or_model_calls':0,'full_main_CI_or_HIA_numeric_claimed':False,
  'source_manifest':originals['SOURCE_MANIFEST.json']}
 (R/'ROOT_SOURCE_AND_NORMAL_REVIEW.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k not in ['source_review_findings','new_python_AST_only']}))

if __name__=='__main__':main()
