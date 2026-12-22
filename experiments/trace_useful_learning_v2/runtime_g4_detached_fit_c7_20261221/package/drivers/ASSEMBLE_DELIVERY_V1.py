import os,pathlib,json,hashlib,shutil,tarfile,gzip,re,stat
root=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1');src=root/'source';out=root/'delivery-v1'
if out.exists():raise RuntimeError('create-only delivery already exists')
d=json.loads((root/'DELIVERY_INPUT_V1.json').read_bytes());final=json.loads((root/'final-source-v2/FREEZE.json').read_bytes())
if final['final_tree']!='ce11cfc0fa46c9d997969c9e2a14ae081cfb6aa1':raise RuntimeError('final tree differs')
def sha(b):return hashlib.sha256(b).hexdigest()
def jwrite(p,obj):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as f:f.write(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def copy_file(a,b):
 if not a.is_file() or a.is_symlink():raise RuntimeError('not regular '+str(a))
 b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(a,b)
def copy_dir(a,b):
 if not a.is_dir():raise RuntimeError('missing source directory '+str(a))
 shutil.copytree(a,b)
out.mkdir()
for name,value in d['authorities'].items():
 p=root/'authority'/name
 if p.exists():
  if p.read_text()!=value:raise RuntimeError('authority overwrite refused '+name)
 else:
  with p.open('x') as f:f.write(value)
for folder in ['candidate-v1','gate-attempt1','postprocess-v1','resource-preflight-v1','packaging-repair-v1','authority','final-source-v2']:
 copy_dir(root/folder,out/folder)
copy_file(root/'final-source-v1/FULL_SOURCE_MANIFEST.json',out/'packaging-repair-v1/FAILED_V1_FULL_SOURCE_MANIFEST.json')
for name in ['GATE_ATTEMPT1.py','POSTPROCESS_FIX_V1.py','POSTPROCESS_FORMAT_V1.py','CREATE_FINAL_SOURCE_V1.py','CREATE_FINAL_SOURCE_V2.py','ASSEMBLE_DELIVERY_V1.py']:
 copy_file(root/name,out/'drivers'/name)
(out/'drivers/EXTRACT_NATIVE_CASE_LEDGER_V1.py').write_text(d['case_parser'])
copy_file(root/'PROTOCOL_C7C_V1.md',out/'protocol/PROTOCOL_C7C_V1.md')
copy_file(root/'BASELINE_FULL_SOURCE_MANIFEST.json',out/'baseline/BASELINE_FULL_SOURCE_MANIFEST.json')
for path in ['AGENTS.md','justfile','scripts/format.py','scripts/run-nextest.py','scripts/just-shell.py','codex-rs/.config/nextest.toml','codex-rs/rust-toolchain.toml','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/hepta-agentd/Cargo.toml','codex-rs/hepta-neuron/Cargo.toml','MODULE.bazel.lock','package.json','pnpm-lock.yaml']:
 copy_file(src/path,out/'source-context'/path)
a=pathlib.Path('/private/tmp/hepta-readout-g4-sources-d01ae8c518bc-v1/delivery-v1')
for path in ['SOURCE_TRANSITIONS.json','JUNIT_RECOVERY.json','TEST_CASES.json','AUTHORITY_STATUS_RAW.json','baseline/BASELINE_IDENTITY.json','baseline/BASELINE_FULL_SOURCE_MANIFEST.json','postprocess-v1/FORMAT_RESULT.json','postprocess-v1/FORMAT_METADATA_RECOVERY.md']:
 copy_file(a/path,out/'inherited-history/c7a'/path)
for part in ['gate-attempt1','gate-attempt2']:
 for p in (a/part).iterdir():
  if p.is_file() and p.name!='FULL_SOURCE_MANIFEST.json':copy_file(p,out/'inherited-history/c7a'/part/p.name)
b=pathlib.Path('/private/tmp/hepta-readout-g4-authorization-d01ae8c518bc-v1/C7B_SOURCE_ADMISSION_CANCELLED_20261221.tar.gz')
expected='9c61e94d46947ebb24e8714278df735870e954a8b0e5f1888b412c7f12f89d74'
if sha(b.read_bytes())!=expected:raise RuntimeError('original cancelled package mismatch')
selected=[]
with tarfile.open(b,'r:gz') as t:
 for m in t.getmembers():
  parts=pathlib.PurePosixPath(m.name).parts
  if not m.isfile() or len(parts)<2:continue
  rel=pathlib.PurePosixPath(*parts[1:])
  if rel.is_absolute() or '..' in rel.parts:raise RuntimeError('unsafe archive member')
  use=(str(rel).startswith('cancelled-event-v1/') or str(rel).startswith('retirement/') or str(rel) in ['EXECUTION_EVENTS.json','API_OBSERVATIONS.json','baseline/BASELINE_IDENTITY.json','candidate-v1/MANIFEST.json'])
  if not use:continue
  data=t.extractfile(m).read();p=out/'inherited-history/c7b'/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  selected.append({'archive_path':m.name,'relative_path':str(rel),'bytes':len(data),'sha256':sha(data)})
jwrite(out/'inherited-history/C7B_ORIGIN.json',{'archive_path':str(b),'archive_bytes':b.stat().st_size,'archive_sha256':expected,'selected_original_members':selected,'no_old_complete_pass_claim':True})
(out/'inherited-history/README.md').write_text('These are original event subsets copied without changing their bytes. C7.1a keeps its original failure, targeted repair and JUnit recovery boundaries. C7B retains the actual cancelled event, retirement evidence and partial output, not a successful complete gate. The complete current C7.3 qualification is a distinct event in gate-attempt1. Original full packages remain independently preserved; this subset does not pretend to reproduce every member of those packages.\n')
fix=json.loads((out/'postprocess-v1/FIX_RESULT.json').read_bytes());fmt=json.loads((out/'postprocess-v1/FORMAT_RESULT.json').read_bytes())
jwrite(out/'postprocess-v1/CHANGE_CLASSIFICATION.json',{'source':'actual normal just fix/fmt before/after files','fix_retained_changes':[],'fix_restored_unrelated_changes':fix['changes'],'format_selected_paths':json.loads((out/'postprocess-v1/FORMAT_START.json').read_bytes())['paths'],'format_actual_changes':[dict(e,classification='normal rustfmt crate export ordering' if e['path'].endswith('/src/lib.rs') else 'normal rustfmt layout, indentation and wrapping; complete before/after retained') for e in fmt['changes']],'manual_semantic_changes_after_gate':False,'functional_tests_rerun_after_postprocess':False})
report=d['report'].replace('@@FINAL_TREE@@',final['final_tree']).replace('@@CODEX_TREE@@',final['final_codex_tree'])
(out/'README.md').write_text(report)
links=[]
for dest in re.findall(r'\]\(([^)]+)\)',report):
 if '://' in dest or dest.startswith('#'):continue
 p=out/dest.split('#')[0]
 if not p.is_file():raise RuntimeError('broken report link '+dest)
 links.append(dest)
jwrite(out/'REPORT_LINK_CHECK.json',{'document':'README.md','checked_links':links,'missing':[]})
rows=[]
for p in sorted(out.rglob('*')):
 if p.is_symlink():raise RuntimeError('delivery symlink')
 if not p.is_file():continue
 b=p.read_bytes();rows.append({'path':str(p.relative_to(out)),'bytes':len(b),'sha256':sha(b),'mode':oct(stat.S_IMODE(p.stat().st_mode))})
jwrite(out/'MANIFEST.json',{'schema':'hepta.c7c.delivery.manifest.v1','files':rows,'count':len(rows),'bytes':sum(x['bytes'] for x in rows),'manifest_self_excluded':True})
archive=root/'c7c-detached-g4-fit-final-v1.tar.gz'
if archive.exists():raise RuntimeError('archive already exists')
prefix='c7c-detached-g4-fit-final-v1'
all_files=[p for p in sorted(out.rglob('*')) if p.is_file()]
dirs={pathlib.PurePosixPath(prefix)}
for p in all_files:
 rel=pathlib.PurePosixPath(prefix)/p.relative_to(out).as_posix()
 dirs.update(rel.parents)
dirs.discard(pathlib.PurePosixPath('.'))
with archive.open('xb') as raw:
 with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as gz:
  with tarfile.open(fileobj=gz,mode='w',format=tarfile.PAX_FORMAT) as t:
   for p in sorted(dirs,key=lambda x:(len(x.parts),str(x))):
    info=tarfile.TarInfo(str(p));info.type=tarfile.DIRTYPE;info.mode=0o755;info.mtime=0;t.addfile(info)
   for p in all_files:
    info=t.gettarinfo(str(p),arcname=prefix+'/'+p.relative_to(out).as_posix());info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
    with p.open('rb') as f:t.addfile(info,f)
expected_map={prefix+'/'+str(p.relative_to(out)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in all_files}
with tarfile.open(archive,'r:gz') as t:
 members=t.getmembers();actual={m.name:m for m in members if m.isfile()}
 if set(actual)!=set(expected_map):raise RuntimeError('archive path set differs')
 if any(not m.isfile() and not m.isdir() for m in members):raise RuntimeError('archive special member')
 for name,m in actual.items():
  data=t.extractfile(m).read()
  if len(data)!=expected_map[name]['bytes'] or sha(data)!=expected_map[name]['sha256']:raise RuntimeError('archive byte mismatch '+name)
receipt={'schema':'hepta.c7c.delivery.receipt.v1','directory':str(out),'archive_path':str(archive),'archive_bytes':archive.stat().st_size,'archive_sha256':sha(archive.read_bytes()),'archive_total_members':len(members),'archive_regular_files':len(actual),'archive_directories':sum(m.isdir() for m in members),'manifest_sha256':sha((out/'MANIFEST.json').read_bytes()),'report_sha256':sha((out/'README.md').read_bytes()),'final_tree':final['final_tree'],'final_codex_tree':final['final_codex_tree'],'archive_exact_byte_verification':True,'native_junit_sha256':sha((out/'gate-attempt1/NATIVE_JUNIT.xml').read_bytes()),'functional_tests_run_by_packager':False}
jwrite(root/'DELIVERY_RECEIPT_V1.json',receipt);print(json.dumps(receipt))
