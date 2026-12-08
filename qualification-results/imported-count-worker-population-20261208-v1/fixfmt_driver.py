from pathlib import Path
import subprocess,hashlib,json,os,time,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-worker-population-gate-20261208-v5')
assert json.loads((out/'RESULT.json').read_text())['result']=='PASS'
pre=json.loads((out/'SOURCE-AFTER.json').read_text())
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==s for n,s in pre.items())
env=os.environ.copy();env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true')
records=[]
for name,argv in [('FIX',['/home/qian-qi/.cargo/bin/just','fix','-p','codex-hepta-agentd']),('FMT',['/home/qian-qi/.cargo/bin/just','fmt'])]:
 began=time.perf_counter_ns()
 with (out/(name+'.stdout')).open('xb') as stdout,(out/(name+'.stderr')).open('xb') as stderr:
  p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 r={'argv':argv,'returncode':p.returncode,'wall_ns':time.perf_counter_ns()-began}
 (out/(name+'.json')).write_text(json.dumps(r,sort_keys=True)+'\n');print(json.dumps(r),flush=True);records.append(r)
 current={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in pre}
 (out/('SOURCE-AFTER-'+name+'.json')).write_text(json.dumps(current,sort_keys=True,indent=2)+'\n')
 changed=[n for n in pre if current[n]!=pre[n]]
 print(json.dumps({'stage':name,'changed_source':changed}),flush=True)
 if p.returncode:sys.exit(p.returncode)
for p in (out/'as-tested').rglob('*'):
 if p.is_file():
  relative=p.relative_to(out/'as-tested');dest=out/'post-format'/relative;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((root/relative).read_bytes())
print(json.dumps({'result':'FORMATTED','tests_after_format':0,'commands':records}),flush=True)


