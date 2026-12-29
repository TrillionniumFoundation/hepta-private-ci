"""Optional source reconciliation. Supply the local parent of the six phase folders."""
from pathlib import Path
import hashlib, base64, csv, io, json, lzma, re, sys, zipfile, zlib
from runpy import run_path
pin=lambda b:hashlib.sha256(b).hexdigest()
def check(ok,label):
 if not ok:raise ValueError(label)

def archive(n):
 return zipfile.ZipFile(source_zip(str(n)))
def take(n,k):
 z=archive(n)
 sums={ln.split()[1].removeprefix('./').removeprefix('*'):ln.split()[0] for ln in z.read('SHA256SUMS').decode().splitlines()}
 b=z.read(k)
 check(sums[k]==pin(b),'inner file '+k)
 return b
def table(n,k):
 return list(csv.DictReader(io.StringIO(take(n,k+'.csv').decode())))
def obj(n,k):
 return json.loads(take(n,k+'.json'))
def capsule():
 value=lzma.decompress(base64.b64decode(b''.join(take(223,'capture-%d.xz64'%i).strip() for i in range(1,5)),validate=True))
 idx=obj(223,'capture')
 check(pin(value)==idx['sha256'],'capsule')
 data=json.loads(value)
 check({k:pin(v.encode())for k,v in data.items()}==idx['files'],'files')
 return data
def native_rows(data,name):
 s=json.loads(data[name+'.receipt.json'])['output']
 rc,codes,length,digest,z=re.search(r'^terminal (\d+) (\[[^\n]+\]) (\d+) (\w+)\n([^\n]+)$',s,re.M).groups()
 payload=zlib.decompress(base64.b64decode(z))
 check(int(length)==len(payload) and pin(payload)==digest,'native receipt')
 return [json.loads(x)for x in payload.splitlines()]

def source_zip(key):
 return archive_root/archives[key]['folder']/'replay.zip'
archives={"211":{"folder":"phase_211_persistent_second_volume","sha256":"dbc8715766ad6b8b0f07e1a6bc0252c20d070c5e9e8a6589070fa4ec16a768fd","git":"f39de909975e19e6ca180c942a303cfc5ca6e7f6"},"215":{"folder":"phase_215_split_commit","sha256":"e6da5ff368210e7309b5631807780e0db19fd39a34913148ce3af535fdf61c01","git":"d27d4e96812198a78bc03dd01f4fca555f8d19a8"},"223":{"folder":"phase_223_durable_latency","sha256":"8a0abeaa5bb0cc3358b563594e0baea95a3882cb6578ec1a7ab3c91a3edb6159","git":"f8e5c164984cc1a3b950e660ca6971e6683a7050"},"225":{"folder":"phase_225_243_full_feature","sha256":"8e3e9885e1ebf4153f3e6c3d981e2a616365c8d2e08ab6a0249b4b1f96007b76","git":"ed06744b39b5d40370822175ec0d74c817e4f114"},"238":{"folder":"phase_238_native_persistence","sha256":"eb9c4efc036449fa5a3a7eb5b414536130af936dbdbabc72cfe9fdbb07d03636","git":"7fc6227fa1797bc592f0da03865f87f5238acfbb"},"2101":{"folder":"phase_210_client_directory","sha256":"21309d5d2f0889e3b5b5a2c3c1b462fddbaeec9d569bcd2fe30b2b4bba7c137e","git":"ee4ebb4f885cd680bbcb148e815c1557cd1f8326"}}

from hashlib import sha1
import functools
archive=functools.cache(archive)
def blob(b): return sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def shrink(row,keys):
 return {k:row[k]for k in keys.split()}
def load337():
 data={'archives':archives,'commit':obj(211,'published210')['dest'],'tree':obj(211,'published210')['tree']}
 for key,m in archives.items():
  n=int(key)
  b=source_zip(key).read_bytes()
  check(pin(b)==m['sha256'] and blob(b)==m['git'],'archive')
  m['manifest']=pin(archive(n).read('SHA256SUMS'))
  check(archive(n).testzip()is None,'CRC')
 result210=obj(2101,'result')
 identity211=obj(211,'result')['identity']
 result215=obj(215,'result')
 result223=obj(223,'result')
 hosts=result223['by_host']
 check(obj(225,'result')['commit']==obj(211,'result')['source']==data['commit'],'source')
 check(result210['tree']==identity211['tree']==result215['public_tree']==result223['tree']==data['tree'],'tree')
 check(result210['roster']==identity211['roster']==result215['roster']==result223['roster'],'rosters')
 data['roster']=result210['roster']
 data['source']={}
 data['blobs']={}
 for name,h in obj(211,'published210')['files']:
  f=name.split('/')[-1]
  if f not in ('tests.rs','transport.rs','directory.rs','CELL_PROVIDER_DISCOVERY_DEV_V1.md'):continue
  b=take(2101,'new_'+f)
  check(blob(b)==h and result210['sources'][name][1:]==[h,pin(b)],f)
  if f.endswith('.rs'):check(take(211,'new_'+f)==b,'211 source')
  data['source'][f]=b.decode()
  data['blobs'][name]=[h,pin(b)]
 data['images']={'210-rog':result210['executable'],'211-ai395':identity211['exe'],'215-ai395':result215['original_binary'],'223-ai395':hosts['ai395']['image'],'223-desktop':hosts['desktop']['image']}
 evidence=[]
 def add(group,label,tcp,log,rc,ns,digest,exe,argv=None):
  check(pin(log.encode())==digest and data['images'][group]==exe,group+' '+label)
  pids={}
  log=re.sub(r'(?<=pid=)\d+',lambda m:'P'+str(pids.setdefault(m[0],len(pids)+1)),log)
  log=re.sub(r'\(\d+\) panicked at','(thread) panicked at',log)
  check(not re.search(r'/(home|var/tmp|tmp|root)/|(?:[0-9]{1,3}\.){3}\d+:',log),'unsafe local paths')
  evidence.append(dict(group=group,label=label,tcp=tcp,log=log,rc=rc,elapsed_ns=ns,log_sha256=digest,binary=exe,argv=argv,normalized_sha256=pin(log.encode())))
 for n,group in [(2101,'210-rog'),(211,'211-ai395'),(215,'215-ai395')]:
  for batch in (['run','reverse']if n==215 else ['run']):
   text=obj(n,batch+'.receipt')['output']
   for label,status,ns,h,b in re.findall(r'^native (\S+) (\d+) (\d+) (\w+) (\S+)$',text,re.M):
    if not re.fullmatch(('(?:R-)?A-'if n==215 else '')+'tcp-[234]',label):continue
    raw=zlib.decompress(base64.b64decode(b,validate=True))
    x=json.loads(raw)
    check(pin(raw)==h and x['rc']==int(status) and x['elapsed_ns']==int(ns)and x['label']==label and not x.get('builtin_trace',False),'native')
    check(x['log_sha256']==x['raw_sha256'],'unmodified native receipt')
    add(group,label,int(label[-1]),x['log'],x['rc'],x['elapsed_ns'],x['log_sha256'],x['binary'],x['argv'])
 data223=capsule()
 check(data223['prior211.csv'].encode()==take(211,'comparisons.csv')and data223['prior215.csv'].encode()==take(215,'runs.csv'),'ingress')
 for host,script in [('ai395','native'),('desktop','desknative')]:
  for x in native_rows(data223,script):
   if not re.fullmatch('tcp[234]',x['name']):continue
   label=host+'-native-'+x['label']
   orig,=[v for v in table(223,'native')if v['case']==label]
   check(orig['log_sha256']==x['log_sha256'] and int(orig['elapsed_ns'])==x['elapsed_ns']and int(orig['exit'])==x['rc'],'223 native')
   add('223-'+host,label,int(x['name'][-1]),x['log'],x['rc'],x['elapsed_ns'],x['log_sha256'],x['binary'],x['argv'])
 rec=json.loads(zlib.decompress(base64.b64decode(take(225,'record.zb64'))))
 check(obj(225,'result')['tree']==data['tree'],'225 tree')
 selected=[json.loads(x)for x in rec['selected']['body'].splitlines()]
 for a in table(238,'current225')[:3]:
  idx=a['index'];v=rec[idx]
  check(v['before_hash']==a['log_sha256'] and not v['redactions'],'225 raw')
  data['images'].setdefault('225-desktop',a['executable'])
  add('225-desktop',idx,int(idx)-5,v['body'],int(a['code']),int(a['elapsed_ns']),a['log_sha256'],a['executable'])
  evidence[-1]['selection']=selected[int(idx)]
  evidence[-1]['sites']=a['sites']
 data['cases']=evidence
 data['instrumented']={k:[a for a in table(215,k) if re.fullmatch(r'(?:R-)?[BC]-tcp-[234](?:#[12])?',a['case'])]for k in ('runs','services','transactions','exchanges')}
 data['instrumented']['tree']=result215['instrumented_tree']
 data['instrumented']['binary']=result215['timing_binary']
 data['frames']={}
 for n,k,group,field in [(2101,'exchanges','210-rog','label'),(211,'exchanges','211-ai395','case'),(215,'exchanges','215-ai395','case'),(223,'exchanges','223-ai395','case'),(223,'exchanges','223-desktop','case'),(238,'discovery225','225-desktop','index')]:
  tbl=table(n,k)
  for x in evidence:
   if x['group']!=group:continue
   data['frames'][group+'/'+x['label']]=[[a['ordinal'],a['kind'],a.get('last_stage',a.get('stage')),a['elapsed_ns'],a['received_bytes'],a.get('failure',a.get('error'))]for a in tbl if a[field]==x['label']]
 data['services']=[a for a in table(223,'services')if 'cold' not in a['case']]
 data['syncs']=[shrink(a,'case kind ordinal journal_1_ns parent_ns journal_2_ns main_ns sync_sum_ns commit_ns')for a in table(223,'syncs')if 'cold'not in a['case']]
 data['more']=[shrink(a,'case host arm exit elapsed_ns acks queries query_ok log_sha256')for a in table(223,'runs')if a['fixture']=='tcp2']
 data['more']+=[dict(arm=a['stage'],**shrink(a,'case host exit elapsed_ns acks queries query_ok log_sha256'))for a in table(223,'pairs')]
 data['moreframes']=[a for a in table(223,'exchanges') if a['case']in {v['case']for v in data['more']}]
 return data

if __name__=='__main__':
 if len(sys.argv)!=2:raise SystemExit('Supply the local directory containing the six phase folders.')
 archive_root=Path(sys.argv[1])
 v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
 current=v['load']()
 v['render'](current)
 current.pop('local')
 check(load337()==current,'source comparison')
 print('OK six committed ZIP files. Local 331 extracts checked against their own manifest only.')
