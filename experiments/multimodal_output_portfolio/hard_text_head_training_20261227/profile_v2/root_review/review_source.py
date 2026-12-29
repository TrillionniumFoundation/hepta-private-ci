"""Independent fixed-source and completed preparation readback, no candidate import."""
from pathlib import Path
import ast,json,struct,zipfile,sys
B=Path(__file__).resolve().parents[1];sys.path.insert(0,str(B))
from review_stage449_actuals import pin,tool,normal,write
R=Path(__file__).resolve().parent;P=B/'ndu_missing_text_hard_head_profile_v2'

def main():
 raw=(P/'SOURCE_PACKET.json').read_bytes();packet=json.loads(raw)
 assert pin(raw)=={'bytes':1045843,'sha256':'ce6aa70891c1d6be7d391d8a7444286a590038ee45022beabc899f23803d02ce'}
 assert packet['candidate_imports']==packet['scientific_runs']==0
 allfiles={};parsed=[]
 for key,folder,mf_name,count in [('source_files','source','SOURCE_MANIFEST.json',92),('executor_files','execution','EXECUTOR_MANIFEST.json',5)]:
  group=packet[key];assert len(group)==count
  mf=json.loads(group[mf_name]);assert set(group)==set(mf['files'])|{mf_name}
  for name,text in group.items():
   b=text.encode();assert b==(P/folder/name).read_bytes()
   if name!=mf_name:assert pin(b)==mf['files'][name]
   allfiles[folder+'/'+name]=pin(b)
   if name.endswith('.py'):ast.parse(text,filename=folder+'/'+name);parsed.append(folder+'/'+name)
 for name,text in packet['extra_files'].items():assert text.encode()==(P/name).read_bytes()
 assert len(parsed)==71
 inheritance=json.loads((P/'source/INHERITED_SOURCE_MAP.json').read_text())['files'];assert len(inheritance)==70
 for name,row in inheritance.items():
  b=(P/'source'/name).read_bytes();assert pin(b)=={k:row[k] for k in ['bytes','sha256']}
  assert b==Path(row['origin']).read_bytes() and row['copied_byte_for_byte']
 assert (P/'execution/actor72_io.py').read_bytes()==(P/'source/legacy/runner/actor72_io.py').read_bytes()
 v1=B/'ndu_missing_text_hard_head_profile_v1';old=json.loads((v1/'SOURCE_PACKET.json').read_text())
 assert pin((v1/'SOURCE_PACKET.json').read_bytes())['sha256']=='26dca85ee979a8faaf8ad0ce0f3450f1fd7fca28c8f6cca044b461b851de8d52'
 changed=[];same=0
 for key,folder in [('source_files','source'),('executor_files','execution')]:
  for name in sorted(set(packet[key])|set(old[key])):
   if packet[key].get(name)==old[key].get(name):same+=1
   else:changed.append(folder+'/'+name)
 assert same==90
 assert set(changed)=={'source/NATIVE_CALLBACK_REVISION_ZH.md','source/PROTOCOL.json','source/SOURCE_MANIFEST.json','source/runner/mth_artifacts.py','execution/EXECUTOR_MANIFEST.json','execution/PLAN.json','execution/mth_success.py'}
 assert old['source_files']['runner/mth_artifacts.py'].replace('!=87','!=167').replace('+87+','+167+')==packet['source_files']['runner/mth_artifacts.py']
 assert old['executor_files']['mth_success.py'].replace('2249','2329').replace('2375','2455')==packet['executor_files']['mth_success.py']
 core=json.loads((B/'ndu_missing_text_hard_head_design_v1/CORE_REVIEW_PACKET_V1.json').read_text())
 corechanged=[]
 for name,text in core['source_files'].items():
  dest='THEORY_ZH.md' if name=='THEORY_ZH.md' else 'research/'+name
  if text!=packet['source_files'][dest]:corechanged.append(name)
 assert set(corechanged)=={'THEORY_ZH.md','mth_contract.py','mth_endpoint.py','mth_study.py'}
 expected=None
 for node in ast.parse(packet['source_files']['research/mth_meter.py']).body:
  if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='EXPECTED' for t in node.targets):expected=ast.literal_eval(node.value)
 protocol=json.loads(packet['source_files']['PROTOCOL.json'])
 assert expected==protocol['named_calls'] and sum(expected.values())==1063
 assert protocol['capture_max']==2455 and protocol['frames_max']==2457 and protocol['events']==2
 s=normal(tool(R/'NORMAL_TOOL_0.original.json'),tool(R/'NORMAL_TOOL_1.original.json'),'1a2b5bab503-d253-396c5',(196,0))
 reported=json.loads(s['stdout']);assert reported['passed'] and reported['files']==97 and reported['AST']==71
 assert reported['candidate_imports']==reported['scientific_calls']==0
 archive=P/'STATIC_PREPARATION.original.zip';data=archive.read_bytes()
 info=tool(R/'STATIC_ARCHIVE_INFO_TOOL.original.json')
 assert pin(data)==reported['archive']=={'bytes':info['size'],'sha256':info['sha256']}
 end=data.rfind(b'PK\x05\x06');assert end>=0 and end+22+struct.unpack_from('<H',data,end+20)[0]==len(data)
 with zipfile.ZipFile(archive) as z:
  names=z.namelist();assert len(names)==len(set(names))==7 and z.testzip() is None
  mf=json.loads(z.read('FILE_MANIFEST.json'))['files'];assert set(names)==set(mf)|{'FILE_MANIFEST.json'}
  for name in names:
   b=z.read(name);assert b==(P/'static_originals'/name).read_bytes()
   if name in mf:assert pin(b)==mf[name]
  assert z.read('INPUT_PACKET.original.json')==raw
  assert json.loads(z.read('SOURCE_BEFORE.json'))==json.loads(z.read('SOURCE_AFTER.json'))==allfiles
  report=json.loads(z.read('STATIC_REPORT.json'))
  assert report['passed'] and report['source_unchanged'] and report['files']==allfiles
  assert report['AST_compile_count']==71 and set(report['AST_compile_only_paths'])==set(parsed)
  process=json.loads(z.read('PROCESS.json'));assert process['status']=='PASSED' and process['error'] is None and process['finalization_errors']==[]
  assert process['candidate_imports']==process['scientific_calls']==0
 env=normal(tool(R/'NORMAL_TOOL_2.original.json'),tool(R/'NORMAL_TOOL_3.original.json'),'1a2b59c4015-d253-39376',(299,0))
 envreceipt=json.loads(env['stdout']);discovery=(P/'source/bindings/SCIPY_ENVIRONMENT_DISCOVERY.original.json').read_bytes()
 assert pin(discovery)=={k:envreceipt[k] for k in ['bytes','sha256']}
 assert envreceipt['passed'] and envreceipt['new_scientific_calls']==0
 peer=json.loads((B/'repo_audit_missing_text_limited_review_v2/REVIEW_V2.json').read_text())
 result={'schema':'ndu.missing-text.root-whole-source-and-preparation-review.v2','passed':True,
  'source_packet':pin(raw),'source_files_including_manifest':92,'executor_files_including_manifest':5,
  'AST_only_files':parsed,'unchanged_inherited_originals':70,'unchanged_v1_members':same,'v1_changed_members':changed,
  'core_review_to_final_changes':corechanged,'full_static_archive':pin(data),'static_archive_members':7,
  'actual_static_normal':'1a2b5bab503-d253-396c5','actual_static_stream_bytes':[196,0],
  'environment_probe_normal':'1a2b59c4015-d253-39376','actual_environment_stream_bytes':[299,0],
  'source_manifest_sha256':packet['source_manifest_sha256'],'executor_manifest_sha256':packet['executor_manifest_sha256'],
  'fixed_named_calls':1063,'fixed_native_LINEARIZE':40,'fixed_native_VJP':0,'fixed_bundles':46,
  'new_root_candidate_imports_or_scientific_calls':0,
  'semantic_review':['Original bounded DP and shared separator construction retained; source packet core changes individually reviewed.',
    'Fresh head endpoints use the complete original readout tape; old fixture heads and Tree gates are unchanged.',
    'Only original exposed training text released before generation; complete184 new payloads sealed before scoring-target release.',
    'Native 87-to167 callback defect corrected before scientific execution; all mathematical counts unchanged.',
    'Fixed fees and all five fresh objectives; outcomes retained independently of gain; static dominance premises explicit.',
    'Exact recorded head and whole owner words retained; no hard-codec derivative or unseen-data gain claimed.'],
  'peer_revision_review_file':pin((B/'repo_audit_missing_text_limited_review_v2/REVIEW_V2.json').read_bytes()),
  'ready_for_once_only_published_scientific_request':True}
 write(R/'ROOT_SOURCE_AND_PREPARATION_REVIEW.json',result)
 print(json.dumps({'passed':True,'source_members':97,'AST':71,'inherited':70,'v1_unchanged':90,'static_normal':result['actual_static_normal']}))

if __name__=='__main__':main()
