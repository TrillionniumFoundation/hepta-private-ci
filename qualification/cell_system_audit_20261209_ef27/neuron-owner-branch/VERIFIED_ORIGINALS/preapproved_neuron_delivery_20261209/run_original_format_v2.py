from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,time
B=Path(__file__).resolve().parent;S=B/'source';n=B/sys.argv[1];out=B/sys.argv[2];m=json.loads((n/'command.json').read_text());assert m['exit_code']==0 and len(m['observed'])==10 and not(m['missing'] or m['extra'] or m['not_passed'])
assert (B/('frozen-'+sys.argv[1])/'IDENTITIES.json').is_file()
out.mkdir(mode=0o700); files=[f['path'] for f in json.loads((B/'SOURCE_MANIFEST_v2.json').read_text())]; env=dict(os.environ,**m['environment'])
if len(sys.argv)>3:env['CARGO_TARGET_DIR']=sys.argv[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(S),*args])
def save(sub):
 for k in files:
  dest=out/sub/k;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(S/k,dest)
def dump(path,v):path.write_text(json.dumps(v,indent=2)+'\n')
assert set(git('diff','--name-only').decode().splitlines())==set(files)
save('as_tested')
results=[]
for label,args in [('fix',['fix','-p','codex-hepta-infer-worker-host']),('fmt',['fmt']),('fmt-check',['fmt','--check'])]:
 cmd=[m['command'][0],*args];t=time.monotonic()
 with (out/(label+'.stdout')).open('wb') as stdout,(out/(label+'.stderr')).open('wb') as stderr:
  z=subprocess.run(cmd,cwd=S/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 row={'command':cmd,'exit_code':z.returncode,'seconds':time.monotonic()-t,'stdout_sha256':sha(out/(label+'.stdout')),'stderr_sha256':sha(out/(label+'.stderr')),'target':env['CARGO_TARGET_DIR']};results.append(row);dump(out/'commands.json',results)
 (out/(label+'.full.patch')).write_bytes(git('diff','--binary'))
 if label=='fix':save('post_fix')
 if z.returncode: print(json.dumps(row));sys.exit(z.returncode)
 unexpected=set(git('diff','--name-only').decode().splitlines())-set(files)
 if unexpected:
  dump(out/(label+'-unrelated.json'),sorted(unexpected))
  for k in sorted(unexpected):
   d=out/'unrelated'/k;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(S/k,d);(S/k).write_bytes(git('show','HEAD:'+k))
save('final')
values=[]
for k in files:
 path=S/k;b=path.read_bytes();values.append(dict(path=k,as_tested=sha(out/'as_tested'/k),post_fix=sha(out/'post_fix'/k),sha256=sha(path),git_blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),size=len(b),lines=len(b.splitlines())))
dump(out/'FINAL_MANIFEST.json',values);print(json.dumps({'commands':results,'files':len(values)}))