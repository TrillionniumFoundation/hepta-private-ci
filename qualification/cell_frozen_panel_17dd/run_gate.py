from pathlib import Path
import hashlib,json,os,subprocess,sys,time
ROOT=Path('/home/qian-qi/hepta-frozen-panel-17dd-source')
OUT=Path('/home/qian-qi/hepta-frozen-panel-17dd-evidence')
TARGET=Path('/home/qian-qi/hepta-cell-preflight-17dd-target')
BASE='976a066054d7ced46319d8a3d60373b250a46859'
def run(phase):
    gate=OUT/phase
    gate.mkdir(exist_ok=False)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if head!=BASE:raise RuntimeError('unexpected source head '+head)
    env=dict(os.environ,CARGO_TARGET_DIR=str(TARGET),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0')
    env['PATH']='/home/qian-qi/.cargo/bin:'+env['PATH']
    command=['just','test','-p','codex-hepta-neuron','--offline','--test-threads','2']
    if phase in ['focused','green']:
        command+=['-E','test(frozen_base_panel_reduces_physical_forwards_with_exact_q24_selection) | test(frozen_panel_refuses_request_identity_changes_without_new_physical_work)']
    names=subprocess.check_output(['git','ls-files','-z','--','codex-rs','scripts','patches','bazel','AGENTS.md','justfile','MODULE.bazel','MODULE.bazel.lock','defs.bzl'],cwd=ROOT).decode().split('\0')
    def snapshots():
        return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names if n and (ROOT/n).is_file()}
    before=snapshots()
    (gate/'source_before.json').write_text(json.dumps(before,sort_keys=True)+'\n')
    tools={name:subprocess.run([name,'--version'],cwd=ROOT/'codex-rs',env=env,capture_output=True,text=True).stdout for name in ['rustc','cargo','just','cargo-nextest']}
    (gate/'metadata.json').write_text(json.dumps({'head':head,'command':command,'tools':tools,'target':str(TARGET),'jobs':2,'source_files':len(before)},indent=2)+'\n')
    (gate/'source.diff').write_bytes(subprocess.check_output(['git','diff','--binary'],cwd=ROOT))
    started=time.monotonic()
    with (gate/'stdout.log').open('wb') as out,(gate/'stderr.log').open('wb') as err:
        result=subprocess.run(command,cwd=ROOT/'codex-rs',env=env,stdout=out,stderr=err)
    elapsed=time.monotonic()-started
    after=snapshots()
    (gate/'source_after.json').write_text(json.dumps(after,sort_keys=True)+'\n')
    receipt={'phase':phase,'head':head,'command':command,'exit_code':result.returncode,'elapsed_seconds':elapsed,'source_files':len(before),'source_unchanged':before==after,'changed_source':[n for n in before if before[n]!=after.get(n)],'logs':{n:{'sha256':hashlib.sha256((gate/n).read_bytes()).hexdigest(),'bytes':(gate/n).stat().st_size} for n in ['stdout.log','stderr.log','source.diff']}}
    (gate/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)
if __name__=='__main__':run(sys.argv[1])
