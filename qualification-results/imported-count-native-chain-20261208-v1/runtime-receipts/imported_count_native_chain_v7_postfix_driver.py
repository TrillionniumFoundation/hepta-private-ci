from pathlib import Path
import json,hashlib,subprocess,os,time,sys,base64
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
gate=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v7')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-postfix-20261208-v7')
assert json.loads((gate/'RESULT.json').read_text())['result']=='PASS'
before=json.loads((gate/'SOURCE-AFTER.json').read_text())
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==s for n,s in before.items())
out.mkdir(mode=0o700)
original={n:(root/n).read_bytes() for n in before}
(out/'SOURCE-BEFORE.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
env=os.environ.copy();env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true')
commands=[['/home/qian-qi/.cargo/bin/just','fix','-p','codex-hepta-agentd'],['/home/qian-qi/.cargo/bin/just','fix','-p','codex-hepta-learning-artifacts'],['/home/qian-qi/.cargo/bin/just','fmt']]
records=[]
for i,argv in enumerate(commands):
 start=time.perf_counter_ns()
 with (out/f'COMMAND-{i}.stdout').open('xb') as stdout,(out/f'COMMAND-{i}.stderr').open('xb') as stderr:
  p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 record={'argv':argv,'returncode':p.returncode,'wall_ns':time.perf_counter_ns()-start}
 records.append(record);(out/f'COMMAND-{i}.json').write_text(json.dumps(record,sort_keys=True)+'\n');print(json.dumps(record),flush=True)
 if p.returncode:break
after={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in before}
changed=[]
for n in before:
 if before[n]==after[n]:continue
 b=(root/n).read_bytes();entry={'name':n,'pre':before[n],'post':after[n],'bytes':len(b),'data_base64':base64.b64encode(b).decode()}
 changed.append(entry)
 for label,data in [('before',original[n]),('after',b)]:
  path=out/label/n;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
(out/'CHANGED.json').write_text(json.dumps(changed,sort_keys=True)+'\n')
(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
result={'schema':'hepta.native-count-postfix.v1','commands':records,'changed':[{k:v for k,v in c.items() if k!='data_base64'} for c in changed],'source_files':len(before),'tests_after_fix_or_fmt':0,'result':'PASS' if len(records)==3 and all(r['returncode']==0 for r in records) else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result),flush=True)
sys.exit(0 if result['result']=='PASS' else 1)
