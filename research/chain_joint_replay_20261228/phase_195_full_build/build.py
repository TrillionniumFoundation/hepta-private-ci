import sys
w=base/'step155/fixed154'
w.mkdir(parents=True,mode=0o700)
a=base/'step149-originals/restore'
s=w/'source'
review=base/'review-step11'
tmp=w/'tmp';tmp.mkdir(mode=0o700)
o=base/'isolated-ossl-02/trnm-pq-provider-3.5.9.11dTBdq5/install'
ossl=o/'bin/openssl'
h='025d702440db4b11d6a1b482bd50a43a8bc4cf018fc907b9d149f3aa64a2e58a'
assert pin(ossl.read_bytes())==h
os.environ.update(OPENSSL_DIR=str(o),OPENSSL_STATIC='1',TRNM_PQ_OPENSSL=str(ossl),TRNM_PQ_OPENSSL_SHA256=h,TRNM_PQ_OPENSSL_VERSION='3.5.9',OPENSSL_CONF='/dev/null',OPENSSL_MODULES=str(o/'lib/ossl-modules'))
print('provider',run(str(ossl),'version'),flush=True)
def room():
 free=shutil.disk_usage(base).free
 print('space',free,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert free>22*2**30
room()
os.environ.update(PATH=str(Path.home()/'.cargo/bin')+':'+os.environ['PATH'],PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(Path.home()/'.cargo'),CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
assert run('git','write-tree','--missing-ok',cwd=a).strip()=='1a0be51a5e3673ec7bbe06b1677b9c6ed5412d3e'
run('cp','-a','--reflink=auto',str(a),str(s),timeout=1400)
assert (s/'.git').is_dir()
def git(*args):return run('git',*args,cwd=s).strip()
def check():
 tree=git('write-tree','--missing-ok')
 present=missing=0
 for line in run('git','ls-files','-s','-z',cwd=s).split('\0')[:-1]:
  idx,name=line.split('\t',1)
  mode,h,slot=idx.split()
  p=s/name
  assert slot=='0'
  if not p.exists() and not p.is_symlink():
   assert name.startswith('evidence/'),name
   missing+=1;continue
  b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
  assert ('120000' if p.is_symlink() else '100755' if p.stat().st_mode&0o111 else '100644')==mode,name
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,name
  present+=1
 print('tree',tree,present,missing,flush=True)
 assert (present,missing)==(5694,36222)
 return tree
def issue(label,cmd):
 path=w/(label+'.log')
 print('start',label,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 with path.open('xb')as fd:x=subprocess.run(cmd,cwd=s,stdout=fd,stderr=subprocess.STDOUT,timeout=9800)
 raw=path.read_bytes()
 rec=dict(label=label,command=cmd,exit=x.returncode,bytes=len(raw),sha256=pin(raw))
 print(json.dumps(rec),raw.decode(errors='replace')[-235:]if label!='meta'else 'offline',flush=True)
 with (w/'execution.jsonl').open('a')as fd:fd.write(json.dumps(rec)+'\n')
 assert x.returncode==0,label
 return raw
issue('dev',['bash','scripts/project-preflight.sh','--dev'])
assert check()=='1a0be51a5e3673ec7bbe06b1677b9c6ed5412d3e'
rows=[["trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs","f26775106504ce1eab9d8170e2d72f895eac3dd1"]]
commit='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24';candidate='c4f720be7cbc23de6bd12b678e5031e045597cc2'
assert run('git','rev-parse',commit+'^{tree}',cwd=review).strip()==candidate
for f,oid in rows:
 assert run('git','rev-parse',commit+':'+f,cwd=review).strip()==oid
 b=subprocess.check_output(['git','cat-file','blob',oid],cwd=review)
 assert (s/f).is_file()and not (s/f).is_symlink()
 (s/f).write_bytes(b);git('add','-f','--',f)
 assert git('hash-object',f)==oid
assert check()==candidate
issue('staged',['bash','scripts/project-preflight.sh','--staged'])
print('rust',run('rustc','--version',cwd=s),run('cargo','--version',cwd=s),flush=True)
room()
args=['--offline','--locked','--all-features','--workspace','--manifest-path','trillionnium/Cargo.toml']
md=issue('meta',['cargo','metadata','--format-version','1','--no-deps','--all-features','--locked','--offline','--manifest-path','trillionnium/Cargo.toml'])
pkgs=json.loads(md)['packages'];assert len(pkgs)==26
print('targets',sum(len(z['targets'])for z in pkgs),flush=True)
assert not (w/'artifacts').exists()
os.nice(6)
def summary(rows):return pin(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())
reference=base/'step106/native96/projection.json'
assert pin(reference.read_bytes())=='4a4f3687781bc083bbb61403e2142349640e2c46b2a3a9bf2748cb45c955925b'
ref=json.loads(reference.read_bytes())
assert ref['tree']=='27cba21f2ffaff819e9c195f1ddf8b6f4e266fb3'
assert pin((s/'trillionnium/Cargo.lock').read_bytes())==ref['lock']
assert pin((s/'trillionnium/Cargo.toml').read_bytes())==ref['workspace_sha256']
actual=[]
for p in pkgs:
 assert p['name'] in ref['members']
 assert pin(Path(p['manifest_path']).read_bytes())==ref['members'][p['name']]['manifest_sha256']
 assert p['features']==ref['members'][p['name']]['features']
 for t in p['targets']:
  kind,=t['kind']
  actual.append([p['name'],kind,t['name'],str(Path(t['src_path']).relative_to(s)),bool(t['test']),t.get('required-features',[])])
assert sorted(actual)==ref['all_targets']
print('manifest',len(actual),len(pkgs),summary(sorted(actual)),flush=True)
profiles={};outputs={}
def verify_messages(entries,mode):
 seen=[]; defs={tuple(x[:3]):x[3] for x in ref['all_targets']}
 for e in entries:
    if e.get('reason')!='compiler-artifact':continue
    rel=Path(e['manifest_path'])
    name=rel.parent.name
    if name not in ref['members']:continue
    assert rel==s/'trillionnium/crates'/name/'Cargo.toml'
    assert sorted(e['features'])==sorted(ref['members'][name]['features'])
    ta=e['target']
    kind,=ta['kind']
    ident=[name,kind,ta['name']]
    assert Path(ta['src_path']).resolve()==s/defs[tuple(ident)]
    flag=e['profile']['test'];assert type(flag)==bool
    seen.append(ident+['test' if flag else 'other'])
    if mode=='tests'and flag:
        binpath=Path(e['executable'])
        assert binpath.parent==w/'artifacts/debug/deps' and binpath.name not in outputs
        assert str(binpath)in e['filenames']
        outputs[binpath.name]=ident
 profiles[mode]=dict(count=len(seen),digest=summary(sorted(seen)),test=sum(t[-1]=='test'for t in seen))
 print('profile',mode,profiles[mode],flush=True)
 assert profiles[mode]['digest']==ref['expected'][mode]['expected_sha256']

for phase,cmd,extra in [('check','check',['--all-targets']),('build','build',[]),('tests','test',['--no-run'])]:
 room()
 argv=['cargo',cmd,*args,*extra,'--message-format=json-render-diagnostics']
 print('start',phase,argv,flush=True)
 with (w/(phase+'.jsonl')).open('xb')as out,(w/(phase+'.log')).open('xb')as err:
  rc=subprocess.run(argv,cwd=s,stdout=out,stderr=err,timeout=10000).returncode
 b=(w/(phase+'.jsonl')).read_bytes()
 e=(w/(phase+'.log')).read_bytes()
 messages=[json.loads(l)for l in b.splitlines()if l.strip()]
 entry=dict(phase=phase,command=argv,rc=rc,log=pin(e),records=pin(b),count=len(messages),last=messages[-1]if messages else None)
 print('result',phase,rc,len(messages),pin(b),e.decode(errors='replace')[-210:],flush=True)
 with (w/'ledger.jsonl').open('a')as out:out.write(json.dumps(entry)+'\n')
 assert rc==0 and messages[-1]=={'reason':'build-finished','success':True}
 verify_messages(messages,phase)
 assert check()==candidate
assert len(outputs)==389 and summary(sorted(outputs.values()))==ref['full_test_sha256']
vault=w/'verified_programs'
vault.mkdir(mode=0o700)
def stamp(f):
 assert f.is_file() and not f.is_symlink() and os.access(f,os.X_OK)
 st=f.stat()
 return st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size
def digest(f):
 h=hashlib.sha256()
 with f.open('rb')as fd:
    k=fd.read(4);assert k==b'\x7fELF';h.update(k)
    for chunk in iter(lambda:fd.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
inventory={}
for name,ident in list(sorted(outputs.items()))+[('trnm-pon-node',['trnm-pon-node','bin','trnm-pon-node'])]:
 a=(w/'artifacts/debug/deps'/name)if name in outputs else (w/'artifacts/debug'/name)
 f=vault/name
 before=stamp(a)
 with a.open('rb')as rd,f.open('xb')as out:shutil.copyfileobj(rd,out,1048576)
 f.chmod(0o700)
 h=digest(a)
 assert before==stamp(a) and stamp(f)[-1]==before[-1] and h==digest(f)
 inventory[name]=dict(target=ident,sha256=h,bytes=before[-1])
 if len(inventory)%100==0:print('verified',len(inventory),flush=True)
cli=inventory.pop('trnm-pon-node')
result=dict(commit=commit,tree=candidate,provider=pin(ossl.read_bytes()),profiles=profiles,inputs=summary(sorted(actual)),harness=inventory,
 elf_count=len(inventory),harness_bytes=sum(i['bytes'] for i in inventory.values()),cli=cli,production_activation=False,tests_run=0,ledger=pin((w/'ledger.jsonl').read_bytes()))
for name,row in inventory.items():
 assert digest(vault/name)==row['sha256']
record=json.dumps(result,sort_keys=True).encode()
assert b'/home/' not in record and b'/Users/' not in record
with (w/'verified.json').open('xb')as fd:fd.write(record)
print('ELFs',len(record),pin(record),result['elf_count'],result['harness_bytes'],flush=True)
assert check()==candidate

room()
print('complete',candidate,time.strftime('%FT%TZ',time.gmtime()),flush=True)
