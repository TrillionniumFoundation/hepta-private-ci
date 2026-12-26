import sys,os,json,pathlib,subprocess,time,fcntl,hashlib,resource,stat
root=pathlib.Path('/home/qian-qi/hepta-edge-status-dcd208d0bfcd')
source=root/'source'
phase='ingress-boundaries'
commands={'ingress-boundaries':['just','test','--locked','--offline','-p','codex-hepta-agentd','-p','codex-hepta-infer-worker-host','--lib','-E','test(capture_rejects_changed_payload_identity_transport_and_terminal) | test(unsuccessful_settlement_and_capacity_never_publish_a_success_sample) | test(native_config_rejects_a_different_writer_with_identical_trust) | test(native_readiness_and_actual_fleet_generation_fence_every_request)','--test-threads','2','--retries','0']}
command=commands[phase]; out=root/phase; out.mkdir()
cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
lock=cache.parent/'runner.lock'
fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW); meta=os.fstat(fd)
if (meta.st_dev,meta.st_ino)!=(2050,55876396) or not stat.S_ISREG(meta.st_mode): raise RuntimeError('original lock identity changed')
fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
def hashes():
 return {str(p.relative_to(source)):hashlib.sha256(p.read_bytes()).hexdigest() for package in ['hepta-agentd','hepta-infer-worker-host','hepta-agent-protocol'] for p in sorted((source/'codex-rs'/package).rglob('*.rs'))}
before=hashes(); (out/'source-before.json').write_text(json.dumps(before,indent=2)+'\n')
receipt={'source_baseline_commit':'4bc24cc98e5ed93657a8f53b2df42b56ceee9d32','source_projection':'native copy originally matched all 11434 non-qualification blobs of 8f3ad9; 4bc has the two byte-verified Cell edge fixes and evidence-only additions','phase':phase,'command':command,'cwd':str(source/'codex-rs'),'rustc':subprocess.check_output(['rustc','--version'],env=env,text=True).strip(),'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'cache':str(cache),'lock':str(lock),'lock_identity':[meta.st_dev,meta.st_ino]}
(out/'started.json').write_text(json.dumps(receipt,indent=2)+'\n'); print(json.dumps(receipt),flush=True)
start=time.monotonic(); r0=resource.getrusage(resource.RUSAGE_CHILDREN)
with (out/'stdout.log').open('wb') as stdout,(out/'stderr.log').open('wb') as stderr:
 result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=stdout,stderr=stderr,check=False)
r1=resource.getrusage(resource.RUSAGE_CHILDREN); after=hashes()
(out/'source-after.json').write_text(json.dumps(after,indent=2)+'\n')
receipt.update({'exit_code':result.returncode,'wall_seconds':time.monotonic()-start,'child_user_seconds':r1.ru_utime-r0.ru_utime,'child_system_seconds':r1.ru_stime-r0.ru_stime,'changed_paths':[p for p in set(before)|set(after) if before.get(p)!=after.get(p)],'logs':{name:{'bytes':(out/name).stat().st_size,'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest()} for name in ['stdout.log','stderr.log']}})
(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
sys.exit(result.returncode)
