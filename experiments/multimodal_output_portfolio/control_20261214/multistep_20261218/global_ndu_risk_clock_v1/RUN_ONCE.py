import pathlib,json,hashlib,subprocess,sys,os,time,datetime,resource
root=pathlib.Path('/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/global_ndu_risk_clock_v1')
binding=json.loads("{\"source_commit\":\"e8278aba866c347d86d48e688955085c1d51e85a\",\"files\":{\"clock.py\":\"d362279d7d0af7abb6a50bdf298d59ae9b946a4a6fadc1404fb01d8e3e036fb3\",\"enumerate_paths.py\":\"9ec72da514a3190bbf165a375d5466d65f1e0accee68992d9703290702d5bc39\",\"verify.py\":\"78f93255e5392377022482e52487d987c4e2a92cbadcb27fa4391cbb2cbdcbfa\",\"PROTOCOL.json\":\"a0ad7d919bfede3766c5a337f4a55c8d1900ba97f053344f36d5827f546cd774\",\"DERIVATION_ZH.md\":\"00ddb67a6db39897557657e08a9b124aa0d42ed86b06a74a14574f14dd45597a\",\"SOURCE_FREEZE.json\":\"57a53eb1c4b615c62853f828868c60d9eb60dcdb707175c6c8ca1513c316ac10\"},\"checks\":[{\"name\":\"clock.py\",\"git_blob\":\"dd6fe8f6eb67cb1331273798552580141b3c06b7\",\"sha256\":\"d362279d7d0af7abb6a50bdf298d59ae9b946a4a6fadc1404fb01d8e3e036fb3\",\"exact\":true},{\"name\":\"enumerate_paths.py\",\"git_blob\":\"b75f287397010e6f9b2a9c08be63625ab9c23186\",\"sha256\":\"9ec72da514a3190bbf165a375d5466d65f1e0accee68992d9703290702d5bc39\",\"exact\":true},{\"name\":\"verify.py\",\"git_blob\":\"20cf467eca01507521531fdec4cb304c4f50b4ee\",\"sha256\":\"78f93255e5392377022482e52487d987c4e2a92cbadcb27fa4391cbb2cbdcbfa\",\"exact\":true},{\"name\":\"PROTOCOL.json\",\"git_blob\":\"0e0279ea675b2cc0135162363a46f440e3ca53d0\",\"sha256\":\"a0ad7d919bfede3766c5a337f4a55c8d1900ba97f053344f36d5827f546cd774\",\"exact\":true},{\"name\":\"DERIVATION_ZH.md\",\"git_blob\":\"410abf478bc0b5dfe8a44584eabe89df2f9a009d\",\"sha256\":\"00ddb67a6db39897557657e08a9b124aa0d42ed86b06a74a14574f14dd45597a\",\"exact\":true},{\"name\":\"SOURCE_FREEZE.json\",\"git_blob\":\"1be8b5c73b55cfcf6bfd8f01537cd6d823833be1\",\"sha256\":\"57a53eb1c4b615c62853f828868c60d9eb60dcdb707175c6c8ca1513c316ac10\",\"exact\":true}]}")
e=root/'execution_v1'
e.mkdir(exist_ok=False)
(e/'CLAIM.json').write_text(json.dumps({'source_commit':binding['source_commit'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
def hashes():return {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in binding['files']}
assert hashes()==binding['files']
(e/'SOURCE_VERIFICATION.json').write_text(json.dumps(binding,indent=2)+'\n')
args=[sys.executable,str(root/'verify.py'),'--output',str(root/'results_v1'),'--source-commit',binding['source_commit']]
env=os.environ.copy()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[k]='1'
env['PYTHONDONTWRITEBYTECODE']='1'
start=datetime.datetime.now(datetime.timezone.utc).isoformat()
record={'source_commit':binding['source_commit'],'started_utc':start,'command':args,'outer_wall_seconds':60,'per_process_cpu_seconds':30,'per_process_address_space_bytes':536870912,'source_sha256':binding['files']}
(e/'START.json').write_text(json.dumps(record,indent=2)+'\n')
def limits():
 resource.setrlimit(resource.RLIMIT_CPU,(30,33))
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
clock=time.perf_counter()
before=resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out=False
with (e/'STDOUT.raw.txt').open('xb') as out,(e/'STDERR.raw.txt').open('xb') as err:
 try:
  done=subprocess.run(args,cwd=root,env=env,stdout=out,stderr=err,timeout=60,preexec_fn=limits)
  code=done.returncode
 except subprocess.TimeoutExpired:
  code=124;timed_out=True
after=resource.getrusage(resource.RUSAGE_CHILDREN)
final=hashes()
record.update(completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wall_seconds=time.perf_counter()-clock,exit_code=code,timed_out=timed_out,child_user_cpu_seconds=after.ru_utime-before.ru_utime,child_system_cpu_seconds=after.ru_stime-before.ru_stime,child_peak_rss_kib=after.ru_maxrss,source_unchanged=final==binding['files'],source_after_sha256=final)
(e/'END.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
print((e/'STDOUT.raw.txt').read_text())
print((e/'STDERR.raw.txt').read_text())
raise SystemExit(code if record['source_unchanged'] else 125)
