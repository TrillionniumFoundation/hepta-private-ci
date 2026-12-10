import sys,json,hashlib,os,time,subprocess,shutil
from pathlib import Path
import xml.etree.ElementTree as ET
B=Path(__file__).resolve().parent;S=B/'source';n=sys.argv[1];D=B/('native-'+n);D.mkdir(mode=0o700)
plan=json.loads((B/'RESEARCH_PLAN.v1.json').read_text());raw=json.loads((B/('SOURCE_AND_COMMAND.'+n+'.json')).read_text())
def hf(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,j):p.write_text(json.dumps(j,indent=2)+'\n')
for f in raw['files']:assert hf(S/f['path'])==f['sha256'],f
old=json.loads((B.parent/'preapproved-neuron-delivery-v1/native-v2/command.json').read_text())
env=old['environment'].copy();env['TMPDIR']='/home/qian-qi/hci5c043f';Path(env['TMPDIR']).mkdir(exist_ok=True,mode=0o700)
cmd=[old['command'][0],'test','-p','codex-hepta-infer-worker-host','--lib','--bin','hepta-infer-worker','--test','final_use_process','-E',' | '.join('test(='+x+')' for x in raw['test_names']),'--test-threads','1','--retries','0','--success-output','immediate']
cwd=S/'codex-rs';junit=cwd/'target/nextest/local/junit.xml'
if junit.exists():shutil.copy2(junit,D/'prior-junit.xml');junit.unlink()
meta=dict(environment=env,command=cmd,cwd=str(cwd),expected_names=raw['test_names'],source_manifest_sha256=hf(B/('SOURCE_AND_COMMAND.'+n+'.json')),plan_sha256=hf(B/'RESEARCH_PLAN.v1.json'),started_ns=time.time_ns())
save(D/'start.json',meta);t=time.monotonic()
with (D/'stdout').open('wb') as a,(D/'stderr').open('wb') as b:r=subprocess.run(cmd,cwd=cwd,env=dict(os.environ,**env),stdout=a,stderr=b)
meta.update(exit_code=r.returncode,seconds=time.monotonic()-t,stdout_sha256=hf(D/'stdout'),stderr_sha256=hf(D/'stderr'),junit_exists=junit.is_file())
if junit.is_file():
 shutil.copy2(junit,D/'junit.xml');root=ET.parse(junit);cases=list(root.iter('testcase'));obs=[x.attrib['name'] for x in cases];meta.update(observed=obs,missing=sorted(set(raw['test_names'])-set(obs)),extra=sorted(set(obs)-set(raw['test_names'])),not_passed=[x.attrib['name'] for x in cases if any(k.tag in ('failure','error','skipped') for k in x)],junit_sha256=hf(junit))
save(D/'command.json',meta)
print(json.dumps({k:meta.get(k) for k in ('exit_code','seconds','junit_exists','observed','missing','extra','not_passed')}))
if r.returncode:sys.exit(r.returncode)
assert len(meta['observed'])==len(raw['test_names']) and not(meta['missing'] or meta['extra'] or meta['not_passed'])
