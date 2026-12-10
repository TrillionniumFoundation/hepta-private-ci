import json, pathlib, subprocess, os, time, hashlib, sys
root=pathlib.Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/neuron-ready-bridge-v1');source=root/'source';out=root/'validation-v5';out.mkdir(exist_ok=False)
plan=json.loads((root/'GATE_PLAN_V5.json').read_text());patch=json.loads((root/'patch-v5.json').read_text())
for item in patch['files']:assert hashlib.sha256((source/item['path']).read_bytes()).hexdigest()==item['sha256'],item['path']
toolroot=pathlib.Path('/home/qian-qi/hepta-main494-fullsuite-d46ba1d741f5-20261208');rust='/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin'
env=os.environ.copy();settings={'PATH':rust+':'+str(toolroot/'tools')+':/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin','RUSTUP_TOOLCHAIN':'1.96.0','CARGO_HOME':str(root/'cargo-home'),'CARGO_TARGET_DIR':str(root/'target'),'TMPDIR':str(root/'tmp'),'CARGO_BUILD_JOBS':'2','CARGO_NET_OFFLINE':'true','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_INCREMENTAL':'0','RUSTY_V8_ARCHIVE':str(toolroot/'v8/librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz'),'RUSTY_V8_SRC_BINDING_PATH':str(toolroot/'v8/src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs')};env.update(settings)
commands=[[str(toolroot/'tools/just')]+c[1:] for c in plan['commands']]
record={'base':plan['base'],'patch_sha256':plan['patch_sha256'],'commands':commands,'environment':settings,'cwd':str(source/'codex-rs'),'results':[],'new_tests_in_patch':{'neuron':7,'agentd':10},'old_19_not_rerun':True}
for executable in ['rustc','cargo']:
 record[executable]=subprocess.check_output([rust+'/'+executable,'--version'],env=env,text=True).strip()
(out/'command.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({'started':str(out),'rustc':record['rustc'],'commands':commands}),flush=True)
for i,command in enumerate(commands):
 started=time.monotonic();print(json.dumps({'running':i,'command':command}),flush=True)
 with (out/f'{i}.stdout').open('wb') as so,(out/f'{i}.stderr').open('wb') as se:
  completed=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
 result={'index':i,'exit_code':completed.returncode,'seconds':time.monotonic()-started};record['results'].append(result);(out/'command.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(result),flush=True)
 print((out/f'{i}.stderr').read_text(errors='replace')[-13000:],flush=True)
 if completed.returncode:sys.exit(completed.returncode)
