import pathlib,json,hashlib,subprocess,sys,os,time,datetime,resource
root=pathlib.Path('/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/event_control/duration_grid_v1')
binding=json.loads("{\"source_commit\":\"ca09d5b56cd4d660c99d6afcd7f41e0f2332b37c\",\"files\":{\"grid_control.py\":\"2f03e84579d239f1fea90145578da1cbe310821e70cf4bbefc2d0379d94d2237\",\"grid_oracle.py\":\"01b31c042d57b18f2e6886d616e242818543b3aa34a2908cdbf9328469de7f60\",\"verify.py\":\"30ddc48ba5f253b869d594c14416f0a20313141bf832605d92092fc1a550a869\",\"METHOD_ZH.md\":\"4462cdfbc6f0cba7f09cc9558e46d0abfc27d8b1a3056fd4a2bb52a465eaad32\",\"../contract.py\":\"d88fd2def5d70f6ee6c5a64c741575405e648acae47624142baa23b5f586c890\",\"../control.py\":\"d3262ea1d9bec853cd1d967f2d091c4aa5f97026fe3f67df33c97e673d3f94ae\",\"../oracle.py\":\"5f38b22e5285fb683a37b7e2237cca16f572723220edad5527a620f7e37c09e6\",\"../closed_leaf_v2/closed_leaf.py\":\"587ce403f53c4bdc206cd33974a3a70513a5a8a41345e2aa588b3d8c3a645d20\",\"../closed_leaf_v2/control_fast.py\":\"b9355dd87141f1b4b1f82c1a9a24dd816f8fd6d1638619dcbecd1d0e22550a14\",\"../../CONTROLLED_DURATION_AND_BUDGET_ZH.md\":\"658f395efc364f06e6ae662c81087a0fd3a807b64ba88e4aaad173ef3a3fda4c\",\"PROTOCOL.json\":\"3f8644a32b5edecce4e34275b60d2b3f3ac6efd93a597278f9dec4a96216f36e\"},\"readback\":[{\"name\":\"grid_control.py\",\"git_blob\":\"b9e5e6f98cceb89b8c8dd4b2cb12e8cc6ee45cd7\",\"sha256\":\"2f03e84579d239f1fea90145578da1cbe310821e70cf4bbefc2d0379d94d2237\",\"exact\":true},{\"name\":\"grid_oracle.py\",\"git_blob\":\"bdacc7896b06d5f2a66bf4e21c6862676d158c75\",\"sha256\":\"01b31c042d57b18f2e6886d616e242818543b3aa34a2908cdbf9328469de7f60\",\"exact\":true},{\"name\":\"verify.py\",\"git_blob\":\"86f4abf814765c8c38d2398d451228cdb282264e\",\"sha256\":\"30ddc48ba5f253b869d594c14416f0a20313141bf832605d92092fc1a550a869\",\"exact\":true},{\"name\":\"METHOD_ZH.md\",\"git_blob\":\"1240ad54d59ef05ea95b49b61c98c7566092515f\",\"sha256\":\"4462cdfbc6f0cba7f09cc9558e46d0abfc27d8b1a3056fd4a2bb52a465eaad32\",\"exact\":true},{\"name\":\"../contract.py\",\"git_blob\":\"9368df21766ba1f2d459111ee151f9e931b86f42\",\"sha256\":\"d88fd2def5d70f6ee6c5a64c741575405e648acae47624142baa23b5f586c890\",\"exact\":true},{\"name\":\"../control.py\",\"git_blob\":\"f058b03e78292358875dbe9ddc402ae1c151b411\",\"sha256\":\"d3262ea1d9bec853cd1d967f2d091c4aa5f97026fe3f67df33c97e673d3f94ae\",\"exact\":true},{\"name\":\"../oracle.py\",\"git_blob\":\"2e6cedd7cca207b73b862d8b60eb113abb1ae836\",\"sha256\":\"5f38b22e5285fb683a37b7e2237cca16f572723220edad5527a620f7e37c09e6\",\"exact\":true},{\"name\":\"../closed_leaf_v2/closed_leaf.py\",\"git_blob\":\"e725f4e121cdb90553bc34e0531b4a926ffacc51\",\"sha256\":\"587ce403f53c4bdc206cd33974a3a70513a5a8a41345e2aa588b3d8c3a645d20\",\"exact\":true},{\"name\":\"../closed_leaf_v2/control_fast.py\",\"git_blob\":\"39e70f8386f810ca1b42bab29a5543c9865eb324\",\"sha256\":\"b9355dd87141f1b4b1f82c1a9a24dd816f8fd6d1638619dcbecd1d0e22550a14\",\"exact\":true},{\"name\":\"../../CONTROLLED_DURATION_AND_BUDGET_ZH.md\",\"git_blob\":\"29f99a0b022b9524589d2f131579f958ef2ec3cf\",\"sha256\":\"658f395efc364f06e6ae662c81087a0fd3a807b64ba88e4aaad173ef3a3fda4c\",\"exact\":true},{\"name\":\"PROTOCOL.json\",\"git_blob\":\"fbe35766ebca358441b99d6333036c27b5bcc275\",\"sha256\":\"3f8644a32b5edecce4e34275b60d2b3f3ac6efd93a597278f9dec4a96216f36e\",\"exact\":true}]}")
e=root/'execution_v1';e.mkdir(exist_ok=False)
(e/'CLAIM.json').write_text(json.dumps({'source_commit':binding['source_commit'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
def hashes():return {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in binding['files']}
assert hashes()==binding['files']
(e/'SOURCE_VERIFICATION.json').write_text(json.dumps(binding,indent=2)+'\n')
args=[sys.executable,str(root/'verify.py'),'--published-commit',binding['source_commit'],'--output',str(root/'results_v1')]
env=os.environ.copy()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[k]='1'
env['PYTHONDONTWRITEBYTECODE']='1'
record={'source_commit':binding['source_commit'],'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'command':args,'outer_wall_seconds':480,'per_process_cpu_seconds':300,'per_process_address_space_bytes':3221225472,'source_sha256':binding['files']}
(e/'START.json').write_text(json.dumps(record,indent=2)+'\n')
def limits():
 resource.setrlimit(resource.RLIMIT_CPU,(300,303))
 resource.setrlimit(resource.RLIMIT_AS,(3221225472,3221225472))
clock=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN);timed_out=False
with (e/'STDOUT.raw.txt').open('xb') as out,(e/'STDERR.raw.txt').open('xb') as err:
 try:
  done=subprocess.run(args,cwd=root,env=env,stdout=out,stderr=err,timeout=480,preexec_fn=limits)
  code=done.returncode
 except subprocess.TimeoutExpired:code=124;timed_out=True
after=resource.getrusage(resource.RUSAGE_CHILDREN);final=hashes()
record.update(completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wall_seconds=time.perf_counter()-clock,exit_code=code,timed_out=timed_out,child_user_cpu_seconds=after.ru_utime-before.ru_utime,child_system_cpu_seconds=after.ru_stime-before.ru_stime,child_peak_rss_kib=after.ru_maxrss,source_unchanged=final==binding['files'],source_after_sha256=final)
(e/'END.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
print((e/'STDOUT.raw.txt').read_text())
print((e/'STDERR.raw.txt').read_text())
raise SystemExit(code if record['source_unchanged'] else 125)
