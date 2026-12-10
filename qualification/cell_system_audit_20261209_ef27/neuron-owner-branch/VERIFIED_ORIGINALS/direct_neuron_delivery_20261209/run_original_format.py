from pathlib import Path
import sys,os,json,time,hashlib,shutil,subprocess
b=Path(__file__).resolve().parent;s=b/'source';v=sys.argv[1];n=b/('native-'+v);out=b/('format-'+v);out.mkdir(mode=0o700)
m=json.loads((n/'command.json').read_text());assert m['exit_code']==0 and not(m['missing'] or m['extra'] or m['not_passed'])
assert (b/('frozen-native-'+v)/'IDENTITIES.json').is_file()
manifest=json.loads((b/('SOURCE_AND_COMMAND.'+v+'.json')).read_text());files=[z['path'] for z in manifest['files']]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2)+'\n')
def run(*a):return subprocess.check_output(['git','-C',str(s),*a])
def cp(tag):
 for f in files:
  d=out/tag/f;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(s/f,d)
# Register the previously verified parent build scaffold as a comparison
# fixture (outside codex-rs) so the repository formatter receives only the
# thirteen qualified source changes. None of this index is published as code.
extra=json.loads((b/'BAZEL_INPUTS.json').read_text());rootpaths=[x['path'] for x in extra if x.get('copied_verified')]
run('add','--',*rootpaths);staged=run('diff','--cached','--name-only').decode().splitlines()
assert not any(n.startswith('codex-rs/') for n in staged),staged
if staged:run('-c','user.name=Hepta Qualification','-c','user.email=qualification@localhost','commit','-qm','Prepare exact parent Bazel inputs for the local comparison fixture')
base=run('rev-parse','HEAD:codex-rs').decode().strip();assert base=='6d8ecc5117c8a1d9a827f603c8667bd147c3b3b4',base
run('add','-N','--',*files);assert set(run('diff','--name-only').decode().splitlines())==set(files)
cp('as_tested')
for z in manifest['files']:assert h(s/z['path'])==z['sha256'],z['path']
env=dict(os.environ,**m['environment']);env['PATH']=str(b.parent/'neuron-issuer-client-v1/tools')+':'+env['PATH']
vals=[]
for label,args in [('fix',['fix','-p','codex-hepta-infer-worker-host']),('fmt',['fmt']),('fmt-check',['fmt','--check'])]:
 cmd=[m['command'][0],*args];start=time.monotonic()
 with (out/(label+'.stdout')).open('wb') as a,(out/(label+'.stderr')).open('wb') as e:r=subprocess.run(cmd,cwd=s/'codex-rs',env=env,stdout=a,stderr=e)
 vals.append(dict(command=cmd,exit_code=r.returncode,seconds=time.monotonic()-start,stdout_sha256=h(out/(label+'.stdout')),stderr_sha256=h(out/(label+'.stderr'))));write(out/'commands.json',vals)
 (out/(label+'.full.patch')).write_bytes(run('diff','--binary'))
 if label=='fix':cp('post_fix')
 if r.returncode:sys.exit(r.returncode)
 extra=set(run('diff','--name-only').decode().splitlines())-set(files)
 # Always preserve incidental baseline formatter output for review before
 # restoring only the explicitly verified qualification fixture copy.
 if extra:
  write(out/(label+'.unrelated.json'),sorted(extra))
  for f in sorted(extra):
   old=run('show','HEAD:'+f);dest=out/'unrelated'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(s/f,dest);(s/f).write_bytes(old)
cp('final')
final=[]
for k in files:
 d=(s/k).read_bytes();final.append(dict(path=k,size=len(d),lines=len(d.splitlines()),sha256=h(s/k),gitblob=hashlib.sha1(b'blob '+str(len(d)).encode()+b'\0'+d).hexdigest(),post_fix=h(out/'post_fix'/k),as_tested=h(out/'as_tested'/k)))
write(out/'FINAL_MANIFEST.json',final);print(json.dumps(dict(commands=vals,files=len(final),raw_postfix_changes=[z['path'] for z in final if z['as_tested']!=z['post_fix']])))
