from pathlib import Path
import base64,json,zlib,hashlib,re
D=Path(__file__).resolve().parent
def need(v,t):
 if not v:raise ValueError(t)
def sha(x):
 return hashlib.sha256(x.encode()if isinstance(x,str)else x).hexdigest()
def summary(x):
 return sha(json.dumps(x,sort_keys=True,separators=(',',':')))
def raw(p):return (D/p).read_bytes()
def obj(p):return json.loads(raw(p))
def receipt(name):
 r=obj('desktop-s'+name+'-succeeded.json')
 need(r['state']=='succeeded'and r['exit']==0 and r['tag']=='s'+name,'job')
 return r['output']
def build():
 inv=obj('verified.json')
 origin=obj('select154-published.json')
 need(origin['tree']==inv['tree'] and origin['dest']==origin['after']==inv['commit']=='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24','source')
 log=receipt('155all')
 need('complete '+inv['tree']in log and 'ELFs 90520 '+sha(raw('verified.json'))+' 389 2782484968'in log,'elf receipt')
 need(sha(raw('projection.json'))=='4a4f3687781bc083bbb61403e2142349640e2c46b2a3a9bf2748cb45c955925b','contract')
 p=obj('projection.json')
 need(inv['inputs']==summary(sorted(p['all_targets'])) and len(p['members'])==26,'targets')
 need(inv['provider']=='025d702440db4b11d6a1b482bd50a43a8bc4cf018fc907b9d149f3aa64a2e58a' and 'provider OpenSSL 3.5.9 ' in log,'provider')
 need(inv['ledger']==sha(raw('ledger.jsonl')),'ledger')
 pre=[json.loads(x)for x in raw('execution.jsonl').splitlines()]
 need([v['label']for v in pre]==['dev','staged','meta']and all(v['exit']==0 and v['sha256']in log for v in pre),'preflight')
 steps=[json.loads(x)for x in raw('ledger.jsonl').splitlines()]
 need([s['phase']for s in steps]==['check','build','tests'],'sequence')
 for row in steps:
  k=row['phase']
  need(row['last']=={'reason':'build-finished','success':True}and row['rc']==0 and row['records'] in log,'compile')
  need({'--offline','--locked','--workspace','--all-features'}<=set(row['command']),'flags')
  need(('--no-run'in row['command'])==(k=='tests'),'mode')
  pr=p['expected'][k]
  need(inv['profiles'][k]==dict(count=pr['rows'],digest=pr['expected_sha256'],test=pr['profile_test']),'profile')
 h=inv['harness']
 need(len(h)==inv['elf_count']==p['full_test_count']==389 and sum(x['bytes']for x in h.values())==inv['harness_bytes']==2782484968,'inventory')
 need(summary(sorted(v['target']for v in h.values()))==p['full_test_sha256'],'identity')
 need(len({tuple(i['target'])for i in h.values()})==len(h)and all(re.fullmatch('[a-f0-9]{64}',v['sha256']) and v['bytes']>0 for v in h.values()),'unique')
 need(inv['production_activation']is False and inv['tests_run']==0,'separation')
 return inv
def readback():
 b=raw('replay.zb64')
 need(sha(b)in receipt('195evidence'),'raw evidence')
 d=json.loads(zlib.decompress(base64.b64decode(b,validate=True)))
 need(sha(d['results'])in receipt('195run'),'run')
 return json.loads(d['results']),d['logs']
def check(inv,r,logs):
 need(r['commit']==inv['commit'] and r['tree']==inv['tree']and r['inventory']==sha(raw('verified.json'))and r['production']is False,'test pin')
 rec=r['records']
 need(len(rec)==len(logs)==18 and {row['tag']for row in rec}==set(logs),'calls')
 harness={tuple(i['target']):i['sha256']for i in inv['harness'].values()}
 roster={}
 for row in rec:
  t=row['tag'];b=logs[t]
  need(row['exe']==harness[tuple(row['target'])],'object pin')
  need(row['sha256']==sha(b)and row['size']==len(b.encode()),'receipt bytes '+t)
  if t.startswith(('normal-','ignored-')):
   need(row['code']==0 and row['argv'][:3]==['--list','--format','terse'],'list')
   roster[t]=b.splitlines()
 need(len(roster)==8 and len(r['tests'])==len(r['status'])==10,'roster')
 codes={}
 for tag,crate,target,case in r['tests']:
  [row]=[v for v in rec if v['tag']==tag]
  need(row['target'][0]==crate and row['target'][2]==target,'crate')
  need(roster['normal-'+target].count(case+': test')==1,'present')
  ignored=case+': test'in roster['ignored-'+target]
  need(ignored==r['roster'][tag]==(tag=='ext4-1'),'ignore')
  need(row['argv']==['--exact',case,'--test-threads=1','--nocapture']+(['--ignored']if ignored else[]),'selection')
  b=logs[tag];code=row['code']
  need(b.count('running 1 test')==1 and case in b and code in (0,101)and b.count('test result: ')==1,'count')
  need(('test result: ok. 1 passed;'in b)==(code==0)and ('test result: FAILED. 0 passed; 1 failed;'in b)==(code==101),'exit')
  codes[tag]=code
 need(codes==r['status'],'record')
 return dict(commit=inv['commit'],tree=inv['tree'],programs=inv['elf_count'],bytes=inv['harness_bytes'],commands=len(rec),tests=len(codes),statuses=codes,production=False)
if __name__=='__main__':
 import sys
 v=build()
 if '--inventory'in sys.argv:print('inventory',v['elf_count'],v['harness_bytes'])
 else:print(json.dumps(check(v,*readback()),sort_keys=True,indent=2))
