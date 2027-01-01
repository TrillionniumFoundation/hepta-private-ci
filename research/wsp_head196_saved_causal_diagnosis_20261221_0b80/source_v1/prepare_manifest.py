"""Prepare manifest from existing archive metadata only. No data analysis."""
from pathlib import Path
import hashlib,json,os,time,zipfile
ROOT=Path(__file__).resolve().parent
ARCHIVE=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
ARCHIVE_SHA='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
LAWS=('learned','independent')
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 start=time.monotonic();cpu=time.process_time()
 with ARCHIVE.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ARCHIVE_SHA
 z=zipfile.ZipFile(ARCHIVE);raw=z.read('ARCHIVE_INDEX.json')
 assert pin(raw)=={'bytes':15339331,'sha256':'05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553'}
 index=json.loads(raw);logical=index['logical_files'];files={}
 def ref(key):
  assert key in logical and not key.startswith('/') and '..' not in Path(key).parts
  files[key]=logical[key];return key
 def metadata(key):
  ident=logical[key];b=z.read('assets/'+ident['sha256']);assert pin(b)==ident
  ref(key);return json.loads(b)
 inputs=metadata('v3/INPUT_MANIFEST.json');declaration=metadata('v3/EVALUATION_DECLARED_INPUTS.json')
 for phase in ('fit','applied','evaluation'):metadata('v3/'+phase+'/OUTPUT_MANIFEST.json')
 by_source={v:k for k,v in index['source_paths'].items() if k.startswith('evaluation_inputs/')}
 def external(path):
  key=ref(by_source[path]);assert files[key]==declaration['declared_inputs'][path];return key
 evaluation_cases={c['output_name']:c for c in declaration['cases']};cases=[]
 for c in inputs['cases']:
  name=c['output_name'];ec=evaluation_cases[name]
  d={k:c[k] for k in ('case_id','output_name','ordinal','group','split','states','fit')}
  for field in ('world','teacher_graph','teacher_optimal','forward50'):d[field]=ref('v3/'+c[field])
  prefix='v3/'+('fit' if c['fit'] else 'applied')+'/'+name+'/'
  for field,filename in (('hidden','H48.f64le.gz'),('target','TARGET4.f64le.gz'),('out0','OUT0_4.f64le.gz')):d[field]=ref(prefix+filename)
  d['head_summary']=ref('v3/applied/'+name+'/HEAD_SUMMARY.json')
  d['evaluation_summary']=ref('v3/evaluation/'+name+'/SUMMARY.json')
  d['teacher_witness']=ref('v3/evaluation/'+name+'/C_FULL_BELLMAN_WITNESS.json')
  d['candidates']={}
  for a in ARMS:
   x={'actions':ref('v3/applied/'+name+'/'+a+'_ACTIONS.u8'),'tail':ref('v3/applied/'+name+'/'+a+'_TAIL8.f64le.gz'),'regret':ref('v3/evaluation/'+name+'/'+a+'_C_REGRET.json.gz'),'laws':{}}
   for law in LAWS:
    pre='v3/evaluation/'+name+'/'+a+'_'+law+'_'
    x['laws'][law]={key:ref(pre+end+'.json.gz') for key,end in (('legacy','LEGACY_VALUES'),('canonical','CANONICAL_VALUES'),('pmf','COMPLETE_PMF'))}
   d['candidates'][a]=x
  d['baselines']={}
  for b in ('e6','r3'):
   y=ec['baselines'][b];x={'actions':external(y['actions']),'laws':{}}
   for law in LAWS:x['laws'][law]={key:external(y[key][law]) for key in ('legacy','canonical','pmf')}
   d['baselines'][b]=x
  cases.append(d)
 top={k:ref('v3/'+v) for k,v in {
  'evaluation_result':'evaluation/RESULT.json','application_result':'applied/RESULT.json',
  'action_seal':'applied/SEALED_ACTIONS.json','parameter_seal':'fit/SEALED_PARAMETERS.json',
  'original_protocol':'PROTOCOL.json','head_common_source':'head_common.py','head_programs_source':'head_programs.py',
  'evaluation_source':'evaluate_heads.py','graph_source':'exact_graph.py'}.items()}
 assert len(cases)==305 and sum(c['states'] for c in cases)==134211
 assert [sum(c['group']==g for c in cases) for g in ('development177','previous_validation64','new_confirmation64')]==[177,64,64]
 manifest={'schema':'hepta.head196.saved-diagnosis-inputs.v1','status':'PREPARATION_ONLY',
  'archive':{'bytes':152472944,'sha256':ARCHIVE_SHA},'archive_index':pin(raw),'files':files,'cases':cases,'top':top,
  'source_git_commit':'ee71992b317f7af6de27b6fd554d91e5303804c3','all_worlds_exposed':True,'source_actor_calls':0,
  'counts':{'worlds':305,'states':134211,'candidate_rows':939477,'maximum_states_in_one_world':max(c['states'] for c in cases),
   'SSE_terms_upper_bound':8*4*134211,'argmax_rows':8*134211,'firsthit_identities':305*7*2*2,
   'firsthit_terms_upper_bound':134211*7*2*2,'parent_regret_identities':305*2}}
 b=jb(manifest);p=ROOT/'INPUT_MANIFEST_DRAFT.json'
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 receipt={'manifest':pin(b),'files':len(files),'logical_input_bytes':sum(v['bytes'] for v in files.values()),
  'largest_input_file_bytes':max(v['bytes'] for v in files.values()),'metadata_payloads_only':True,
  'model_calls':0,'fitting':0,'DP':0,'source_preparation_CPU_seconds':time.process_time()-cpu,
  'wall_seconds':time.monotonic()-start,'counts':manifest['counts']}
 with (ROOT/'PREPARATION_RECEIPT.json').open('xb') as f:f.write(jb(receipt));f.flush();os.fsync(f.fileno())
 print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()
