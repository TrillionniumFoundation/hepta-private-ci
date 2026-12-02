from pathlib import Path
import subprocess, json, hashlib, datetime, time, os, sys
ROOT=Path('/home/qian-qi/neuron-metrics-wal-windows-84ee-worktree')
EV=Path('/home/qian-qi/neuron-metrics-wal-windows-84ee-evidence')
TARGET=Path('/home/qian-qi/neuron-metrics-wal-windows-84ee-target')
BASE='0855b1ed0d52b43f0f301e72816e98c225c796ca'
TEST='codex-rs/hepta-infer-worker-host/src/neuron_microbatch_tests.rs'
ENV=dict(os.environ)
SETTINGS={
    'CARGO_TARGET_DIR':str(TARGET),
    'CARGO_BUILD_JOBS':'2',
    'CARGO_INCREMENTAL':'0',
    'CARGO_PROFILE_DEV_DEBUG':'0',
    'CARGO_PROFILE_TEST_DEBUG':'0',
    'RUSTY_V8_ARCHIVE':'/tmp/codex-package/rusty-v8-150.4.0-x86_64-unknown-linux-gnu/librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz',
    'RUSTY_V8_SRC_BINDING_PATH':'/tmp/codex-package/rusty-v8-150.4.0-x86_64-unknown-linux-gnu/src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs',
}
ENV.update(SETTINGS)
def run(name,args,cwd=None,required=True,extra_env=None):
    log=EV/(name+'.log')
    receipt=EV/(name+'.json')
    if log.exists() or receipt.exists(): raise SystemExit('Refusing to overwrite evidence '+name)
    started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    before=time.monotonic()
    env=ENV.copy()
    if extra_env: env.update(extra_env)
    print(json.dumps({'starting':name,'command':args,'cwd':str(cwd) if cwd else None}),flush=True)
    with log.open('wb') as out:
        p=subprocess.run(args,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
    row={'name':name,'command':args,'cwd':str(cwd) if cwd else None,'started_at':started,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-before,'exit_code':p.returncode,'log':log.name,'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'environment_overrides':SETTINGS|dict(extra_env or {})}
    receipt.write_text(json.dumps(row,indent=2)+'\n')
    print(json.dumps(row),flush=True)
    print(log.read_text(errors='replace')[-7000:],flush=True)
    if required and p.returncode: raise SystemExit(p.returncode)
    return p.returncode
def snapshot(name,compare=None):
    paths=json.loads((EV/'source-inputs-before-edit.json').read_text())
    values={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
    out=EV/(name+'.json')
    if out.exists(): raise SystemExit('Refusing to overwrite '+name)
    out.write_text(json.dumps(values,indent=2,sort_keys=True)+'\n')
    changes=[]
    if compare:
        old=json.loads((EV/(compare+'.json')).read_text())
        changes=[p for p in old if values.get(p)!=old[p]]
    print(json.dumps({'snapshot':name,'input_count':len(values),'compared_with':compare,'changed_inputs':changes}),flush=True)
    return values,changes
def focused():
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if head!=BASE: raise SystemExit('Starting head changed '+head)
    values,changes=snapshot('source-inputs-candidate','source-inputs-before-edit')
    if changes!=[TEST]: raise SystemExit('Unexpected input changes '+repr(changes))
    run('candidate-diff',['git','diff','--',TEST],ROOT)
    run('candidate-add',['git','add','--',TEST],ROOT)
    run('candidate-commit',['git','commit','-m','test(neuron): release metrics WAL lock before fixture reads'],ROOT)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    metadata={'starting_pr_head':BASE,'tested_source_head':head,'source_tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=ROOT,text=True).strip(),'platform':'Linux x86_64; this local run is not Windows execution','environment_overrides':SETTINGS,'scope':['codex-hepta-neuron','codex-hepta-infer-worker-host'],'profile_path':'codex-rs/.config/nextest.toml','profile_sha256':values['codex-rs/.config/nextest.toml'],'full_wal_test_timeout_seconds':60,'profile_retries':1,'source_input_count':len(values),'fixture_lifecycle_diff_only':True}
    (EV/'candidate-metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(metadata),flush=True)
    run('io-before-focused',['vmstat','1','3'])
    (EV/'io-pressure-before-focused.txt').write_text(Path('/proc/pressure/io').read_text())
    code=run('focused-original-test',['just','test','--locked','-p','codex-hepta-infer-worker-host','-E','test(full_metrics_wal_rejects_batch_before_backend)','--test-threads','2'],ROOT/'codex-rs',required=False)
    _,changes=snapshot('source-inputs-after-focused','source-inputs-candidate')
    if changes: raise SystemExit('Source changed during focused gate '+repr(changes))
    raise SystemExit(code)
if __name__=='__main__':
    if sys.argv[1:] == ['focused']: focused()
    else: raise SystemExit('Choose an explicit phase')
