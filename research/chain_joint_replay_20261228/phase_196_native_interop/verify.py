from pathlib import Path
import json,zlib,base64,hashlib,re,collections
D=Path(__file__).resolve().parent
def need(x,k):
 if not x:raise ValueError(k)
def raw(n):return (D/n).read_bytes()
def obj(n):return json.loads(raw(n))
def sha(v):return hashlib.sha256(v.encode() if isinstance(v,str)else v).hexdigest()
def receipt(tag,failed=False):
 state='failed'if failed else'succeeded'
 data=obj('desktop-s196'+tag+'-'+state+'.json')
 need(data['state']==state and data['tag']=='s196'+tag and data['exit']==int(failed),'state')
 return data['output']
def inputs():
 need(sha(raw('verified.json'))=='fdab6e1cba12b328b0c6b23c1052047a191c1fbaa6ec96c3083ad2053dec1ccb','inventory')
 inv=obj('verified.json')
 need(inv['elf_count']==389 and inv['commit']=='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24','build')
 need(sha(raw('cases.json'))=='7766eb86f3842df3019f8644f69f8467f3fe89590501bf6ea676306451702431','scope')
 old=receipt('native',True)
 need('FileExistsError:'in old and 'begin 'not in old,'retained')
 roster=obj('roster.json')
 text=receipt('list')
 need(f"complete 15773 {sha(raw('roster.json'))} 26" in text and len(roster)==26 and text.count('roster ')==52,'lists')
 for name,a in roster.items():
  test=inv['harness'][a['exe']]
  need(test['target']==[a['crate'],'test',name] and test['sha256']==a['sha256'],'exe')
  for kind in ['all','ignored']:
   row=a[kind]
   need(f'roster {name} {kind} {len(row.splitlines())} {sha(row)}' in text,'listed')
  need(set(a['ignored'].splitlines())<=set(a['all'].splitlines()),'subset')
 v=raw('selected.zb64')
 need('selected 7152 '+sha(v)in receipt('cap'),'capture')
 d=json.loads(zlib.decompress(base64.b64decode(v,validate=True)))
 r=d['records']
 s=receipt('resume')
 need(f'terminal {len(r)} {sha(r)} 23 28'in s,'receipt')
 need(s.count(f"tree {inv['tree']} 5694 36222")==2 and s.count('status ')==28,'postflight')
 return s,roster,obj('cases.json'),[json.loads(t) for t in r.splitlines()],d['logs']
def check(s,roster,tests,rows,logs):
 need(len(tests)==len(rows)==len(logs)==28 and len({(n,k)for n,k,_ in tests})==28,'count')
 failed=[]
 for i,((name,case,ignored),row)in enumerate(zip(tests,rows,strict=True)):
  need(row['index']==i and [row['name'],row['case'],row['ignored']]==[name,case,ignored],'selection')
  n=roster[name]
  need(row['exe_hash']==n['sha256'] and case+': test'in n['all'].splitlines() and (case+': test'in n['ignored'].splitlines())==bool(ignored),'harness')
  log=logs[str(i)]
  need(sha(log)==row['sha256'] and len(log.encode())==row['bytes'] and case in log,'log')
  need(log.count('running 1 test')==1 and row['elapsed_ns']>0,'run')
  ok=row['code']==0 and log.count('test result: ok. 1 passed;')==1
  need(row['passed'] is ok and (ok or row['code']==101 and 'test result: FAILED. 0 passed; 1 failed;' in log),'pass')
  need(f"status {i} {row['code']} {ok} {row['bytes']} {row['sha256']}" in s,'outcome')
  if not ok:failed.append(i)
 need(failed==[23,24,25,26,27]and [i for i,v in enumerate(tests) if v[-1]]==[20],'distribution')
 for i,terms in enumerate([['request_read','PQ_NETWORK_DEADLINE'],['WouldBlock','os error 11'],['support.rs:149'],['PQ_WITNESS_DEADLINE','ConnectionReset'],['request_dispatch','PQ_NETWORK_DEADLINE','UnexpectedEof']],23):
  need(all(v in logs[str(i)] for v in terms),'observation')
 return dict(passed=len(rows)-len(failed),failed=failed,executables=len({x[0]for x in tests}),all_rosters=sum(len(a['all'].splitlines())for a in roster.values()),ignored=sum(len(a['ignored'].splitlines())for a in roster.values()),production=False)
if __name__=='__main__':print(json.dumps(check(*inputs()),sort_keys=True))
