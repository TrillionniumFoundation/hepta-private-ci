from pathlib import Path
import json,os,subprocess,time,hashlib
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
root.mkdir(exist_ok=False)
env=os.environ.copy();env['GIT_TERMINAL_PROMPT']='0'
records=[]
def run(label,args,cwd=None,stdin=None,timeout=240):
 t=time.monotonic()
 p=subprocess.run(args,cwd=cwd,env=env,input=stdin,capture_output=True,text=True,timeout=timeout)
 (root/(label+'.stdout')).write_text(p.stdout)
 (root/(label+'.stderr')).write_text(p.stderr)
 records.append({'label':label,'command':args,'exit_code':p.returncode,'wall_seconds':time.monotonic()-t})
 (root/'SOURCE_PREP_OPERATIONS.json').write_text(json.dumps(records,indent=2)+'\n')
 assert p.returncode==0,(label,p.stderr[-4000:])
 return p.stdout
repo=root/'checkout'
run('00_clone',['git','clone','--filter=blob:none','--no-checkout','--depth=1','--single-branch','--branch','research/pft-same-hidden-ed55cd-20261227','https://github.com/TrillionniumFoundation/hepta-private-ci.git',str(repo)])
head=run('01_head',['git','rev-parse','HEAD'],repo).strip()
assert head=='a088b487b014aac584cd6ba4098d994bde79ddb3',head
run('02_sparse_init',['git','sparse-checkout','init','--no-cone'],repo)
patterns='/codex-rs/**\n/scripts/**\n/.cargo/**\n/AGENTS.md\n/justfile\n!/codex-rs/hepta-bao-adapter/qa/evidence/validation-20260908.json\n'
run('03_sparse_set',['git','sparse-checkout','set','--no-cone','--stdin'],repo,patterns)
run('04_checkout',['git','checkout','--detach',head],repo)
assert not (repo/'codex-rs/hepta-bao-adapter/qa/evidence/validation-20260908.json').exists()
status=run('05_status',['git','status','--porcelain'],repo).strip()
assert status=='',status
env['RUSTUP_TOOLCHAIN']='1.96.0'
rustc=run('06_rustc',['/home/qian-qi/.cargo/bin/rustc','--version'],repo).strip()
cargo=run('07_cargo',['/home/qian-qi/.cargo/bin/cargo','--version'],repo).strip()
out={'commit':head,'root_tree':run('08_tree',['git','rev-parse','HEAD^{tree}'],repo).strip(),'codex_tree':run('09_codex_tree',['git','rev-parse','HEAD:codex-rs'],repo).strip(),'checkout':str(repo),'rustc':rustc,'cargo':cargo,'qa_validation_file_present':False,'research_directory_present':(repo/'research').exists(),'scoped_agent_instructions':[str(p.relative_to(repo)) for path in ['codex-rs/hepta-neuron','codex-rs/hepta-agentd'] for p in (repo/path).glob('AGENTS.md')],'operations':records}
(root/'SOURCE_PREPARATION.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
