"""Pass the learning process blinded documents, enrollment labels and calibration labels only."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
S=Path(__file__).resolve().parent
c=S/'corpus';out=S/'trained';out.mkdir();pre=json.loads((c/'MANIFEST.json').read_bytes())
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
docs=c/'public'/'FEATURE-INPUTS.json';assert h(docs)==pre['public']
cmd=['/usr/bin/bwrap','--clearenv','--die-with-parent','--unshare-user','--unshare-pid','--unshare-ipc','--unshare-uts','--ro-bind','/usr','/usr',
     '--dev','/dev','--tmpfs','/tmp','--dir','/code','--dir','/input','--bind',str(out),'/output']
for name in ('/lib','/lib64'):
 if os.path.islink(name):cmd+=['--symlink',os.readlink(name),name]
 elif Path(name).is_dir():cmd+=['--ro-bind',name,name]
for n in ['learn.py','corpus.py']:cmd+=['--ro-bind',str(S/n),'/code/'+n]
for f,n in [(docs,'features'),(c/'owner/train-labels.json','train'),(c/'owner/validation-labels.json','validation')]:
 cmd+=['--ro-bind',str(f),'/input/'+n+'.json']
# Isolated flag blocks script directory imports; explicitly add the one read-only code directory.
cmd+=['--chdir','/code','/usr/bin/python3','-I','-B','-c',"import sys;sys.path.insert(0,'/code');from learn import main;main()",
      '/output','/input/features.json','/input/train.json','/input/validation.json']
r=subprocess.run(cmd,capture_output=True);(out/'OBSERVED-COMMAND.json').write_text(json.dumps({'args':cmd,'returncode':r.returncode,'stdout':r.stdout.decode(),'stderr':r.stderr.decode()},indent=2))
print(r.stdout.decode(),r.stderr.decode(),flush=True);sys.exit(r.returncode)
