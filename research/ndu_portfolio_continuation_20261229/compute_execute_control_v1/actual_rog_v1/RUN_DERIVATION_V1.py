import hashlib,json,os,resource,runpy,sys,time,traceback
from pathlib import Path
p=json.load(sys.stdin);os.umask(0o077);allowed=sorted(os.sched_getaffinity(0));assert allowed
os.sched_setaffinity(0,allowed[:1]);resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
C=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229');S=C/'compute_execute_control_source_v1';A=C/'execution/compute_execute_control_derived_actual_v1'
assert not A.exists();A.mkdir(mode=0o700)
def ident(path):
 b=path.read_bytes();return dict(path=str(path),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def write_json(name,value):
 with (A/name).open('xb') as f:f.write((json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode());f.flush();os.fsync(f.fileno())
with (A/'RUN_DERIVATION_V1.py').open('xb') as f:f.write(p['wrapper'].encode())
review=C/'root_compute_execute_review_v1/REVIEW.json'
assert ident(review)['sha256']=='8f10aafd1d6db43d0d46915e6bc82d3d75e4e70ffb750138c7025ec8099894b9'
r=json.loads(review.read_text());assert r['derivation_authorization']['one_unique_run'] and r['derivation_authorization']['timeout_seconds']==5
pins=r['source_identities']+list(r['original_input_identities'].values())
before={}
for row in pins:
 path=Path(row['path']);identity=ident(path);assert identity['bytes']==row['bytes'] and identity['sha256']==row['sha256'];before[str(path)]={k:identity[k] for k in ['bytes','sha256']}
source=S/'derive_thresholds.py';ids=S/'ACTUAL_INPUT_IDENTITIES_V1.json';out=A/'DERIVED_THRESHOLDS.json'
assert ident(source)['sha256']=='d62ab9c619c333fb675fb583511a2ebf8df5e66e5c00a24e9bb6c1bde25abdff'
assert ident(ids)['sha256']=='24b640442130f825bca98e450556de9459964a5e47133c8b8087888479bb1885'
resources=dict(affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),externally_requested_cpu_quota_percent=100,externally_requested_memory_max_bytes=134217728,externally_requested_timeout_seconds=5)
write_json('SOURCE_BEFORE.json',before);write_json('RESOURCES.json',resources)
sys.argv=[str(source),'--identities',str(ids),'--output',str(out)];started=time.monotonic();code=0;error=None
try:runpy.run_path(str(source),run_name='__main__')
except BaseException as exc:
 code=1;error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc());traceback.print_exc()
elapsed=time.monotonic()-started
after={k:{j:ident(Path(k))[j] for j in ['bytes','sha256']} for k in before}
unchanged=before==after;assert unchanged
write_json('SOURCE_AFTER.json',after)
receipt=dict(schema='hepta.compute-execute-fraction-run.v1',passed=code==0 and error is None and unchanged and elapsed<5,scientific_exit_code=code,elapsed_seconds=elapsed,resources=resources,input_and_sources_unchanged=unchanged,source=ident(source),original_input_manifest=ident(ids),root_review=ident(review),result=ident(out) if out.is_file() else None,error=error,new_model_calls=0,new_native_calls=0,new_scalar_root_solves=0,training_updates=0,only_fraction_derivation=True)
write_json('RUN_RECEIPT.json',receipt)
print(json.dumps(dict(passed=receipt['passed'],result=receipt['result'],receipt=ident(A/'RUN_RECEIPT.json'),elapsed_seconds=elapsed,new_model_calls=0,new_native_calls=0,new_scalar_root_solves=0),sort_keys=True))
raise SystemExit(0 if receipt['passed'] else 1)
