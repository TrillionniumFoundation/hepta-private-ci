"""Select immutable own-law input identities; never open numerical payloads."""
from pathlib import Path
import hashlib,json,os,resource,time

ROOT=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3')
ARCHIVE=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221')
DEST=Path('/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1')
PINS={
 'INPUT_MANIFEST.json':(2220166,'9befdfc51df8ad9ddd74362041a842a6cb052589bd3742e742c4511d29da1368'),
 'EVALUATION_DECLARED_INPUTS.json':(1443187,'d91124774eaf4749953d270de64bc32171d7d82c523bfc05d8ff39ebf2f4192a'),
 'fit/OUTPUT_MANIFEST.json':(126598,'e1bf1cbdc7c7bab65d96dca98624d711ffad0d3d7ca1f7be088d110064a6797e'),
 'PROTOCOL.json':(10257,'3c58812c8282cc15b8cfcf852a8e1f3117e1ea9c273a0002c25ca89deed5105a'),
}
INDEX_PIN=(15339331,'05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553')

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def read_metadata(path,identity):
 b=path.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==identity
 return json.loads(b)
def main():
 cpu=time.process_time();wall=time.monotonic()
 resource.setrlimit(resource.RLIMIT_CPU,(20,21))
 resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 assert not DEST.exists();DEST.mkdir(mode=0o700)
 m,e,f,p=[read_metadata(ROOT/name,PINS[name]) for name in PINS]
 ix=read_metadata(ARCHIVE/'ARCHIVE_INDEX.json',INDEX_PIN)
 logical=ix['logical_files'];sources=ix['source_paths']
 assert len(logical)==41050 and len(ix['assets'])==20219
 fits={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in f}
 ec={x['output_name']:x for x in e['cases']}
 by_source={}
 for k,path in sources.items():
  if k.startswith('evaluation_inputs/'):by_source.setdefault(path,[]).append(k)
 def ref(key,expected=None):
  ident=logical[key]
  if expected is not None:assert ident==expected,(key,ident,expected)
  assert ix['assets'][ident['sha256']]==ident['bytes']
  return dict(logical_name=key,source_path=sources[key],archive_member='assets/'+ident['sha256'],**ident)
 rows=[]
 for ordinal,c in enumerate(m['cases']):
  if not c['fit']:continue
  assert ordinal<177 and c['group']=='development177' and c['output_name']==f'development_{ordinal:03d}'
  name=c['output_name'];base=ec[name]['baselines']['e6'];v=base['canonical']['learned']
  keys=by_source[v];assert len(keys)==1
  values=ref(keys[0],e['declared_inputs'][v])
  role={}
  for r,key in [('world',c['world']),('own_graph',c['teacher_graph']),('forward50',c['forward50'])]:
   role[r]=ref('v3/'+key,m['inputs'][key])
  for r,suffix in [('hidden48','H48.f64le.gz'),('parent_out4','OUT0_4.f64le.gz')]:
   key=name+'/'+suffix;role[r]=ref('v3/fit/'+key,fits[key])
  role['parent_actions']=ref('v3/applied/'+name+'/E6_BASELINE_ACTIONS.u8')
  role['canonical_parent_values']=values
  assert '_learned_CANONICAL_VALUES.' in values['source_path']
  assert all('independent' not in x['source_path'] and 'independent' not in x['logical_name'] for x in role.values())
  rows.append({k:c[k] for k in ('case_id','group','split','ordinal','output_name','states')}|{'roles':role})
 assert len(rows)==177 and sum(c['states'] for c in rows)==76984
 common={}
 for name in ['THETA0.f64le','PARENT_HEAD196.safetensors','PARENT_HEAD196_MAPPING.json',
              'direct_q147/THETA.f64le','direct_q147/HEAD196.safetensors','direct_q147/HEAD196_MAPPING.json',
              'SEALED_PARAMETERS.json']:
  common[name]=ref('v3/fit/'+name,fits[name])
 source_names=['pinned/joint_deploy.py','pinned/joint_task.py','pinned/legacy_task.py',
               'head_programs.py','head_common.py','value_core.py','exact_graph.py','event_io.py']
 source_refs={n:ref('v3/'+n,p['source_files'][n]) for n in source_names}
 allrefs=[v for c in rows for v in c['roles'].values()]+list(common.values())+list(source_refs.values())
 unique={v['sha256']:v['bytes'] for v in allrefs}
 result=dict(schema='hepta.head147.reward-only-input-identity-selection.v1',
  scope='metadata selection only; no scientific payload opened or copied',
  worlds=177,states=76984,cases=rows,common=common,source_refs=source_refs,
  raw_roles=len(allrefs),unique_objects=len(unique),unique_object_bytes=sum(unique.values()),
  archive=dict(path=str(ARCHIVE/'Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip'),
   bytes=152472944,sha256='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'),
  input_metadata={str(ROOT/n):dict(bytes=x[0],sha256=x[1]) for n,x in PINS.items()},
  archive_index=dict(path=str(ARCHIVE/'ARCHIVE_INDEX.json'),bytes=INDEX_PIN[0],sha256=INDEX_PIN[1]),
  physical_isolation='Required later: copy only these explicit assets to a separate allowed directory before numerical export',
  Actor=0,DP=0,LP=0,payload_reads=0,independent_payload_reads=0)
 b=jb(result);assert len(b)<=1024*1024
 with (DEST/'SELECTED_INPUT_IDENTITIES.json').open('xb') as h:h.write(b);h.flush();os.fsync(h.fileno())
 receipt=dict(output=str(DEST/'SELECTED_INPUT_IDENTITIES.json'),**pin(b),worlds=177,states=76984,
  raw_roles=len(allrefs),unique_objects=len(unique),unique_object_bytes=sum(unique.values()),
  CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
  Actor=0,DP=0,LP=0,payload_reads=0,independent_payload_reads=0)
 with (DEST/'METADATA_SELECTION_RECEIPT.json').open('xb') as h:h.write(jb(receipt));h.flush();os.fsync(h.fileno())
 print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=='__main__':main()
