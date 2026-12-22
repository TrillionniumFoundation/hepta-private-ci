from pathlib import Path
import json,hashlib,struct,math,tarfile,gzip,io,time,resource
start=time.perf_counter();cpu=time.process_time()
base=Path('/home/qian-qi/hepta-p15-causal-target-projection-d01ae8c518bc-v1')
src=base/'source-v1';out=src/'execution-v1'
freeze=json.loads((src/'FREEZE.json').read_text())
assert hashlib.sha256((src/'FREEZE.json').read_bytes()).hexdigest()=='7fe5af513d37d8f6462bdff510591acac8640de6f2b19c7ddb5c9a06484cfbf6'
expected={e['path'] for e in freeze['files']}|{'FREEZE.json'}
actual={str(p.relative_to(src)) for p in src.rglob('*') if p.is_file() and not p.is_relative_to(out)}
assert actual==expected
for e in freeze['files']:
 b=(src/e['path']).read_bytes();assert len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256']
fm=json.loads((out/'FINAL_OUTPUT_MANIFEST.json').read_text())
assert len(fm['files'])==17
assert {p.name for p in out.iterdir() if p.is_file()}=={e['path'] for e in fm['files']}|{'FINAL_OUTPUT_MANIFEST.json'}
for e in fm['files']:
 assert Path(e['path']).name==e['path']
 b=(out/e['path']).read_bytes();assert len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256']
launch=json.loads((out/'LAUNCH_RESULT.json').read_text());assert launch['success'] and launch['child_exit_code']==0 and launch['scientific_attempts']==1
checks=json.loads((out/'CHECKS.json').read_text());assert checks['all_passed'] and not checks['failures']
groups=[json.loads(line) for line in (out/'GROUPS.jsonl').read_text().splitlines()]
assert len(groups)==5029 and sum(len(g['cells']) for g in groups)==20116
for g in groups:
 assert g['domain'] in ('S','C') and 0<=g['time']<80 and g['members']
 assert g['visible_step_count']==g['time']+(g['domain']=='C')
 assert all(0<=p<32 for p in g['members'])
 assert [c['cell'] for c in g['cells']]==[4,5,6,7]
 for c in g['cells']:
  for k in ('sum_y','sum_y2','mean','sse','residual_sum','residual_square_sum'):
   assert len(c[k])==2 and int(c[k][1])>0
for name in ('PROJECTION_DISPLAY.f64le','RESIDUAL_DISPLAY.f64le'):
 b=(out/name).read_bytes();assert len(b)==163840 and all(math.isfinite(x[0]) for x in struct.iter_unpack('<d',b))
assert (out/'ASSIGNMENT.i32le').stat().st_size==20480
assert (out/'CONTEXT_FRAMES.f32le').stat().st_size==5120
total=sum(p.stat().st_size for p in out.iterdir() if p.is_file());assert total<16777216
readback={'schema':'hepta.p15.causal-projection.readback.v1','source_files_verified':15,'output_files_verified':18,'output_bytes':total,'all_5029_group_records_parsed':True,'all_20116_group_cell_fraction_records_parsed':True,'display_f64_count':40960,'new_projection_or_fit_computations':0,'native_calls':0,'source_freeze_sha256':hashlib.sha256((src/'FREEZE.json').read_bytes()).hexdigest(),'final_output_manifest_sha256':hashlib.sha256((out/'FINAL_OUTPUT_MANIFEST.json').read_bytes()).hexdigest(),'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
with (base/'READBACK_RESULT.json').open('x') as f:json.dump(readback,f,indent=2);f.write('\n')
extra=['RESULTS_AND_BOUNDARIES_20261221_ZH.md','EXECUTION_RAW_RECEIPTS.json','RUNTIME_PRECHECK_V2.json','SOURCE_RECEIVER_RECEIPT.json','READBACK_RESULT.json','READBACK_AND_PACKAGE_SCRIPT.py']
paths=sorted([p for p in src.rglob('*') if p.is_file()]+[base/n for n in extra])
entries=[]
for p in paths:
 b=p.read_bytes();entries.append({'path':str(p.relative_to(base)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
pm={'schema':'hepta.p15.causal-projection.delivery.v1','files':entries,'content_files':len(entries),'manifest_self_excluded':True}
with (base/'PACKAGE_MANIFEST.json').open('x') as f:json.dump(pm,f,indent=2);f.write('\n')
paths.append(base/'PACKAGE_MANIFEST.json')
archive=base/'P15_CAUSAL_PROJECTION_RESULTS_20261221_V1.tar.gz'
with archive.open('xb') as raw:
 with gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as gz:
  with tarfile.open(fileobj=gz,mode='w') as tf:
   for p in sorted(paths):
    b=p.read_bytes();info=tarfile.TarInfo('p15-causal-projection-v1/'+str(p.relative_to(base)));info.size=len(b);info.mode=0o644;info.mtime=0;tf.addfile(info,io.BytesIO(b))
receipt={'archive':str(archive),'archive_bytes':archive.stat().st_size,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'content_files':len(entries),'regular_tar_entries_including_manifest':len(paths),'manifest_sha256':hashlib.sha256((base/'PACKAGE_MANIFEST.json').read_bytes()).hexdigest(),'readback':readback,'packaging_elapsed_wall_seconds':time.perf_counter()-start,'packaging_cpu_seconds':time.process_time()-cpu}
with (base/'PACKAGE_RECEIPT.json').open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps(receipt,indent=2))
