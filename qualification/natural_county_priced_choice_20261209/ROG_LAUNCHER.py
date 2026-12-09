from pathlib import Path
import hashlib,json,os,subprocess,sys,time,shutil
r=Path('/home/qian-qi/.local/share/hepta-cell-audit-043f');p=r/'natural-county-choice-v1';source=p/'cloud_source_v2.py';assert hashlib.sha256(source.read_bytes()).hexdigest()=='da2ab2a4818aa4f416a2ef1fd9adfa7a97671887e3ca311ee4f7b473fa777e8d';out=p/'rog-cpu-v2';out.mkdir(exist_ok=True);records=[]
def do(label,argv,cwd,timeout):
 begin=time.monotonic();s=subprocess.run(list(map(str,argv)),cwd=cwd,capture_output=True,timeout=timeout);(out/(label+'.stdout')).write_bytes(s.stdout);(out/(label+'.stderr')).write_bytes(s.stderr);records.append(dict(label=label,argv=list(map(str,argv)),exit=s.returncode,seconds=time.monotonic()-begin));(out/'phases.json').write_text(json.dumps(records,indent=2));print(label,s.returncode,records[-1]['seconds'],flush=True);return s
candidates=[]
for pat in ('*/venv','*/.venv','*/*/venv','*/*/.venv','*/*/numpy-venv','*/env','*/*/env'):
 for v in r.glob(pat):
  if (v/'bin/python').is_file() and any(v.glob('lib/python*/site-packages/numpy-2.3.5.dist-info/METADATA')): candidates.append(v/'bin/python')
runner=candidates[0] if candidates else None
if runner is None:
 py=shutil.which('python3.12') or shutil.which('python3.11') or sys.executable;venv=p/'numpy-venv';do('create-env',[py,'-m','venv',venv],p,60).check_returncode();runner=venv/'bin/python';do('install-effective-numpy',[runner,'-m','pip','install','--disable-pip-version-check','--no-deps','--retries','1','--timeout','25','numpy==2.3.5'],p,160).check_returncode()
probe=do('python-numpy-id',[runner,'-c','import numpy,sys;print(sys.version, numpy.__version__);assert numpy.__version__==\"2.3.5\"'],p,30);probe.check_returncode();print('runner',runner,probe.stdout.decode().strip(),flush=True)
with (out/'EXPERIMENT_STARTED').open('x') as f:f.write(str(time.time()))
final=do('frozen-cpu-experiment',[runner,source],out,360);final.check_returncode();q=json.loads((out/'report.json').read_text());d={x.name:{'n':x.stat().st_size,'sha256':hashlib.sha256(x.read_bytes()).hexdigest()} for x in (out/'report.json',out/'originals.tar.gz')};print('status',q['status'],q.get('error'),q.get('wall_seconds'),json.dumps(d),flush=True);assert q['status']=='passed'
