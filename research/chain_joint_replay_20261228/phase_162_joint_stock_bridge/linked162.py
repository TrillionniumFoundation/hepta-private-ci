import tempfile,sys,runpy
sys.dont_write_bytecode=True
r=base/'r4'
p=r/'step20/strict/pair57'
root=r/'step151-main/joint'
target=r/'step151-main/artifacts'
exe=target/'debug'
binary=exe/'deps/b04_ordinary-b45df9b484a6363c'
d=r/'step79dispatch'
weights=d/'step18-weight'
X=r/'step106/export'
cli=X/'build/debug/trnm-pon-node'
scr=X/'exchange106.py'
sel='ordinary_turn_denies_saved_fifth_after_stock_fourth_reopen'
rid='native162stock'
pins={binary:'63e58be60d4442f43415546a3102e8ac1783de2dff7fd2dc955240d482cd4a51',exe/'codex-hepta-agentd':'56c0322206f726899e3328cbc54fed0cd70d863414a445caff9939f05e24f54e',exe/'codex':'4987feec2e9472f226f6f43703d407ad437a56507230c4204331f1ab319074f5',exe/'hepta-infer-worker':'cbc295ad9267e9df7a100a9cd22134cf234089c7511c3ea9e0c5ea655e366239',exe/'hepta-cell-population':'1ea982ccae03d6bd37729583f1077818b6c5128c9e05c961f17695272bbe7c1c',cli:'fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9',scr:'3523975b695952c8fd66d9990c3d989f41daeabee1e80366e24e750fc7d6c940'}
for n,h in [["3","5c7ebdbd1b4e4040c01671b56dd025e4dcc4cb9d4021616947f2f69fe4010438"],["manifest.json","707ccca9df06536618ff269f34f216941c76ccbfebd9dcb9702b811f96747f60"],["0","98a4af355640c262083ac773a3a2049285bc8de4a7f8e0249d0388e959f2d784"],["4","9bcaf5eddc834831459493b8553493e10f5ad31c93c97c09c0788ffa8069c341"],["current.i16le","72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe"]]:pins[weights/n]=h
def seal():
 assert not (exe/'hepta-infer-worker-b04-retained').exists()
 assert pin((X/'verify106.py').read_bytes())=='439a87cb32246a502ed54a8d11a2f8cec2afdc68c640c104186691631dde8e0f'
 assert run('git','write-tree',cwd=root).strip()=='15075b208bc4e39fe034aced83775f62954987c5'and not run('git','diff','--name-only',cwd=root)
 assert (root/'codex-rs/Cargo.lock').read_bytes().count(b'878b8f9bbdd03b642ff9745283126232fa83210e')==6
 for f,h in pins.items():
  assert f.is_file()and not f.is_symlink()and pin(f.read_bytes())==h,f.name
seal()
roster=run(str(binary),'--list','--format','terse',cwd=root)
assert pin(roster.encode())=='53b7ea6ce079fcf5a58d63587c655254bef8393286ff9b3b63f0d9572408cd51'
assert sel+': test'in roster.splitlines()
m=runpy.run_path(str(scr))
print('verified',rid,sel,pins[binary],pins[cli],time.strftime('%FT%TZ',time.gmtime()),flush=True)
run_dir=d/rid
run_dir.mkdir(mode=0o700)
cfg={'HEPTA_B04_POPULATION_SHA256':pins[exe/'hepta-cell-population'],'HEPTA_B04_WORKER_SHA256':pins[exe/'hepta-infer-worker'],'HEPTA_B04_WEIGHT_ROOT':str(weights),'HEPTA_COGNITIVE_TEST_CODEX_EXE':str(exe/'codex'),'HEPTA_TEST_SOCKET_TMPDIR':'/var/tmp'}
with tempfile.TemporaryDirectory(prefix='x',dir='/var/tmp')as f:
 tmp=Path(f).resolve(strict=True)
 assert tmp.stat().st_mode&0o777==0o700
 session=m['prepare'](tmp,rid)
 print('prefix ready',time.strftime('%FT%TZ',time.gmtime()),flush=True)
 log=run_dir/'caller.log'
 env={**os.environ,**cfg,'RUST_MIN_STACK':'8388608','RUST_BACKTRACE':'0','TMPDIR':str(tmp),'TEMP':str(tmp),'TMP':str(tmp),'CARGO_TARGET_DIR':str(target),'CARGO_NET_OFFLINE':'true','PYTHONDONTWRITEBYTECODE':'1'}
 env.pop('HEPTA_B04_RETAINED_SHA256',None)
 cmd=[str(binary),'--ignored','--exact',sel,'--test-threads=1','--nocapture']
 start=time.monotonic()
 report=post=None
 with log.open('xb')as fd:
  child=subprocess.Popen(cmd,cwd=root/'codex-rs/hepta-agentd',env=env,stdout=fd,stderr=subprocess.STDOUT)
  try:report=m['relay'](session,lambda:child.poll()is None and time.monotonic()-start<600)
  except Exception as exc:print('relay',type(exc).__name__,str(exc)[:110],flush=True)
  rc=child.wait(timeout=640)
 print('exit',rc,round(time.monotonic()-start,3),log.stat().st_size,pin(log.read_bytes()),flush=True)
 rows=log.read_text(errors='replace').splitlines()
 for line in rows:
  if any(q in line for q in ['B04_FIFTH','B04_WINDOW','B04_STOCK','test result:','Error:','panicked at','assertion failed']):print(line[:237],flush=True)
 print('progress',session.actions,len(session.actions),report is not None,flush=True)
 if rc==0 and report is not None:
  post=m['after'](session)
  print('after',[u['active_depth']for u in post],flush=True)
 seal()
 assert rc==0 and post and [u['active_depth']for u in post]==[1,0]
 assert any('test result: ok. 1 passed' in row for row in rows)
 assert 'B04_FIFTH terminal_reopen=true unchanged=true provider_requests=5 deliveries=1 calls=8 frames=3'in rows
 assert 'B04_STOCK revision=3 fresh=true completed_journal=true prefix_only=false output_equal=true'in rows
 assert 'B04_STOCK revision=5 fresh=true completed_journal=true prefix_only=false output_equal=true grant=explicit old_invalid=true'in rows
 assert 'B04_STOCK fixture_closed=true home_removed=true retained_worker=false'in rows
 assert any('26 filtered out;' in row for row in rows)
 if sel.startswith('ordinary_turn_denies_'):
  assert 'B04_WINDOW attempt=3 pending=false ready=true new_window=false'in rows
  assert 'B04_FIFTH_REVOKED prior_revision=5 restarted=true same_replay=true source_denied=true time_valid=true caller_receipt=false history_denied=true saved_unchanged=true provider_requests=5 deliveries=1'in rows
 print('complete',rid,time.strftime('%FT%TZ',time.gmtime()),flush=True)
x=run('python3','-IBO','verify106.py','--linked','runs/'+rid,cwd=X)
print('checked',rid,pin(x.encode()),len(x),flush=True)
