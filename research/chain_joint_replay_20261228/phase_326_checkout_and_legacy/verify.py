"""Receipt-only by default. Supply a same-head root to also compare original ZIP bytes."""
from pathlib import Path
import json,hashlib,zipfile,sys
p=Path(__file__).resolve().parent
def read(k):return json.loads((p/(k+'.json')).read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
def need(x):
 if not x:raise ValueError('verification')
def verify(root=None):
 frozen=read('freeze')
 index=read('verified')
 need(len(index)==68 and len({v[0]for v in index.values()})==47)
 need(len(frozen['files'])==37)
 for x in frozen['files']:
  name=x['context']+'/'+x['path']
  need(index[name]==[x['git_blob'],x['bytes'],x['sha256']])
 current='latest/scripts/test_hepta_cognitive_migration_checkout.py'
 need(index[current][0]=='5d97eb530acfb5a64838ea4da02f160f76ccd3fb')
 need(index['current/'+current[7:]]==index['historical/'+current[7:]])
 run=read('run')
 ci=read('index')
 need(run['run']['head_sha']==ci['head_sha'] and run['run']['id']==ci['run_id'] and run['run']['conclusion']=='success')
 need(run['jobs'][0]['id']==ci['job_id'] and run['jobs'][0]['conclusion']=='success')
 [(asset)]=run['artifacts']
 need(asset['id']==ci['artifact_id'])
 tree=read('inputs')
 for x in ci['primary_objects']:
  k=ci['base_directory']+x['path']
  key='latest/'+k
  item=tree[k]if k in tree else index[key]
  need(item==[x['git_blob'],x['bytes'],x['sha256']])
  if k.endswith('.zip'):need(asset['digest']=='sha256:'+item[2] and asset['size_in_bytes']==item[1])
 need({x['path']:[x['bytes'],x['sha256']]for x in ci['archive_members']}==read('members') and len(read('members'))==24)
 need(len(ci['sections'])==8 and all(x['passed']and x['member']in read('members')for x in ci['sections']))
 t=read('summary')
 need(t['oracles']['current']['migration_count']==16 and t['oracles']['current']['required_object_count']==131)
 need(t['oracles']['historical']['migration_count']==15 and t['oracles']['historical']['required_object_count']==128)
 decl=read('provenance')['observed_oracles']
 for key,items in t['oracles'].items():
  need(all(decl[key][k]==v for k,v in items.items()))
 expected={'lane':(0,8),'current-updated':(0,2),'historical-updated':(0,2),'current-original':(1,1),'historical-original':(0,2)}
 need(set(t['tests'])==set(expected))
 for name,x in t['tests'].items():
  b=(p/(name+'.log')).read_bytes()
  need(sha(b)==x['sha']and len(b)==x['bytes']and expected[name]==(x['exit'],x['ok']))
  need(b.count(b' ... ok')==x['ok'])
  need((b'FAILED (failures=1)'in b)==(x['exit']==1))
 need(b"No module named 'hepta_metadata'"in (p/'legacy.log').read_bytes())
 b=(p/'legacy-complete.log').read_bytes()
 need(sha(b)=='7c4998e72d7e6bb1cd846f4559f3ef8e40dbc1bd0aa64c806864a3ba81f6210c' and b.count(b' ... ok')==12)
 if root is not None:
  for k,[h,n,digest]in tree.items():
   b=(root/k).read_bytes()
   need(len(b)==n and sha(b)==digest and blob(b)==h)
  for k,[h,n,digest]in index.items():
   if not k.startswith('latest/'):continue
   b=(root/k[7:]).read_bytes()
   need(len(b)==n and sha(b)==digest and blob(b)==h)
  files=[k for k in tree if k.endswith('.zip')]
  need(len(files)==2)
  for f in files:
   with zipfile.ZipFile(root/f)as z:
    items={k:[len(z.read(k)),sha(z.read(k))]for k in z.namelist()}
    need(len(items)==len(z.infolist()))
    if f.endswith('SOURCE_INPUTS.zip'):
     need(items=={x['context']+'/'+x['path']:[x['bytes'],x['sha256']]for x in frozen['files']})
    else:need(items==read('members'))
 return dict(source_head=run['mains'][1],historical_run=ci['run_id'],historical_ci_head=ci['head_sha'],archived_sections=8,controlled_checkouts=4,lane=8,legacy=12,original_tests_on_current_passed=1,updated_tests_on_current_passed=2,real_windows=False,production=False)
if __name__=='__main__':
 need(len(sys.argv)<=2)
 print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)==2 else None),sort_keys=True,indent=2))