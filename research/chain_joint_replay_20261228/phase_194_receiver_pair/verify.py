"""Replay receipts as data, without importing or running any archived script."""
from pathlib import Path
import json,hashlib,re,zlib,base64
here=Path(__file__).resolve().parent
def need(v,label):
 if not v:raise ValueError(label)
def sha(b):return hashlib.sha256(b if type(b)is bytes else b.encode()).hexdigest()
def load():
 b=(here/'evidence.zb64').read_bytes()
 need(sha(b)=='1f7b1277c07373789988083e294d0b878260d1c4b41d991c54c86bc2798d630b','archive')
 return json.loads(zlib.decompress(base64.b64decode(b,validate=True)))
def verify(d):
 def obj(n):return json.loads(d[n])
 def event(k,successful=True):
  ev=obj('logs/rog-s194'+k+('-succeeded'if successful else'-failed')+'.json')
  need(ev['exit']==(0 if successful else 1) and ev['tag']=='s194'+k,k)
  return ev['output']
 pub=obj('replica188-published.json');host=obj('normal185-published.json')
 need(host['dest']==host['after']=='cdd4717203fa61fa8e0400eb6accf547bbf700a3','host')
 need(pub['dest']==pub['after']=='b8268b81d86139bd6705a12b55c90f46d3f359a9','receiver')
 old=obj('compat166/replica-cli_only_166-raw.json')
 reg=obj('compat166/registry.json')
 need(len(reg)==90 and sum(i[0]for i in reg.values())==4735,'dependency count')
 need('independent compiler output serde_json'in event('cli',False),'prior failure')
 need('AssertionError: b04_ordinary-'in event('normal',False),'missing binary')
 for k in ('registry','compare'):need(sha(d['compat166/registry.json'])in event(k),'registry')
 name='bridge194/archives194.json';libs=obj(name)
 need(sha(d[name])in event('compare')and len(libs)==4,'libraries')
 count=different=0
 for name,v in libs.items():
  a,b=v['members'];need(set(a)==set(b),'members')
  delta=[k for k in a if a[k]!=b[k]]
  need(delta==v['different']==(['lib.rmeta']if name.startswith(('libserde_json','libtrnm_'))else[]),'member difference')
  need(all(x in event(e,i==1)for i,(e,x)in enumerate(zip(('cli','second'),v['whole']))),'independent observations')
  count+=len(a);different+=len(delta)
 need(count==31 and different==2,'member counts')
 calibs=[];helpers=[];bundle=event('pair')
 for i,side in enumerate(('first','second')):
  root='bridge194/'+side+'/'
  for name in ('built.json','exchange106.py','verify106.py','relay106.py','cli_only_194-raw.json','cli_only_194-verified.json'):
   need(sha(d[root+name])in bundle,name)
  b=obj(root+'built.json');cal=obj(root+'cli_only_194-raw.json');q=obj(root+'cli_only_194-verified.json')
  need(b['tree']==pub['tree']==q['tree']and b['source']==pub['dest']==q['source'],'identity')
  need(b['features']==['default','pq-native-openssl']and not q['production'] and not q['external_adoption'],'development')
  need(q['cli_exit_zeros']==13 and q['bootstrap_exit_zero']and q['task_depth']==0 and q['prefix_depth']==1 and not q['relay_bindings_checked'],'calibration')
  need(set(b['libraries'])==set(libs)and all(b['libraries'][k]['sha256']==v['whole'][i]for k,v in libs.items()),'link')
  need(b['cli']['sha256']==q['cli_sha256']=='bf5496370580b5dd4956cf777deea0d462579a1b1cc5ca95b3eb5ade0a97e9f3','cli pin')
  need(b['helper']['sha256']in bundle,'helper')
  helpers.append(b['helper']['sha256'])
  need(set(cal)==set(old)and len(cal)==14,'closed set')
  for k,(p,out)in cal.items():
   e=json.loads(p)
   need(e['exit']==0 and e['receiver_source']==pub['dest']and e['fixture_source']==q['fixture_source']=='878b8f9bbdd03b642ff9745283126232fa83210e','process')
   if k=='bootstrap.json':need(json.loads(out)==dict(json.loads(old[k][1]),source=pub['dest']),'init')
   else:need(out==old[k][1],'observable bytes')
  calibs.append((cal,q))
 need(helpers[0]!=helpers[1],'distinct helpers')
 cal,q=calibs[0]
 key='bridge194/first/linked194.json'
 v=obj(key);prev=obj('normalbuild185/linked185.json');caller=v['caller']
 need(sha(d[key])in event('capture') and sha(caller)in event('restored'),'capture')
 need('restored b04_ordinary-b45df9b484a6363c 134872352 3ee2b03041213d0535e5556feebfac00d7dcef0edc1b9afc8806b74de469b522'in event('restored'),'restored')
 need(v['calibrated_outputs']=={k:[sha(x),sha(y)]for k,(x,y)in cal.items()},'linked')
 need(json.loads(v['verified'])==dict(q,relay_bindings_checked=True),'bridge')
 need(json.loads(v['cold'])==[dict(name=n,bytes=1904,sha256=sha(cal['after-'+n+'.json'][1]),active_depth=h)for n,h in [('prefix',1),('task',0)]],'depth')
 r=json.loads(v['report']);session=r['session_tag'];prior=json.loads(prev['report'])
 need(session!=prior['session_tag'] and re.fullmatch('[a-f0-9]{64}',session),'session')
 def bind(prefix,args):return sha(prefix+chr(0)+session+args)
 def t(i):return cal[f'task-{i}.json'][1]
 a=bind('B04_NEXT',t(3));c=bind('B04_RESUME',a+'3'+t(5));z=bind('B04_FINISH',c+t(6))
 need(r==dict(prior,session_tag=session,next_binding=a,resume_binding=c,response_binding=z),'replay')
 need(r['outputs']==[dict(index=i,action='submit'if i==1 else 'packet-status',bytes=len(t(i).encode()),sha256=sha(t(i))) for i in range(7)],'rows')
 def rows(x):return [s for s in x.splitlines()if 'B04_'in s]
 x=rows(caller);y=rows(prev['caller'])
 diff=[i for i,(s,u)in enumerate(zip(x,y,strict=True))if s!=u]
 need(len(x)==63 and len(diff)==1 and all(re.sub('remaining_ms=[0-9]+$','',s)==re.sub('remaining_ms=[0-9]+$','',u)for s,u in zip(x,y)),'stage delta')
 need('test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 27 filtered out; finished in 307.66s'in caller,'result')
 need(any(s.startswith('B04_FIFTH_REVOKED ')and 'source_denied=true'in s for s in x),'denial')
 return dict(receiver=pub['dest'],hepta=host['dest'],fixture=q['fixture_source'],packages=len(reg),members_compared=count,member_changes=different,calibrations=2,cli_per_run=13,init_per_run=1,ordinary_runs=1,unchanged_markers=62,marker_index_changed=diff[0],seconds=307.66,bindings=3,external_adoption=False,production=False,task_depth=0)
if __name__=='__main__':print(json.dumps(verify(load()),sort_keys=True,indent=2))
