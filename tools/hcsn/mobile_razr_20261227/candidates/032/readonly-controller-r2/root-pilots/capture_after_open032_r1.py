from pathlib import Path
import hashlib,json,os,stat,subprocess,sys
entry=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py')
session=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1')
out=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/operator-capture-after-open-r1')
b=entry.read_bytes();s=entry.lstat()
assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and entry.resolve()==entry and len(b)==48547 and hashlib.sha256(b).hexdigest()=='ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f'
out.mkdir(mode=0o700,exist_ok=False)
argv=[sys.executable,'-B',str(entry),'capture','--session',str(session)]
(out/'ARGV.json').write_text(json.dumps(argv)+'\n')
with (out/'stdout.json').open('xb') as so,(out/'stderr.txt').open('xb')as se:
 p=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se,timeout=180)
 so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
raw=(out/'stdout.json').read_bytes();value=json.loads(raw)
ref={'path':str(out/'stdout.json'),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
print(json.dumps({'source_stdout':ref,'exit_code':p.returncode,'passed':value.get('passed'),'error':value.get('error'),'traceback':value.get('traceback'),'inspection':value.get('inspection'),'readonly':value.get('readonly'),'state':value.get('state')},ensure_ascii=False),flush=True)
raise SystemExit(p.returncode)
