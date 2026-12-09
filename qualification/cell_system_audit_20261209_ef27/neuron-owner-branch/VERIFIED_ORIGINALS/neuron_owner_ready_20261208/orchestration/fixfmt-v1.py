import json,pathlib,subprocess,os,time,hashlib,gzip,base64,sys
root=pathlib.Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/neuron-ready-bridge-v1');source=root/'source'
record=json.loads((root/'validation-v5/command.json').read_text());env=os.environ.copy();env.update(record['environment'])
patch=json.loads((root/'patch-v5.json').read_text());allowed={entry['path'] for entry in patch['files']}
for item in patch['files']:assert hashlib.sha256((source/item['path']).read_bytes()).hexdigest()==item['sha256'],item['path']
out=root/'clippy-v1';out.mkdir(exist_ok=False);just=record['commands'][0][0];command=[just,'fix','-p','codex-hepta-neuron','-p','codex-hepta-agentd']
r={'command':command,'cwd':str(source/'codex-rs'),'environment':record['environment'],'as_tested_patch_sha256':record['patch_sha256']}
(out/'command.json').write_text(json.dumps(r,indent=2)+'\n');started=time.monotonic();print(json.dumps({'phase':'clippy','command':command}),flush=True)
with (out/'stdout').open('wb') as so,(out/'stderr').open('wb') as se:
 result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
r.update(exit_code=result.returncode,seconds=time.monotonic()-started);restored=[]
changed=subprocess.check_output(['git','diff','--name-only'],cwd=source,text=True).splitlines()
for path in changed:
 if path not in allowed:
  p=source/path;capture=out/'unrelated_autofixes'/path;capture.parent.mkdir(parents=True,exist_ok=True);capture.write_bytes(p.read_bytes());restored.append({'path':path,'autofixed_sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
  subprocess.run(['git','restore','--source=HEAD','--worktree','--',path],cwd=source,check=True)
r['unrelated_autofixes_preserved_then_restored']=restored;(out/'command.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r),flush=True);print((out/'stderr').read_text(errors='replace')[-5000:],flush=True)
if result.returncode:sys.exit(result.returncode)
before={item['path']:hashlib.sha256((source/item['path']).read_bytes()).hexdigest() for item in patch['files']}
(root/'post_clippy_hashes.json').write_text(json.dumps(before,indent=2)+'\n')
out=root/'format-v1';out.mkdir(exist_ok=False);command=[just,'fmt'];r={'command':command,'cwd':str(source/'codex-rs'),'environment':record['environment']};started=time.monotonic()
with (out/'stdout').open('wb') as so,(out/'stderr').open('wb') as se:
 result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
r.update(exit_code=result.returncode,seconds=time.monotonic()-started);(out/'command.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True);print((out/'stderr').read_text(errors='replace')[-3000:],flush=True)
if result.returncode:sys.exit(result.returncode)
entries=[]
for item in patch['files']:
 data=(source/item['path']).read_bytes();entries.append({'path':item['path'],'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),'as_tested_sha256':item['sha256'],'post_clippy_sha256':before[item['path']],'content_base64':base64.b64encode(data).decode()})
final={'base':patch['base'],'files':entries,'behavior_tests_after_fix_or_fmt':False};raw=json.dumps(final,separators=(',',':')).encode();(root/'final_source.json').write_bytes(raw);(root/'final_source.json.gz').write_bytes(gzip.compress(raw,mtime=0));print(json.dumps({'final_source_bytes':len(raw),'gzip_bytes':(root/'final_source.json.gz').stat().st_size,'gzip_sha256':hashlib.sha256((root/'final_source.json.gz').read_bytes()).hexdigest(),'files':len(entries)}),flush=True)
