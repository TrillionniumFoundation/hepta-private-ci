import sys
w=base/'step155/fixed154'

a=base/'step149-originals/restore'
s=w/'source'
review=base/'review-step11'
tmp=w/'tmp'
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
commit='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24';candidate='c4f720be7cbc23de6bd12b678e5031e045597cc2'
import tempfile,re
rec=(w/'verified.json').read_bytes()
assert pin(rec)=='fdab6e1cba12b328b0c6b23c1052047a191c1fbaa6ec96c3083ad2053dec1ccb'
inv=json.loads(rec)
assert inv['elf_count']==389 and inv['commit']==commit and inv['tree']==candidate and inv['provider']==h
assert check()==candidate
assert pin((w/'ledger.jsonl').read_bytes())==inv['ledger']
assert pin((s/'trillionnium/Cargo.lock').read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
vault=w/'verified_programs'
new=w/'positive195'
new.mkdir(mode=0o700)
def exact(path,item):
 assert path.is_file() and os.access(path,os.X_OK) and not path.is_symlink() and path.stat().st_size==item['bytes']and pin(path.read_bytes())==item['sha256']
cli=w/'artifacts/debug/trnm-pon-node'
exact(cli,inv['cli'])
exact(vault/'trnm-pon-node',inv['cli'])
tests=[["local","trnm-pon-node","pq_application_local_cli","ordinary_npq6_submit_and_cold_status_execute_current_task_and_evaluator_roles"],["roles","trnm-crypto-primitives","pq_root_v3_native","complete_maximum_statement_and_all_six_successor_possessions_verify"],["quorums","trnm-crypto-primitives","pq_root_v3_native","all_nine_quorum_pairs_verify_one_operation_identity"],["warm","trnm-crypto-primitives","pq_root_v3_native","warm_roster_preserves_full_quorum_and_budget_accounting"],["liabilities","trnm-pon-node","pq_account_native","account_cases::pqg1_native_import_preserves_nonces_all_four_liabilities_and_original_m06_transfers"],["wire","trnm-pon-node","pq_account_native","account_cases::rust_qtx1_matches_original_python_wire_signature_identity_and_exact_fee"],["dispatch","trnm-pon-node","pq_account_native","real_pq_transport_dispatch_consumes_qtx1_through_w1_and_native_account_owner"]]

pfx='cell::discovery::'
names=[]
names.extend([pfx+'tests::'+v for v in ['discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets','provider_identity_survives_budget_refusal_and_consumer_process_restart','first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']])

tests += [('ext4-'+str(i),'trnm-data-availability','trnm_data_availability',name) for i,name in enumerate(names)]
assert len(tests)==10 and len(set(t[-1]for t in tests))==10
cases={};records=[]
def call(tag,target,args):
 path,desc,crate=cases[target]
 exact(path,desc)
 with tempfile.TemporaryDirectory(dir=tmp) as q:
  assert Path(q).stat().st_dev==w.stat().st_dev
  begin=time.monotonic_ns()
  z=subprocess.run([str(path),*args],cwd=s/'trillionnium/crates'/crate,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=760,env={**os.environ,'TMPDIR':q,'TEMP':q,'TMP':q})
  dt=time.monotonic_ns()-begin
  b=z.stdout
 exact(path,desc)
 with (new/(tag+'.log')).open('xb')as f:f.write(b)
 row=dict(tag=tag,code=z.returncode,argv=args,target=desc['target'],exe=desc['sha256'],size=len(b),sha256=pin(b),elapsed_ns=dt)
 with (new/'attempts.jsonl').open('a')as f:f.write(json.dumps(row,sort_keys=True)+'\n')
 records.append(row)
 print('round',tag,z.returncode,len(b),pin(b),time.strftime('%FT%TZ',time.gmtime()),b[-196:].decode(errors='replace'),flush=True)
 return z.returncode,b.decode()
for tag,crate,name,case in tests:
 if name in cases:continue
 [key]=[k for k,v in inv['harness'].items() if v['target'][0]==crate and v['target'][2]==name and v['target'][1]==('lib'if crate=='trnm-data-availability'else'test')]
 desc=inv['harness'][key]
 cases[name]=vault/key,desc,crate
 print('case',key,desc,flush=True)
 if name=='pq_application_local_cli':assert os.fsencode(cli)in(vault/key).read_bytes()
modes={}
for name in cases:
 for tag,args in [('normal',[]),('ignored',['--ignored'])]:
  code,b=call(tag+'-'+name,name,['--list','--format','terse',*args])
  assert code==0
  for label,crate,t,case in tests:
   if t!=name:continue
   count=b.splitlines().count(case+': test')
   if tag=='normal':assert count==1
   else:
    assert count in [0,1]
    modes[label]=count==1
print('roster',modes,flush=True)
assert not any(modes[label]for label,*_ in tests[:7])
assert [modes[label]for label,*_ in tests[7:]]==[False,True,False]
status={}
for label,crate,t,case in tests[7:]+tests[:7]:
 exact(cli,inv['cli'])
 rc,b=call(label,t,['--exact',case,'--test-threads=1','--nocapture']+(['--ignored']if modes[label]else[]))
 assert rc in (0,101)and 'running 1 test'in b and ('test result: ok. 1 passed;'in b)==(rc==0)
 status[label]=rc
assert check()==candidate
assert pin((w/'verified.json').read_bytes())==pin(rec)
result=json.dumps(dict(commit=commit,tree=candidate,roster=modes,tests=tests,records=records,status=status,inventory=pin(rec),production=False),sort_keys=True).encode()
with(new/'results.json').open('xb')as f:f.write(result)
print('terminal',len(result),pin(result),status,flush=True)
