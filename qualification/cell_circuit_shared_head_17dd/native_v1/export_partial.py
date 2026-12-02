"""Read-only qualification collection after authoritative native timeout 124.
No Rust command, source edit, result relabel, or native retry is performed."""
import fcntl, gzip, hashlib, io, json, os
from pathlib import Path
import subprocess, tarfile, time

ROOT = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-source-v1')
EVIDENCE = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1')
TARGET = Path('/home/qian-qi/hepta-circuit-recovery-17dd-target')
OUT = Path('/home/qian-qi/hepta-circuit-shared-head-partial-17dd-v1.tar.gz')
EXPECTED = {"before_test.inventory.json":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/before_test.inventory.json","sha256":"ddccc2f0fbdc4fff21ffd35f98765df621723d43f5222f303ef1ff6d3638c658","size":1749581,"version":"2050:60460481:1749581:1796231957836576554:1796231957836576554"},"after_automation_test.inventory.json":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/after_automation_test.inventory.json","sha256":"ddccc2f0fbdc4fff21ffd35f98765df621723d43f5222f303ef1ff6d3638c658","size":1749581,"version":"2050:60460516:1749581:1796232484062124251:1796232484062124251"},"before_test.patch.gz":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/before_test.patch.gz","sha256":"a77d2536f6949f0733819c0df3d11f5660b4e5df4456f2a09d58ca0b13a5cc59","size":102678,"version":"2050:60460509:102678:1796231958055008105:1796231958055008105"},"after_automation_test.patch.gz":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/after_automation_test.patch.gz","sha256":"a77d2536f6949f0733819c0df3d11f5660b4e5df4456f2a09d58ca0b13a5cc59","size":102678,"version":"2050:60460518:102678:1796232484278500362:1796232484278500362"},"receipt.json":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/receipt.json","sha256":"407492111f5fec0c66aad2ccc65aa3aa2ee2723166628008a45102c578949828","size":4936,"version":"2050:60460451:4936:1796232484285601843:1796232484285601843"},"agentd_test.stderr.log":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/agentd_test.stderr.log","sha256":"73169752e67212d816fbb5a70194c4c3b7ecf7222eb02eed75f1b44c67f4eb97","size":7343,"version":"2050:60460522:7343:1796232549840714808:1796232549840714808"},"agentd_test.stdout.log":{"metadata":{"acl_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","gid":1000,"link_count":1,"metadata_platform":"linux","mode":384,"uid":1000,"xattr_names":[],"xattr_sha256":{}},"mode":384,"path":"/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1/agentd_test.stdout.log","sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","size":0,"version":"2050:60460521:0:1796232484286344102:1796232484286344102"}}
assert not OUT.exists(), 'create only archive'
def sha(data): return hashlib.sha256(data).hexdigest()
def fixed(path):
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        data = stream.read()
        after = os.fstat(stream.fileno())
    fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
    assert all(getattr(before,k)==getattr(after,k) for k in fields), str(path)
    version = ':'.join(str(getattr(after,k)) for k in fields)
    expected = EXPECTED.get(path.name)
    if expected:
        assert version == expected['version'], (str(path),version,expected['version'])
        assert len(data)==expected['size'] and sha(data)==expected['sha256'], str(path)
    return data
rust, unknown = [], []
for entry in Path('/proc').iterdir():
    if not entry.name.isdigit(): continue
    try:
        if entry.stat().st_uid != os.getuid(): continue
        name = (entry/'comm').read_text().strip()
        if name not in ('cargo','rustc','clippy-driver'): continue
        env = (entry/'environ').read_bytes().split(b'\0')
        target = next((x.split(b'=',1)[1].decode() for x in env if x.startswith(b'CARGO_TARGET_DIR=')), None)
        row={'pid':int(entry.name),'comm':name,'cargo_target_dir':target,'cwd':os.readlink(entry/'cwd')}
        rust.append(row)
        if target is None: unknown.append(row)
    except FileNotFoundError: continue
    except PermissionError: unknown.append({'pid':int(entry.name),'permission':'unavailable'})
active = [r for r in rust if r['cargo_target_dir']==str(TARGET)]
assert not active and not unknown, (active,unknown)
with (TARGET/'debug/.cargo-lock').open('r+b') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    fcntl.flock(lock, fcntl.LOCK_UN)
before=fixed(EVIDENCE/'before_test.inventory.json')
after=fixed(EVIDENCE/'after_automation_test.inventory.json')
assert before==after
inventory=json.loads(before)
index={x['path']:x for x in inventory['files']}
payload={'evidence/tested_inventory.json.gz':gzip.compress(before,mtime=0)}
file_map={}
for path in sorted(EVIDENCE.iterdir()):
    if not path.is_file(): continue
    if path.name.endswith('.inventory.json'):
        raw=fixed(path)
        file_map[path.name]={'bytes':len(raw),'sha256':sha(raw),
            'same_as_tested_inventory':raw==before}
        if raw!=before: payload['evidence/'+path.name+'.gz']=gzip.compress(raw,mtime=0)
    elif path.name!='source_input.patch':
        payload['evidence/'+path.name]=fixed(path)
paths=subprocess.check_output(['git','diff','--name-only','HEAD','--','.'],cwd=ROOT,text=True).splitlines()
source={}
for relative in paths:
    assert relative.startswith(('codex-rs/hepta-neuron/','codex-rs/hepta-agentd/','codex-rs/hepta-automation/')), relative
    data=fixed(ROOT/relative)
    assert sha(data)==index[relative]['sha256'], ('changed since tested inventory',relative)
    payload['source/'+relative]=data
    source[relative]={'bytes':len(data),'sha256':sha(data)}
report={'native_job':'1a237c46a08-e37d-d3d','native_terminal':'authoritative timed_out 124; no retry',
    'automation':'136 passed, 0 skipped, original stderr retained',
    'agentd':'test command compilation incomplete; no test PASS claimed',
    'final_fix_fmt':'not reached',
    'shared_target_rust_processes':active,'other_rust_processes':rust,
    'target_lock_acquired':True,'source_current_overlay_matches_tested_inventory':True,
    'source_files':source,'inventory_files':file_map,
    'collection':'read existing fixed artifacts and produce one new archive only'}
payload['export_receipt.json']=(json.dumps(report,indent=2)+'\n').encode()
payload['export_manifest.json']=(json.dumps({k:{'bytes':len(v),'sha256':sha(v)} for k,v in sorted(payload.items())},indent=2)+'\n').encode()
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w') as archive:
    for name,data in sorted(payload.items()):
        info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;info.mode=0o644
        archive.addfile(info,io.BytesIO(data))
blob=gzip.compress(buf.getvalue(),mtime=0)
with OUT.open('xb') as stream: stream.write(blob)
print(json.dumps({'archive':str(OUT),'bytes':len(blob),'sha256':sha(blob),
    'source_files':len(source),'target_lock_acquired':True,'shared_target_rust_processes':active}),flush=True)

