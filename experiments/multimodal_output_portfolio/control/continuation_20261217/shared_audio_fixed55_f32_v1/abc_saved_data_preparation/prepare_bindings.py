"""Preparation only: bind existing bytes; never import or run abc_saved_pcm.py."""
import hashlib,json,pathlib,shlex,sys
B=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp')
P=B/'fixed55_abc_saved_data_v1'
A=B/'recovered_archives/old59'
D=B/'fixed55_restoration_v1/old44'
C=B/'shared_audio_fixed55_f32_v1/actual_reception_complete/run_01'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def git(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def encoded(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def save(name,v):
 raw=encoded(v);(P/name).write_bytes(raw);return {'name':name,'bytes':len(raw),'sha256':sha(raw),'computed_git_blob':git(raw)}
roles={};checks=[]
def need(ok,label):
 assert ok,label
 checks.append({'label':label,'passed':True})
def add(name,path,manifest_role=None,manifest_name=None,source_note=None):
 raw=path.read_bytes();row={'path':str(path),'bytes':len(raw),'sha256':sha(raw),'computed_git_blob':git(raw)}
 if manifest_role:row.update(manifest_role=manifest_role,manifest_name=manifest_name)
 if source_note:row['source_note']=source_note
 need(len(raw)<=4194304,'per-file cap '+name)
 roles[name]=row;return raw
bank_raw=add('bank_manifest',B/'fixed55_restoration_v1/BANK_MANIFEST.json',source_note='Git 1c61fff70a9bb4362400984fae84118aee0fa431; original encoding bank')
bank=json.loads(bank_raw)
add('fixed_words',B/'shared_audio_fixed55_f32_v1/FIXED55_NEW_WORDS.json',source_note='Frozen selected55/110 words; Git 23d8098c33c37d02c171a584bbda71fdc804dca1')
add('coefficients',B/'recovered_archives/shared_originals/COEFFICIENTS.json',source_note='Original64 amplitudes; Git 470f2fca823b33c6f5a9687668289c68f08a1055')
manifests={}
for name,root in [('manifest_A_train',A),('manifest_A_dev',D),('manifest_C',C)]:
 m=json.loads(add(name,root/'ARTIFACT_MANIFEST.json'))
 need(len(m['files'])==len({r['name'] for r in m['files']}),'unique '+name)
 manifests[name]={r['name']:r for r in m['files']}
for name,file in [('decision_C','decision.json'),('quality_C','quality_measures.json'),('dev_C','development_observation.json'),('method_C','method_invariants.json'),('installation_C','fixed55_installation.json'),('science_input_C','input.original.json')]:
 add(name,C/file,'manifest_C',file)
add('quality_A_recovery',D/'quality_measures.json','manifest_A_dev','quality_measures.json')
add('checkpoint_A',A/'checkpoints/proposed.f32le','manifest_A_train','checkpoints/proposed.f32le')
add('checkpoint_C',C/'checkpoints/proposed.f32le','manifest_C','checkpoints/proposed.f32le')
globals_=sorted(roles)
contexts=[]
for split,oldroot,oldcohort,newcohort in [('train',A,'train_candidate','train_candidate'),('dev',D,'retained_dev','retained_dev')]:
 packets=[p for p in bank['packets'] if p['split']==('train' if split=='train' else 'eval')]
 need(len(packets)==8,'eight targets '+split)
 for i,packet in enumerate(packets):
  context={'split':split,'index':i,'video_id':packet['video_id']}
  for label,root,cohort,manifest in [('A',oldroot,oldcohort,'manifest_A_train' if split=='train' else 'manifest_A_dev'),('C',C,newcohort,'manifest_C')]:
   for kind,ext in [('tree','.json'),('bundle','.payloads.bin')]:
    role=f'{split}_{i:02d}_{label}_{kind}';relative=f'{cohort}/tree_{i:02d}{ext}'
    raw=add(role,root/relative,manifest,relative);context[label+'_'+kind]=role
    if kind=='tree':
     tree=json.loads(raw);need(tree['video_id']==packet['video_id'] and tree['targets_sha256'][2]==packet['targets'][2]['sha256'],'tree target identity '+role)
  role=f'{split}_{i:02d}_target'
  targetroot=B/'fixed55_restoration_v1/targets' if split=='train' else P/'inputs/dev_targets'
  add(role,targetroot/f'target_{i:02d}.wav',source_note='Original bank target '+packet['targets'][2]['name']+' at Git ref d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a')
  need(all(roles[role][k]==packet['targets'][2][k] for k in ('bytes','sha256')),'raw target full identity '+role)
  context['target']=role;contexts.append(context)
for name,pin in roles.items():
 if 'manifest_role' in pin:
  p=manifests[pin['manifest_role']][pin['manifest_name']]
  need(all(p[k]==pin[k] for k in ('bytes','sha256')),'manifest complete raw binding '+name)
need(len(roles)==95 and len({r['path'] for r in roles.values()})==95,'95 unique roles')
source=(P/'abc_saved_pcm.py').read_bytes();sourcepin={'bytes':len(source),'sha256':sha(source),'computed_git_blob':git(source)}
need(sourcepin['bytes']<=65536,'source cap')
need(not (P/'output_01').exists(),'fresh output does not exist')
cfg={'schema':'hepta.fixed55.abc-saved-pcm.v1.input','source_sha256':sourcepin['sha256'],'output_dir':str(P/'output_01'),
     'input_file_count':len(roles),'input_total_bytes':sum(r['bytes'] for r in roles.values()),'files':roles,'global_roles':globals_,'contexts':contexts,
     'A_checkpoint_sha256':'677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8','C_checkpoint_sha256':'583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5',
     'source_receipts':{'fixed55_full105_delivery':'85f5835103bb1d10dfcab61b93a60dc284704390','full105_saved_data_checks':'f9a99642e477245965c4bc4c445e720fde2a375a','bank_manifest':'1c61fff70a9bb4362400984fae84118aee0fa431'},
     'new_decomposition_not_executed_during_preparation':True,'B_is_saved_integer_counterfactual_not_model_generated':True,'no_dev_selection':True}
inputpin=save('INPUT.json',cfg);need(inputpin['bytes']<=131072,'INPUT cap')
python=pathlib.Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12')
need(python.is_file(),'normal primary Python exists')
argv=[str(python),'-I','-S','-B','-u',str(P/'abc_saved_pcm.py'),sourcepin['sha256'],str(P/'INPUT.json'),inputpin['sha256'],str(P/'output_01')]
process={'schema':'hepta.saved-data.local-process-preparation.v1','status':'PREPARED_NOT_EXECUTED','root_only_execution':True,'invocations':1,'executable':argv[0],'arguments':argv[1:],
         'source':sourcepin,'input':inputpin,'working_directory':'/workspace/scratch/722d298732ac','normal_exec_command':{'cmd':shlex.join(argv),'workdir':'/workspace/scratch/722d298732ac','shell':'bash','login':False,'yield_time_ms':1000,'max_output_tokens':3000},
         'resource_scope':'One Python process; no child processes and no cgroup claim. Internal wall/CPU limits; hard interruption can leave unknown publication.',
         'self_limits':{'address_space_bytes':268435456,'cpu_soft_seconds':100,'cpu_hard_seconds':101,'affinity_CPUs':1,'nice_at_least':15,'open_files':32,'per_file_RLIMIT_FSIZE':4194304,'core_bytes':0,'work_wall_seconds':100,'publication_cooperative_wall_seconds':108,'alarm_seconds':110},
         'outer_process_group_hard_wall':None,'no_network_or_H':True,'no_model_codec_forward_solver_exp_log':True}
processpin=save('PROCESS.json',process)
caps={f'contexts/{s}_{i:02d}.json':262144 for s in ('train','dev') for i in range(8)}
caps.update({'SOURCE.original.py':65536,'INPUT.original.json':131072,'INPUT_ADMISSION.json':262144,'RESULT.json':262144,'RECEIPT.json':131072,'ARTIFACT_MANIFEST.json':131072})
need(len(caps)==22 and sum(caps.values())==5177344,'22 output caps exact')
budget={'schema':'hepta.fixed55.abc-saved-pcm.budget.v1','source':sourcepin,'input':inputpin,'process':processpin,
        'input_regular_files':95,'input_bytes':cfg['input_total_bytes'],'source_and_INPUT_additional_bytes':sourcepin['bytes']+inputpin['bytes'],
        'datasets':{'contexts_train':8,'contexts_dev':8,'A_trees':16,'C_trees':16,'payloads_per_tree':76,'audio_occurrences_total':304,'samples_per_audio':16000,'paired_PCM_samples':4864000,'targets':16,'full_checkpoints':2},
        'zero_operations':['model forward','decoder import/call','encoder','optimizer','new inverse query','LP/DP','exp/log','parameter selection','checkpoint write'],
        'output_caps':caps,'output_count_on_success':22,'sum_output_caps':sum(caps.values()),'RLIMIT_AS_is_not_RSS_or_cgroup':True,'resources':process['self_limits'],
        'output_bound_scope':'Each declared file is create-only and checked before write; failed partial file remains raw. A hard stop or publication failure is UNKNOWN, never a complete 22-file result.',
        'byte_reads':'Whole role hashes at admission and postprocessing; per-use read also checks full SHA and observed fd/path identity. No atomic global snapshot claim.',
        'count_semantics':'checks counts need() predicates, not all arithmetic operations; 4864000 is complete A/B/C sample correspondences, not model calls.'}
budgetpin=save('BUDGET.json',budget)
negative={'preparation_negative_records':[{'kind':'reader_schema_assumption','error':'TypeError: list indices must be integers or slices, not str','cause':'prep reader initially accessed packet.targets as mapping; actual BANK targets is ordered list and audio is index2','resolution':'read actual packet, corrected only preparation reader; all sixteen raw target hashes then matched','candidate_executed':False},{'kind':'expired_tool_cell','cell':'g3:485','error':'exec cell 485 not found','resolution':'all eight raw WAV and per-target receipt were already present; full hashes rechecked locally, no repeated transfer'}]}
negpin=save('PREPARATION_NEGATIVE_HISTORY.json',negative)
checkpin=save('INPUT_BINDING_CHECKS.json',{'schema':'hepta.fixed55.abc-preparation-checks.v1','scope':'source bytes and existing input bytes/schema only; ABC source not imported, parsed or executed','passed':True,'checks':checks,'checks_count':len(checks),'source':sourcepin,'input':inputpin,'process':processpin,'budget':budgetpin,'candidate_or_AST_execution':False})
save('PREPARATION_IDENTITIES.json',{'source':sourcepin,'input':inputpin,'process':processpin,'budget':budgetpin,'checks':checkpin,'negative':negpin})
print(json.dumps({'files':len(roles),'bytes':cfg['input_total_bytes'],'source':sourcepin,'input':inputpin,'checks':len(checks),'output_files':len(caps),'output_caps':sum(caps.values())}))
