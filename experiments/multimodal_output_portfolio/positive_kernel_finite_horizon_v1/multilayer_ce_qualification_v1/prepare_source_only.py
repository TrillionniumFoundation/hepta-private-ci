"""Only file identities, exact copies and AST/compile; no candidate import."""
from pathlib import Path
import ast, hashlib, json, os, sys
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'ndu_multilayer_raw_ce_composition_v1'
PINS={
 'source/raw_ce_composition.py':(21865,'cce545a24224c6468d34a60f48004362c99132516c9107fc9102997b386c5766'),
 'source/load_frozen_backends.py':(2102,'18e608ea3df8c407c32304d49f3e418f8e3f10544857dfcef927b4b666a41be4'),
 'dependencies/action_ce_intervals.py':(10406,'c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37'),
 'dependencies/action_ce_error_bounds.py':(6663,'5c2e8546d5aaf421f660ccd6b338c60f9ce1f13bb0f781a44da75817324cac55'),
 'SOURCE_MANIFEST.json':(1331,'70a0a26d3e4a921f751a87ef07a83ebfb99e10afc83dd9eb8a1ea76145dac211')}
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
def save(n,v):write(ROOT/n,(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
def main():
 origins={}
 for n,(size,sha) in PINS.items():
  assert pin(OLD/n)=={'bytes':size,'sha256':sha}
  dest='vendor/'+(n if n!='SOURCE_MANIFEST.json' else 'SOURCE_MANIFEST.original.json')
  write(ROOT/dest,(OLD/n).read_bytes())
  origins[dest]={'original_path':str(OLD/n),**pin(OLD/n),'exact_copy':True}
 save('SOURCE_ORIGINS.json',{'originals':origins,'old_files_modified':False,
  'instrumentation':'Reversible in-memory LSE call-slot proxy; original function bodies unchanged'})
 names=sorted([str(p.relative_to(ROOT)) for p in (ROOT/'source').glob('*.py')]+list(origins)+
  ['INPUTS.json','COUNT_CONTRACT.json','PROTOCOL_ZH.md','SOURCE_ORIGINS.json','prepare_source_only.py'])
 parsed=[]
 for n in names:
  if n.endswith('.py'):
   tree=ast.parse((ROOT/n).read_bytes(),filename=n);compile(tree,n,'exec')
   parsed.append({'name':n,**pin(ROOT/n),'AST_compile_without_exec':True})
 inputs=json.loads((ROOT/'INPUTS.json').read_bytes());counts=json.loads((ROOT/'COUNT_CONTRACT.json').read_bytes())
 assert len(inputs['graphs'])==17 and len(inputs['groups'])==6
 assert sum(x['requests'] for x in counts['by_label'].values())==192
 files={n:pin(ROOT/n) for n in names}
 save('SOURCE_MANIFEST.json',{'schema':'ndu.multilayer-ce.qualification-source.v1','files':files,'source_only':True})
 save('STATIC_REPORT.json',{'source_members':len(files),'python_files':len(parsed),'prepared':parsed,
  'exact_vendor_copies':5,'explicit_DAGs':17,'fixed_groups':6,'candidate_imports':0,
  'candidate_or_oracle_calls':0,'numerical_cases_executed':0,'interpreter':sys.executable,'version':sys.version})
 save('NORMAL_REQUEST.template.json',{'argv':[sys.executable,'-I','-B',str(ROOT/'source/run_once.py')],
  'cwd':str(ROOT),'source_manifest':pin(ROOT/'SOURCE_MANIFEST.json'),'output_root':str(ROOT/'actual_v1'),
  'wall_timeout_seconds':55,'family_CPU_soft_hard':[40,45],'family_AS_sum_bytes':536870912,
  'cpu_affinity':'first actual allowed CPU, same parent and child','create_only':True,
  'automatic_retry':False,'submitted':False,'root_is_sole_actual_launcher':True})
 packet_names=names+['SOURCE_MANIFEST.json','STATIC_REPORT.json','NORMAL_REQUEST.template.json']
 save('SOURCE_PACKET.json',{'files':{n:{**pin(ROOT/n),'text':(ROOT/n).read_text()} for n in packet_names}})
 important=['SOURCE_MANIFEST.json','SOURCE_PACKET.json','STATIC_REPORT.json','NORMAL_REQUEST.template.json',
  'INPUTS.json','COUNT_CONTRACT.json','PROTOCOL_ZH.md']
 save('HANDOFF_SOURCE_ONLY.json',{'schema':'ndu.multilayer-ce.qualification-source-handoff.v1',
  'status':'FROZEN_SOURCE_ONLY_NO_CANDIDATE_EXECUTION','root':str(ROOT),
  'files':{n:{'path':str(ROOT/n),**pin(ROOT/n)} for n in important},
  'candidate_imports_or_calls':0,'qualification_executions':0,'old_sources_modified':False,
  'groups':6,'DAG_requests':17,'expected_requests_returns_exceptions':[192,186,6],
  'expected_typed_originals':384,'resource_split':{'wall':55,'child_wait':45,
   'parent_CPU':[5,5],'child_CPU':[35,40],'parent_AS_MiB':64,'child_AS_MiB':448},
  'not_physical_B2_N7_or_IEEE_certificate':True})
 for n,(size,sha) in PINS.items():assert pin(OLD/n)=={'bytes':size,'sha256':sha}
 for d in sorted([ROOT]+[p for p in ROOT.rglob('*') if p.is_dir()],reverse=True):
  fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 print(json.dumps({'source_members':len(files),'AST_compile_only':len(parsed),'candidate_calls':0,
  'handoff':pin(ROOT/'HANDOFF_SOURCE_ONLY.json')},sort_keys=True))
if __name__=='__main__':main()
