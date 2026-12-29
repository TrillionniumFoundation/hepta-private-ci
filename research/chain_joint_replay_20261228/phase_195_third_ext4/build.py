"""Fixed #181 lab input. Offline build only, independent application and cache path."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import time

base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'
w=base/'step191a-journal'
s=w/'first'
tmp=w/'tmp'
t=s/'trillionnium/crates/trnm-data-availability/tests'
device='ai395'
label='first'
os.nice(10)
os.umask(0o077)
pin=lambda b:hashlib.sha256(b).hexdigest()
def run(*args,cwd=base,timeout=260):
 proc=subprocess.run(args,cwd=cwd,capture_output=True,timeout=timeout)
 if proc.returncode:
  print(proc.stderr.decode(errors='replace')[-500:],flush=True)
  raise RuntimeError(args[:2])
 return proc.stdout.decode()

def placement():
 dev=tmp.stat().st_dev
 fs=run('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).strip()
 assert fs==f'ext4 {os.major(dev)}:{os.minor(dev)}'
 print('tmp-filesystem',fs,shutil.disk_usage(w).free,flush=True)
 return fs
storage=placement()
assert shutil.disk_usage(w).free>16*1024**3
assert not (w/'artifacts').exists() and not (w/'attempts.jsonl').exists()
toolset=Path(os.environ.get('RUSTUP_HOME',Path.home()/'.rustup'))/'toolchains'
choices=[p for p in toolset.iterdir()if all((p/'bin'/k).is_file()for k in ['cargo','rustc','rustfmt','cargo-clippy'])
         and run(str(p/'bin'/'rustc'),'-V').startswith('rustc 1.95.0 ')]
assert len(choices)==1
tools=choices[0]
home=Path.home()
os.environ.clear()
os.environ.update(HOME=str(home),PATH=str(tools/'bin')+':'+str(home/'.cargo/bin')+':/usr/local/bin:/usr/bin:/bin',
 LANG='C.UTF-8',LC_ALL='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(home/'.cargo'),
 RUSTUP_TOOLCHAIN=tools.name,GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',
 CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',
 GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',
 CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
for k in ['rustc','cargo','rustfmt','cargo-clippy']:
 v=run(k,'-V',cwd=s).strip()
 if k in ('rustc','cargo'):assert v.split()[1]=='1.95.0'
 print('tool',v,flush=True)
def git(*args):return run('git',*args,cwd=s).strip()
def identity():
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
 assert present==5694 and missing==36222
 return tree


def lock():assert pin((s/'trillionnium/Cargo.lock').read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
def execute(label,cmd):
 logfile=w/(label+'.log')
 print('begin',label,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 with logfile.open('xb')as fd:v=subprocess.run(cmd,cwd=s,stdout=fd,stderr=subprocess.STDOUT,timeout=4800)
 b=logfile.read_bytes()
 with (w/'calls.jsonl').open('a') as f:f.write(json.dumps(dict(cmd=cmd,log=logfile.name,size=len(b),sha256=pin(b),rc=v.returncode))+'\n')
 print(label,v.returncode,len(b),pin(b),b.decode(errors='replace')[-(900 if v.returncode else 280):],time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert v.returncode==0
args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
test=['cargo','test',*args,'--test','route_hot']
parent='afbc1f953d34cbc86cfe687f254ce94db068b111'
sel='cell::version_retention::tests::shard_plan::capacity::retained_shard_plan_initial_128_profile_accepts_complete_65_and_128_chunk_catalogs'
lib=['cargo','test',*args,'--lib']
def compile_case(label,tree):
 lock()
 assert identity()==tree
 execute('staged-'+label,['bash','scripts/project-preflight.sh','--staged'])
 execute('build-'+label,lib+['--no-run'])
 [p]=[f for f in (w/'artifacts/debug/deps').glob('trnm_data_availability-*')if not f.suffix and f.is_file() and os.access(f,os.X_OK)]
 case=w/('case-'+label);case.mkdir(mode=0o700)
 path=case/p.name
 with p.open('rb')as inf,path.open('xb')as out:shutil.copyfileobj(inf,out)
 path.chmod(0o700)
 roster=run(str(path),'--list','--format','terse',cwd=s)
 assert roster.splitlines().count(sel+': test')==1
 assert len(roster.splitlines())==1002 and pin(roster.encode())=='aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145'
 print('ready',label,path.name,pin(path.read_bytes()),pin(roster.encode()),len(roster.splitlines()),flush=True)
 assert identity()==tree
 return path
def original(label,path,case=sel):
 before=pin(path.read_bytes())
 cmd=[str(path),case,'--exact','--nocapture','--test-threads=1']+(['--ignored']if case.endswith('consumer_process_restart')else [])
 output=w/(label+'.log')
 assert placement()==storage
 start=time.monotonic_ns()
 with output.open('xb')as f:v=subprocess.run(cmd,cwd=t.parent,stdout=f,stderr=subprocess.STDOUT,timeout=560)
 raw=output.read_bytes();rc=v.returncode
 record=dict(label=label,binary=path.name,sha256=before,argv=cmd[1:],file=output.name,bytes=len(raw),output_sha256=pin(raw),rc=rc,elapsed_ns=time.monotonic_ns()-start)
 with (w/'attempts.jsonl').open('a')as fd:fd.write(json.dumps(record)+'\n')
 print('run',label,rc,pin(raw),raw.decode(errors='replace')[-800:],time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert pin(path.read_bytes())==before and rc in (0,101)
 assert ('test result: ok. 1 passed;' in raw.decode())==(rc==0)
 return rc

assert git('rev-parse','HEAD')=='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
assert git('symbolic-ref','--short','HEAD')=='feature/chain-cell-transition-evidence-20261227-ce49'
lock()
print('lock',pin((s/'trillionnium/Cargo.lock').read_bytes()),flush=True)
assert identity()=='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
execute(label+'-dev',['bash','scripts/project-preflight.sh','--dev'])
name='trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs'
file=s/name
assert not file.is_symlink() and git('hash-object',name)=='f26775106504ce1eab9d8170e2d72f895eac3dd1'
patch="--- a/trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs\n+++ b/trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs\n@@ -18,6 +18,15 @@\n };\n \n const APPLICATION: i64 = 0x4344_5031;\n+// Scratch-only, no deployment path. Never migrate an existing directory.\n+fn scratch_journal() -> (i64, i64, &'static str) {\n+    #[cfg(test)]\n+    if std::env::var_os(\"TC_LAB_JOURNAL\").as_deref() == Some(std::ffi::OsStr::new(\"isolated-wal-2\")) {\n+        return (0x4344_5832, 2, \"wal\");\n+    }\n+    (APPLICATION, 1, \"delete\")\n+}\n+\n const MAX_IDENTITIES: u64 = 512;\n const MAX_OWNER: u64 = 16;\n const MAX_MANIFEST: u64 = 16;\n@@ -100,18 +109,20 @@\n         db.pragma_update(None, \"trusted_schema\", false)?;\n         let app: i64 = db.pragma_query_value(None, \"application_id\", |r| r.get(0))?;\n         let version: i64 = db.pragma_query_value(None, \"user_version\", |r| r.get(0))?;\n+        let (format, revision, mode) = scratch_journal();\n+        require((app,version) == (0,0) || (app,version) == (format,revision), \"scratch journal namespace\")?;\n         if app == 0 && version == 0 {\n             let count: i64 =\n                 db.query_row(\"SELECT count(*) FROM sqlite_schema\", [], |r| r.get(0))?;\n             require(count == 0, \"foreign discovery database\")?;\n             db.pragma_update(None, \"page_size\", 4096)?;\n-            db.pragma_update(None, \"journal_mode\", \"DELETE\")?;\n+            db.pragma_update(None, \"journal_mode\", mode)?;\n             db.pragma_update(None, \"synchronous\", \"FULL\")?;\n             let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;\n             tx.execute_batch(META)?;\n             tx.execute_batch(RECORDS)?;\n-            tx.pragma_update(None, \"application_id\", APPLICATION)?;\n-            tx.pragma_update(None, \"user_version\", 1)?;\n+            tx.pragma_update(None, \"application_id\", format)?;\n+            tx.pragma_update(None, \"user_version\", revision)?;\n             require(\n                 tx.execute(\n                     \"INSERT INTO discovery_meta_v1 VALUES(1,?1,?2,?3)\",\n@@ -575,10 +586,13 @@\n     let page: u64 = db.pragma_query_value(None, \"page_size\", |r| r.get(0))?;\n     let maximum: u64 = db.pragma_query_value(None, \"max_page_count\", |r| r.get(0))?;\n     let pages: u64 = db.pragma_query_value(None, \"page_count\", |r| r.get(0))?;\n+    let (format, revision, mode) = scratch_journal();\n+    let sync: u64 = db.pragma_query_value(None, \"synchronous\", |r| r.get(0))?;\n     require(\n-        app == APPLICATION\n-            && version == 1\n-            && journal == \"delete\"\n+        app == format\n+            && version == revision\n+            && journal == mode\n+            && sync == 2\n             && page == 4096\n             && maximum == MAX_PAGES\n             && pages <= MAX_PAGES,\n@@ -861,3 +875,54 @@\n     check(&final_owner, 3, &[&second, &next]);\n     assert_eq!(final_owner.state.lock().unwrap().db.total_changes(), 0);\n }\n+\n+#[cfg(all(test, unix))]\n+#[test]\n+fn scratch_journal_reopen_and_first_two_updates() {\n+    let root = tempfile::tempdir().unwrap();\n+    let path = root.path().join(\"lab\");\n+    let (d, first, second, now) = deadline_fixture::fixture(&path);\n+    let context = first.statement.request.context;\n+    let (format, rev, mode) = scratch_journal();\n+    let foreign = root.path().join(\"other\");\n+    {\n+        let other = Connection::open(&foreign).unwrap();\n+        let alt = if rev == 2 { (APPLICATION,1) } else { (0x4344_5832,2) };\n+        other.pragma_update(None, \"application_id\", alt.0).unwrap();\n+        other.pragma_update(None, \"user_version\", alt.1).unwrap();\n+    }\n+    let before = fs::read(&foreign).unwrap();\n+    assert!(CellProviderDirectoryV1::open(&foreign, context).is_err());\n+    assert_eq!(fs::read(&foreign).unwrap(),before);\n+    let measure = |phase:&str,expect:u64| {\n+        let fresh = Connection::open_with_flags(&path,OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();\n+        let actual:i64=fresh.pragma_query_value(None,\"application_id\",|x| x.get(0)).unwrap();\n+        assert_eq!(actual,format);\n+        let recorded:i64=fresh.pragma_query_value(None,\"user_version\",|x| x.get(0)).unwrap();\n+        assert_eq!(recorded,rev);\n+        let actual:String=fresh.pragma_query_value(None,\"journal_mode\",|x| x.get(0)).unwrap();\n+        assert_eq!(actual,mode);\n+        let (_,n)=metadata(&fresh,context).unwrap();\n+        assert_eq!(n,expect);\n+        if n>0 {\n+            let row=stored(&fresh,first.statement.request.manifest,first.statement.owner).unwrap().unwrap();\n+            assert_eq!(row.wire,if n==1 {first.encode()} else {second.encode()});\n+        }\n+        let sizes=[\"lab\",\"lab-wal\",\"lab-shm\",\"lab-journal\"].map(|file| match fs::metadata(root.path().join(file)) {\n+            Ok(m)=>m.len(),\n+            Err(e)if e.kind()==std::io::ErrorKind::NotFound=>0,\n+            Err(e)=>panic!(\"{e}\"),\n+        });\n+        eprintln!(\"JOURNAL_SAMPLE {phase} {mode} {n} {sizes:?}\");\n+    };\n+    measure(\"new\",0);\n+    for (n,row) in [(1,&first),(2,&second)] {\n+        row.verify_signature().unwrap();\n+        d.accept_verified(row,row.statement.endpoint.ip(),now,Instant::now()+Duration::from_secs(10)).unwrap();\n+        measure(\"written\",n);\n+    }\n+    drop(d);\n+    let fresh=CellProviderDirectoryV1::open(&path,context).unwrap();\n+    measure(\"reopened\",2);\n+    assert_eq!(fresh.state.lock().unwrap().observed_revision,2);\n+}\n--- a/trillionnium/crates/trnm-data-availability/src/cell/discovery/tests.rs\n+++ b/trillionnium/crates/trnm-data-availability/src/cell/discovery/tests.rs\n@@ -482,14 +482,22 @@\n \n #[test]\n fn first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts() {\n+    let capture = std::env::var_os(\"TRNM_TRACE_DISCOVERY_BUDGET\")\n+        .filter(|value| value == \"1\")\n+        .map(|_| super::timing_probe::Capture::new());\n+    let _caller = capture\n+        .as_ref()\n+        .map(|trace| trace.token().install(\"caller\", None));\n     let temp = tempfile::tempdir().unwrap();\n     let (origin, manifest, bytes, path) = fixture(temp.path());\n     let provider = Peer::start(&path);\n     let absent = TcpListener::bind(\"127.0.0.1:0\").unwrap();\n     let unavailable = absent.local_addr().unwrap();\n-    let bootstrap = Rendezvous::start(\n+    let bootstrap = Rendezvous::start_observed(\n         &temp.path().join(\"rendezvous\"),\n         &[unavailable, provider.address],\n+        || {},\n+        capture.as_ref().map(super::timing_probe::Capture::token),\n     );\n     let addresses = policy(&[unavailable, provider.address, bootstrap.address]);\n     let pin = request(manifest.id());\n@@ -499,6 +507,10 @@\n     let mut owners = [1_u64, 2];\n     owners.sort_by_key(|owner| key(*owner).verifying_key().to_bytes());\n     for (owner, endpoint) in owners.into_iter().zip([unavailable, provider.address]) {\n+        if capture.is_some() {\n+            let index = if endpoint == unavailable { 1 } else { 2 };\n+            super::timing_probe::mark(\"fixture_announce\", None, index);\n+        }\n         announce_cell_provider(\n             &record(pin, endpoint, owner, 1, now),\n             bootstrap.address,\n@@ -1430,8 +1442,19 @@\n     let root = temp.path().join(\"consumer\");\n     fs::create_dir(&root).unwrap();\n     for sequence in 1..=2 {\n+        let capture = std::env::var_os(\"TRNM_TRACE_DISCOVERY_BUDGET\")\n+            .filter(|value| value == \"1\")\n+            .map(|_| super::timing_probe::Capture::new());\n+        let _caller = capture\n+            .as_ref()\n+            .map(|trace| trace.token().install(\"caller\", None));\n         let provider = Peer::start(&path);\n-        let bootstrap = Rendezvous::start(&temp.path().join(\"rendezvous\"), &[provider.address]);\n+        let bootstrap = Rendezvous::start_observed(\n+            &temp.path().join(\"rendezvous\"),\n+            &[provider.address],\n+            || {},\n+            capture.as_ref().map(super::timing_probe::Capture::token),\n+        );\n         let value = record(\n             request(manifest.id()),\n             provider.address,\n@@ -1440,6 +1463,9 @@\n             wall_now().unwrap().as_secs(),\n         );\n         let addresses = policy(&[provider.address, bootstrap.address]);\n+        if capture.is_some() {\n+            super::timing_probe::mark(\"fixture_announce\", None, sequence);\n+        }\n         let ack =\n             announce_cell_provider(&value, bootstrap.address, &addresses, limits(), deadline())\n                 .unwrap();\n".encode()
subprocess.run(['git','apply','--whitespace=error','-'],input=patch,cwd=s,check=True)
other=str(Path(name).with_name('tests.rs'))
execute(label+'-rustfmt',['rustfmt','--edition','2021','--config','skip_children=true',name,other])
git('add','-f','--',name,other)
tree=identity()
assert tree=='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
print('tree-candidate',tree,git('hash-object',name),pin(file.read_bytes()),flush=True)
execute(label+'-format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check'])
x=compile_case(label,tree)
roster=run(str(x),'--list','--format','terse',cwd=s).splitlines()
pfx='cell::discovery::'
target=pfx+'directory::'
names=[target+'scratch_journal_reopen_and_first_two_updates',target+'first_publication_rebinds_reads_and_reopens_without_metadata_writes']
names.extend(y.removesuffix(': test')for y in roster if y.startswith((target+'deadline_tests::',target+'same_clock_tests::')))
names.extend([pfx+'tests::'+v for v in ['discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets','provider_identity_survives_budget_refusal_and_consumer_process_restart','first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']])
print('selected',len(names),flush=True)
assert len(names)==13 and all(roster.count(n+': test')==1 for n in names)
os.environ['TRNM_TRACE_DISCOVERY_BUDGET']='1'
codes=[]
for i,n in enumerate(names):
 for arm in (['wal','delete']if i%2 else ['delete','wal']):
  os.environ['TC_LAB_JOURNAL']='isolated-wal-2'if arm=='wal'else 'delete'
  codes.append(original(arm+'-test-'+str(i),x,n))
print('codes',codes,flush=True)
execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])
assert identity()==tree
lock()
assert placement()==storage
print('terminal',max(codes),tree,flush=True)
