import gzip,hashlib,io,json,os,pathlib,shutil,stat,subprocess,tarfile,time
R=pathlib.Path('/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc');S=R/'source'
P=R/'readout-descendant-c345-v1';P.mkdir()
origins=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def copy_file(source,relative,expected=None):
 source=pathlib.Path(source);assert source.is_file() and not source.is_symlink(),str(source)
 b=source.read_bytes()
 if expected is not None:assert sha(b)==expected,str(source)
 out=P/relative;out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists(),str(out);out.write_bytes(b)
 origins.append({'path':str(relative),'source':str(source),'bytes':len(b),'sha256':sha(b)})
 return b
def copy_dir(source,relative):
 source=pathlib.Path(source);assert source.is_dir() and not source.is_symlink(),str(source)
 for p in sorted(source.rglob('*')):
  assert not p.is_symlink(),str(p)
  if p.is_file():copy_file(p,pathlib.Path(relative)/p.relative_to(source))
final=json.loads((R/'final-source/FULL_SOURCE_MANIFEST.json').read_bytes())
base=json.loads((R/'BASE_SOURCE_MANIFEST.json').read_bytes())
tested=json.loads((R/'gate-source-agentd-attempt1/FULL_SOURCE_MANIFEST.json').read_bytes())
libs=json.loads((R/'gate-source-libs-attempt1/FULL_SOURCE_MANIFEST.json').read_bytes())
assert final['tree']=='2d6a8a440bc65764d6386013a894352fbaff4ca1'
assert final['codex_tree']=='57dd37d2332a8b84b07bc8e54da2ff95d7887ecc'
assert sha((R/'final-source/FULL_SOURCE_MANIFEST.json').read_bytes())=='d8af1ffa67749e6ab24ba70386674119da2b2b1763e9c7cf82dc20f5ec02acea'
assert len(final['files'])==13630 and len(base['files'])==13603
bm={x['path']:x for x in base['files']};fm={x['path']:x for x in final['files']};tm={x['path']:x for x in tested['files']}
assert set(bm)<=set(fm) and len(set(fm)-set(bm))==27
changed=[p for p,e in fm.items() if p not in bm or (e['mode'],e['blob'])!=(bm[p]['mode'],bm[p]['blob'])]
assert len(changed)==41 and all(p.endswith('.rs') for p in changed)
for e in final['files']:
 p=S/e['path'];b=os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
 assert len(b)==e['bytes'] and sha(b)==e['sha256'],e['path']
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==e['blob']
 if e['mode']=='120000':assert p.is_symlink()
 else:
  assert p.is_file() and not p.is_symlink()
  assert bool(p.stat().st_mode&0o111)==(e['mode']=='100755'),e['path']
for e in libs['files']:
 if e['path'].startswith(('codex-rs/hepta-neuron/','codex-rs/hepta-intelligence/')):
  assert (e['mode'],e['blob'])==(tm[e['path']]['mode'],tm[e['path']]['blob'])
for p in [p for p in bm if pathlib.Path(p).name in ['Cargo.toml','Cargo.lock','MODULE.bazel.lock','justfile','AGENTS.md']]:
 assert (bm[p]['mode'],bm[p]['blob'])==(fm[p]['mode'],fm[p]['blob']),p
roles=[
 ('正常库门槛','gate-libs-attempt1','libs'),
 ('--no-run 准备失败','gate-agentd-build-attempt1','no_run_prep'),
 ('Cargo build 测试编译失败','gate-agentd-build-attempt2','cargo_build_prep'),
 ('正常 Agentd 门槛','gate-agentd-attempt1','agentd'),
 ('scoped just fix','postprocess/fix-v1','fix'),
 ('just fmt','postprocess/fmt-v1','fmt')]
authority=json.loads((R/'AUTHORITATIVE_JOB_STATUS_V1.json').read_bytes())
am={x['role']:x['status'] for x in authority['records']};costs=[]
for label,folder,role in roles:
 r=json.loads((R/folder/'RESULT.json').read_bytes());a=am[role]
 assert a['exit_code']==r['exit_code'] and a['state'] in ['succeeded','failed']
 assert not a['cancelled'] and not a['timed_out']
 log=R/folder/('command.log' if role in ['fix','fmt'] else 'gate.log')
 assert sha(log.read_bytes())==r['log_sha256']
 costs.append({'event':label,'role':role,'job_id':a['job_id'],'result_path':folder+'/RESULT.json','result_sha256':sha((R/folder/'RESULT.json').read_bytes()),'exit_code':r['exit_code'],'wall_seconds':r['wall_seconds'],'child_user_cpu_seconds':r['child_user_cpu_seconds'],'child_system_cpu_seconds':r['child_system_cpu_seconds'],'child_maxrss_bytes_darwin':r['child_maxrss_bytes_darwin'],'log_sha256':r['log_sha256']})
for directory in ['inputs','c3-slot-v1','c5-production-combination-v1','c5-tests-combination-v2','compile-repair-v1','gate-source-libs-attempt1','gate-source-agentd-build-attempt1','gate-source-agentd-build-attempt2','gate-source-agentd-attempt1','final-source','gate-libs-attempt1','gate-agentd-build-attempt1','gate-agentd-build-attempt2','gate-agentd-attempt1','postprocess','qualification-summary-v1','independent-reviews']:
 copy_dir(R/directory,directory)
for filename in ['BASE_SOURCE_MANIFEST.json','SOURCE_ASSEMBLY_V1.json','PROTOCOL_C3_C4_C5_V1.md','PROTOCOL_C345_TEST_SCOPE_ADDENDUM_V1.md','PROTOCOL_RUNTIME_CONCURRENCY_BOUNDARY_V1.md','AUTHORITATIVE_JOB_STATUS_V1.json','OPERATION_SCRIPTS_V1.json','C3_SLOT_DRAFT_V1.json','C4_APPLICATION_V1.json','run-normal-gate-v1.py','run-normal-gate-v2.py','run-build-preparation-v1.py','run-postprocess-v1.py','NEXTEST_RUN_HELP_V1.txt']:
 copy_file(R/filename,filename)
copy_file(R/'MAIN_RESOURCE_AND_CLEANUP_PREFLIGHT_V1.json','environment/MAIN_RESOURCE_AND_CLEANUP_PREFLIGHT_V1.json','98ba0a376090dcdda7766bc1558b4fafb4f3202a6746849f3e2d2544d8d72ff8')
copy_file('/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/GENERATED_BUILD_OUTPUT_RETIRED_795c.json','environment/ORIGINAL_C1_C2_TARGET_RETIREMENT_MARKER.json','62b81f7f22d3ceb177ffbbbd605bec034b3c5db3264afc422934b41dc12358ac')
copy_file('/private/tmp/hepta-ridge-registered-adoption-d01ae8c518bc-v1/PROTOCOL_AND_REVIEW_C5_V1_ZH.md','inputs/c5-production-v1/PROTOCOL_AND_REVIEW_C5_V1_ZH.md','7a5f3cc6ed766701c8cc206e6e1935581e27dcfeb9dabaad449c94591e9bd857')
c3=pathlib.Path('/private/tmp/hepta-fixed-anchor-readout-d01ae8c518bc/v1')
raw=copy_file(c3/'PACKAGE_MANIFEST.json','inputs/c3-numerical-v1/PACKAGE_MANIFEST.json','7c0c9615ec6a22061d5c6e65d2ef2a079eb0fe674d051c8f08b93842b40cd429')
for item in json.loads(raw)['files']:
 copy_file(c3/item['path'],pathlib.Path('inputs/c3-numerical-v1')/item['path'],item['sha256'])
copy_file(c3/'APPLY_RECEIPT.json','inputs/c3-numerical-v1/APPLY_RECEIPT.json')
for name in ['AGENTS.md','justfile','scripts/format.py','scripts/run-nextest.py','scripts/just-shell.py','codex-rs/.config/nextest.toml','codex-rs/rustfmt.toml','codex-rs/rust-toolchain.toml','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/hepta-agentd/Cargo.toml','codex-rs/hepta-neuron/Cargo.toml','codex-rs/hepta-intelligence/Cargo.toml']:
 assert name in fm,name
 copy_file(S/name,pathlib.Path('environment/repository')/name,fm[name]['sha256'])
for item in authority['records']:
 job=item['status']['job_id'];d=pathlib.Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')/job
 for name in ['request.json','started.json','launch.json','child.json','exit.json','exit.witness.json','stdout.log','stderr.log']:
  copy_file(d/name,pathlib.Path('authority')/job/name)
table=['| 事件 | Wall s | Child user CPU s | Child system CPU s | Child max RSS bytes |','| --- | ---: | ---: | ---: | ---: |']
for c in costs:table.append('| '+c['event']+' | '+f"{c['wall_seconds']:.6f}"+' | '+f"{c['child_user_cpu_seconds']:.6f}"+' | '+f"{c['child_system_cpu_seconds']:.6f}"+' | '+str(c['child_maxrss_bytes_darwin'])+' |')
readme=(R/'README_TEMPLATE_C345_V1.md').read_text();assert readme.count('@@COST_TABLE@@')==1
readme=readme.replace('@@COST_TABLE@@','\n'.join(table))
(R/'README_9C3_C4_C5_20261221_ZH.md').write_text(readme);(P/'README.md').write_text(readme)
cost_record={'schema':'hepta.c345.measured-command-costs.v1','events':costs,'scope':'recorded six command-driver measurements, not whole-session wall/CPU and not a training-speed benchmark; Nextest test-only durations are nested within gate wall; child RSS is not summed concurrency RSS'}
(P/'COSTS.json').write_text(json.dumps(cost_record,indent=2)+'\n');(R/'COSTS_C345_V1.json').write_text(json.dumps(cost_record,indent=2)+'\n')
identity={'schema':'hepta.c345.source-identity.v1','base_tree':base['tree'],'base_codex_tree':base['codex_tree'],'final_tree':final['tree'],'final_codex_tree':final['codex_tree'],'base_paths':len(base['files']),'final_paths':len(final['files']),'changed_paths':changed,'new_paths':sorted(set(fm)-set(bm)),'source_bytes':sum(x['bytes'] for x in final['files']),'library_code_identical_between_library_and_agentd_tested_trees':True,'cargo_lock_and_build_control_files_unchanged':True,'no_tests_after_fix_or_fmt':True}
(P/'SOURCE_IDENTITY.json').write_text(json.dumps(identity,indent=2)+'\n')
copy_file(R/'seal-c345-v1.py','reproduction/seal-c345-v1.py')
copy_file(R/'README_TEMPLATE_C345_V1.md','reproduction/README_TEMPLATE_C345_V1.md','51921ec7d9433ba4951b2fa6eab61c1d3f8f693d98f54861d2849be4721133b6')
(P/'FILE_ORIGINS.json').write_text(json.dumps({'schema':'hepta.c345.file-origins.v1','files':origins},indent=2)+'\n')
files=[]
for path in sorted(P.rglob('*')):
 assert not path.is_symlink(),str(path)
 if path.is_file():
  b=path.read_bytes();files.append({'path':str(path.relative_to(P)),'bytes':len(b),'sha256':sha(b)})
assert len(files)<900 and sum(x['bytes'] for x in files)<64*1024*1024
manifest={'schema':'hepta.readout-descendant-c345.evidence-package.v1','root':P.name,'final_tree':final['tree'],'final_codex_tree':final['codex_tree'],'source_manifest_sha256':sha((P/'final-source/FULL_SOURCE_MANIFEST.json').read_bytes()),'qualification':{'library_pass':429,'agentd_pass':79,'default_helpers_skipped':4,'new_agentd_active':17,'retained_success_stdout_streams':0},'files':files}
mb=(json.dumps(manifest,indent=2)+'\n').encode();(P/'MANIFEST.json').write_bytes(mb)
tarpath=R/'HEPTA_READOUT_DESCENDANT_C345_20261221.tar.gz';temp=R/'HEPTA_READOUT_DESCENDANT_C345_20261221.tar.gz.part'
assert not tarpath.exists() and not temp.exists()
with temp.open('xb') as f:
 with gzip.GzipFile(fileobj=f,filename='',mode='wb',mtime=0,compresslevel=6) as gz:
  with tarfile.open(fileobj=gz,mode='w',format=tarfile.PAX_FORMAT) as tar:
   for path in sorted(P.rglob('*')):
    if not path.is_file():continue
    b=path.read_bytes();info=tarfile.TarInfo(P.name+'/'+str(path.relative_to(P)));info.size=len(b);info.mode=0o644;info.uid=0;info.gid=0;info.uname='';info.gname='';info.mtime=0
    tar.addfile(info,io.BytesIO(b))
 f.flush();os.fsync(f.fileno())
os.link(temp,tarpath);temp.unlink()
expected={x['path']:x for x in files};expected['MANIFEST.json']={'bytes':len(mb),'sha256':sha(mb)}
with tarfile.open(tarpath,'r:gz') as tar:
 members=tar.getmembers();assert len(members)==len(expected)
 seen=set()
 for m in members:
  assert m.isfile() and m.name.startswith(P.name+'/')
  relative=m.name[len(P.name)+1:];assert relative in expected and relative not in seen;seen.add(relative)
  b=tar.extractfile(m).read();e=expected[relative];assert len(b)==e['bytes'] and sha(b)==e['sha256'],relative
 assert seen==set(expected)
receipt={'schema':'hepta.c345.archive-receipt.v1','root':str(P),'manifest_path':str(P/'MANIFEST.json'),'manifest_sha256':sha(mb),'manifest_entries_excluding_self':len(files),'archive_path':str(tarpath),'archive_bytes':tarpath.stat().st_size,'archive_sha256':sha(tarpath.read_bytes()),'archive_regular_members':len(expected),'all_members_verified':True,'final_tree':final['tree'],'final_codex_tree':final['codex_tree'],'source_manifest_sha256':sha((P/'final-source/FULL_SOURCE_MANIFEST.json').read_bytes()),'patch_sha256':sha((P/'final-source/combined-source.patch').read_bytes()),'readme_path':str(R/'README_9C3_C4_C5_20261221_ZH.md'),'readme_bytes':len(readme.encode()),'readme_sha256':sha(readme.encode()),'source_paths':len(final['files']),'changed_paths':len(changed),'source_bytes':identity['source_bytes'],'published':False,'scope':'exact code and evidence package; root independently verifies/publishes; successful child stdout/PIDs and temporary databases were not retained by original normal profile'}
(R/'PACKAGE_RECEIPT_C345_V1.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
