import os,sys,json,hashlib,platform,resource,importlib.util,importlib.metadata,stat
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
import signal
signal.alarm(20)
report={'schema':'hepta.natural46.local-dependency-observation.v1','mode':'METADATA_ONLY_NO_MODEL_IMPORT','python':{},'packages':{},'roots':[],'candidate_files':[],'science_calls':0,'model_imports':0,'model_loads':0,'fits':0,'provider_calls':0,'old_UNKNOWN_replays':0}
p=Path(sys.executable).resolve(); b=p.read_bytes();report['python']={'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'version':sys.version,'cache_tag':sys.implementation.cache_tag,'platform':platform.platform()}
for name in ('numpy','scipy','torch','safetensors'):
 row={}
 try:
  d=importlib.metadata.distribution(name);row.update(distribution_present=True,version=d.version,metadata_path=str(d._path))
 except importlib.metadata.PackageNotFoundError:row.update(distribution_present=False,version=None)
 try:
  sp=importlib.util.find_spec(name);row['spec_origin']=None if sp is None else sp.origin;row['package_paths']=[] if sp is None else list(sp.submodule_search_locations or [])
 except BaseException as e:row['spec_error']={'type':type(e).__name__,'message':str(e)}
 report['packages'][name]=row
tmp=Path('/tmp');s=os.statvfs(tmp);report['tmp']={'device':tmp.stat().st_dev,'free_bytes':s.f_bavail*s.f_frsize,'uid':os.getuid(),'CPU':sorted(os.sched_getaffinity(0)),'per_process_AS':list(resource.getrlimit(resource.RLIMIT_AS))}
names=list(tmp.iterdir());assert len(names)<=4096
roots=[]
for x in names:
 if 'ca8ebade3ce1' in x.name and any(k in x.name.lower() for k in ('natural','hcsn','residual','probability')):
  st=x.lstat()
  if stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not x.is_symlink():roots.append(x)
report['roots']=[str(x) for x in roots]
total=0
targets={'legacy_private.zip','PRIVATE_RESULTS.zip','Alice.txt','alice.txt','ALICE.txt','EXECUTION_AUTHORIZATION_V1.json','EXECUTION_AUTHORIZATION_V2.json','NEGATIVE_AUTHORIZATION_V1.json','GLOBAL_COHORT_FENCE_V1.json','EXECUTION_LEDGER_V1.json','RUN.json','RUN_V1.json','SOURCE_FREEZE_V1.json','BINDING_V1.json'}
for root in roots:
 stack=[root]
 while stack:
  d=stack.pop()
  if len(d.relative_to(root).parts)>8:continue
  for x in d.iterdir():
   total+=1;assert total<=10000
   st=x.lstat()
   if stat.S_ISDIR(st.st_mode) and not x.is_symlink():stack.append(x)
   elif stat.S_ISREG(st.st_mode) and not x.is_symlink() and st.st_uid==os.getuid() and x.name in targets:
    row={'path':str(x),'bytes':st.st_size,'uid':st.st_uid}
    if st.st_size<=2<<20:
     with x.open('rb') as f:data=f.read((2<<20)+1)
     assert len(data)==st.st_size;row['sha256']=hashlib.sha256(data).hexdigest()
    report['candidate_files'].append(row)
report['bounded_directory_entries_examined']=total
report['assets_expected']={'archive_bytes':720350,'archive_sha256':'8668461a54ef227cfb2d61c7715dbd0e3c12faef758dff5f73222c63ebcdb3a6','book_bytes':174311,'book_sha256':'01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'}
report['limitations']=['Package metadata/spec discovery is not a successful Torch import.','No remote ROG path, old job, Colab or Kaggle request was touched.','Absence within these known task-owned local roots does not disprove Library/Git/remote retained originals.','No complete one-attempt global fence has been inferred from missing local paths.']
print(json.dumps(report,sort_keys=True))
