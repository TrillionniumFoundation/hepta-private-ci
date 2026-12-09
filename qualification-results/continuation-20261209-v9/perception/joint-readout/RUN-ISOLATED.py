"""Fit baseline and joint candidates with no mounted test targets or repository tree."""
import hashlib,json,os,pathlib,subprocess,sys
from pathlib import Path
p=Path.cwd(); ret=json.load(sys.stdin); inputs=p/'inputs'
def digest(b):return hashlib.sha256(b).hexdigest()
for entry in ret:
    dest=Path(entry['target'])
    assert dest.parent==inputs
    if len(entry['parts'])>1 and not dest.exists():
        with dest.open('xb') as out:
            for f in entry['parts']:out.write(Path(f).read_bytes())
    assert dest.stat().st_size==entry['size'] and digest(dest.read_bytes())==entry['sha256']
m=json.loads((inputs/'MANIFEST.json').read_bytes());assert digest((inputs/'FEATURE-INPUTS.json').read_bytes())==m['public']
cmd=['/usr/bin/bwrap','--die-with-parent','--unshare-user','--unshare-pid','--unshare-net','--unshare-ipc','--unshare-uts','--clearenv','--ro-bind','/usr','/usr','--dev','/dev','--tmpfs','/tmp','--dir','/code','--dir','/input','--bind',str(p/'trained'),'/output']
for lib in ('/lib','/lib64'):
    if os.path.islink(lib):cmd+=['--symlink',os.readlink(lib),lib]
    elif Path(lib).is_dir():cmd+=['--ro-bind',lib,lib]
for code in ('learn.py','corpus.py','joint.py'):cmd+=['--ro-bind',str(p/code),'/code/'+code]
for name in ('FEATURE-INPUTS.json','train-labels.json','validation-labels.json'):cmd+=['--ro-bind',str(inputs/name),'/input/'+name]
cmd+=['--chdir','/code','/usr/bin/python3','-I','-B','-c',"import sys;sys.path.insert(0,'/code');import learn,joint;learn.main();joint.main()",'/output','/input/FEATURE-INPUTS.json','/input/train-labels.json','/input/validation-labels.json']
r=subprocess.run(cmd,capture_output=True)
(p/'OBSERVED-COMMAND.json').write_text(json.dumps(dict(args=cmd,rc=r.returncode,stdout=r.stdout.decode(),stderr=r.stderr.decode()),indent=2)+'\n');print(r.stdout.decode(),r.stderr.decode(),flush=True);raise SystemExit(r.returncode)