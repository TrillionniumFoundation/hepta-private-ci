import hashlib, json, pathlib, subprocess, stat
ROOT = pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/memory-capacity').resolve()
assert str(ROOT) == '/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/memory-capacity'
BASE = '22ec11cfaaa94a6660bd846a63fa7315ef244764'
TARGET = '29d8fb2963000e9821b079a9f504d7c5429024db'
PRE = [{'path': 'codex-rs/hepta-memory/src/local_lease_outbox.rs', 'bytes': 208591, 'sha256': 'c99c772d7a45277d356e8697714b43d20ed29c631ec192a9a826c7a84870d1fd', 'git_blob': 'b8cc260f0b50ef8a0f119da2d6af6b992d01e570'}, {'path': 'codex-rs/hepta-memory/src/logical_turn_registry.rs', 'bytes': 75361, 'sha256': '0e183d786c1783e664ca9217f2a594abf2db558cc932816f85029a66c762d762', 'git_blob': 'f84f3beaab57d95e1e88463c30aecb6848826718'}, {'path': 'codex-rs/hepta-memory/src/local_lease_capacity_tests.rs', 'bytes': 5777, 'sha256': '177ebf84dd91faaabf9b8ae653eec19d1492b8a02dca49b0677a6912c3f606c5', 'git_blob': '051cb0502f8fa2ed28800449eef77912e8c74b33'}, {'path': 'codex-rs/hepta-memory/src/logical_turn_capacity_tests.rs', 'bytes': 8842, 'sha256': '232374d479b37f0d0e29d8bb2ad253b5e41f580da90fded323e47d8d4e81d1a7', 'git_blob': '15af2eb7ccaa7a4548622a19dee63ffec56869b8'}, {'path': 'codex-rs/hepta-memory/src/production_writer.rs', 'bytes': 159272, 'sha256': '2ae746fb8fec706d76d17aeace8966a5d65d6c905d18add0f7e568db6c726e1e', 'git_blob': 'f626280b6ee3242a0d457d5653963e1bfd1d79c4'}]
POST = [{'path': 'codex-rs/hepta-memory/src/local_lease_outbox.rs', 'bytes': 208591, 'sha256': 'c99c772d7a45277d356e8697714b43d20ed29c631ec192a9a826c7a84870d1fd', 'git_blob': 'b8cc260f0b50ef8a0f119da2d6af6b992d01e570'}, {'path': 'codex-rs/hepta-memory/src/logical_turn_registry.rs', 'bytes': 75361, 'sha256': '0e183d786c1783e664ca9217f2a594abf2db558cc932816f85029a66c762d762', 'git_blob': 'f84f3beaab57d95e1e88463c30aecb6848826718'}, {'path': 'codex-rs/hepta-memory/src/local_lease_capacity_tests.rs', 'bytes': 5777, 'sha256': '177ebf84dd91faaabf9b8ae653eec19d1492b8a02dca49b0677a6912c3f606c5', 'git_blob': '051cb0502f8fa2ed28800449eef77912e8c74b33'}, {'path': 'codex-rs/hepta-memory/src/logical_turn_capacity_tests.rs', 'bytes': 16247, 'sha256': '423d631b30fefafd7b0f33cb57ae1eec785444b48e76e5ef050a27f69f515899', 'git_blob': '90b542d12a3ff552ad03005aa2a84ad81e89e940'}, {'path': 'codex-rs/hepta-memory/src/production_writer.rs', 'bytes': 159272, 'sha256': '2ae746fb8fec706d76d17aeace8966a5d65d6c905d18add0f7e568db6c726e1e', 'git_blob': 'f626280b6ee3242a0d457d5653963e1bfd1d79c4'}, {'path': 'codex-rs/hepta-memory/src/local_lease_outbox_tests.rs', 'bytes': 104524, 'sha256': 'b7044eaa1ca0f9244f821ef487499c6bba833e8d5eeff59affce309a4b6caaf7', 'git_blob': '8e81c157ba355482662bd2cbec64e950e4b238e1'}, {'path': 'codex-rs/hepta-memory/src/lib.rs', 'bytes': 24590, 'sha256': '336355225a4df52e69d041fdde2d49b36b0f69a518dbc8783c8183f2c362ffb8', 'git_blob': '69d5e131c80fe69c881e7ae4f68efdc59c1d769d', 'lines': 534}, {'path': 'codex-rs/hepta-memory/src/local_compact_executor.rs', 'bytes': 49222, 'sha256': 'd8a7cf05971b2f83a7abbf48c81694e37e01e2f39ef3f1e22f5d54601751d85a', 'git_blob': '1de06ff66066ee748e7120e4efa0fa744616d938', 'lines': 1224}, {'path': 'codex-rs/hepta-memory/src/local_atomic_witness.rs', 'bytes': 15301, 'sha256': '8fdc51660ef4e0fefc9fc0e0451254aaa4ed3217b572eb75c633aa5d1c5a19a5', 'git_blob': 'd3630c76af042e567ef0be2f12c12ef6f3b9a20b', 'lines': 386}, {'path': 'codex-rs/hepta-memory/src/compact_capacity.rs', 'bytes': 3026, 'sha256': '20593cd70f3b08be8ab24173aef8509d45f383fe15432f1c5983bcfbf50355cd', 'git_blob': 'afd9ac74ce86442c2e1a9f352f64af684184fd34', 'lines': 79}, {'path': 'codex-rs/hepta-memory/src/compact_capacity_tests.rs', 'bytes': 16493, 'sha256': '7d148005d893db1cc5fe793685ea7eab3e2fe609971686e438fb5ecf19b86c9d', 'git_blob': '40aea7e6b887f634b7ae71e4a9f48f178e0006ae', 'lines': 456}]
def git(*args):
 r = subprocess.run(['git',*args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if r.returncode: raise RuntimeError('git operation failed: '+args[0]+' exit '+str(r.returncode))
 return r.stdout.decode('utf-8')
def verify(rows):
 out=[]
 for row in rows:
  p=ROOT/row['path']; assert p.resolve().is_relative_to(ROOT) and not p.is_symlink()
  a=p.stat(); assert stat.S_ISREG(a.st_mode);raw=p.read_bytes();z=p.stat();assert (a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns)
  assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
  assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==row['git_blob']
  out.append({k:row[k] for k in ['path','bytes','sha256','git_blob']})
 return out
before_head=git('rev-parse','HEAD').strip(); assert before_head=='37f5bfc4b6f4d3c1d905f18f73406a8256b0c7a7'
before=verify(PRE)
assert not git('ls-files','--others','--exclude-standard','-z')
changed=set(git('diff','--name-only','HEAD').splitlines())
assert changed=={'codex-rs/hepta-memory/src/local_lease_capacity_tests.rs','codex-rs/hepta-memory/src/logical_turn_capacity_tests.rs','codex-rs/hepta-memory/src/production_writer.rs'}
for p in ['codex-rs/hepta-memory/src/compact_capacity.rs','codex-rs/hepta-memory/src/compact_capacity_tests.rs']:assert not (ROOT/p).exists()
git('fetch','--quiet','origin',TARGET)
assert git('rev-parse',TARGET).strip()==TARGET
# The tracked working bytes equal the published formatted baseline before reset.
git('diff','--exit-code',BASE,'--','.')
git('reset','--hard',BASE)
git('merge','--ff-only',TARGET)
assert git('rev-parse','HEAD').strip()==TARGET
assert not git('status','--porcelain=v1','--untracked-files=all')
after=verify(POST)
print(json.dumps({'normal':True,'operation':'exact already-published source fast-forward','before_head':before_head,'baseline':BASE,'head':TARGET,'before_pins':before,'after_pins':after,'working_tree_clean':True,'native_gate_launched':False}))
