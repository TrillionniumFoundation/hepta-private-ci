import pathlib,json,hashlib,subprocess,sys,os,time,datetime,resource
root=pathlib.Path("/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/independent_review")
data=json.loads("{\"commit\":\"97f64ce1f620acba5a364fab660ddca21735e671\",\"files\":{\"audit_finish.py\":\"854a95b712a7d79143b35e2c1a00959775ed30e24c69ff0ff6ab7ea726259b9f\",\"audit_metrics.py\":\"2255de6ffbf55594254952a23fc7969e9c0371b42ae83f14aed9f98f2d973aad\",\"INPUTS.json\":\"b09a28dcb25d89bb54f1d8b60ca05626b8f786abb1f7626d808de6d8bbbdb49e\",\"README_ZH.md\":\"a2b61262d31c42c9da61165872a48d0a1f2f9936fd112d77b3dbc1d3dcfdeefa\"},\"verification\":[{\"name\":\"audit_finish.py\",\"commit\":\"97f64ce1f620acba5a364fab660ddca21735e671\",\"git_blob\":\"7ad18fb537b44505d9596c9a137357d8c8b9ab0c\",\"sha256\":\"854a95b712a7d79143b35e2c1a00959775ed30e24c69ff0ff6ab7ea726259b9f\",\"exact\":true},{\"name\":\"audit_metrics.py\",\"commit\":\"97f64ce1f620acba5a364fab660ddca21735e671\",\"git_blob\":\"5c24370effb9000c9d8864e8c4f2fbfbed7377f9\",\"sha256\":\"2255de6ffbf55594254952a23fc7969e9c0371b42ae83f14aed9f98f2d973aad\",\"exact\":true},{\"name\":\"INPUTS.json\",\"commit\":\"97f64ce1f620acba5a364fab660ddca21735e671\",\"git_blob\":\"55ac70b532a0469f485b4f292ba662c809183920\",\"sha256\":\"b09a28dcb25d89bb54f1d8b60ca05626b8f786abb1f7626d808de6d8bbbdb49e\",\"exact\":true},{\"name\":\"README_ZH.md\",\"commit\":\"97f64ce1f620acba5a364fab660ddca21735e671\",\"git_blob\":\"73f505d2291fd7c09a6c8e61ff0379aa8e150c7f\",\"sha256\":\"a2b61262d31c42c9da61165872a48d0a1f2f9936fd112d77b3dbc1d3dcfdeefa\",\"exact\":true}]}")
e=root/'execution_v1';e.mkdir(exist_ok=True)
with (e/'CLAIM.json').open('x') as f: json.dump({'source_commit':data['commit'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},f)
def hashes(): return {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in data['files']}
assert hashes()==data['files']
(e/'SOURCE_VERIFICATION.json').write_text(json.dumps(data,indent=2)+'\n')
base=pathlib.Path('/workspace/scratch/81f07e346b54/natural36_audit/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features')
args=[sys.executable,str(root/'audit_finish.py'),'--run-bundle',str(root.parent/'ORIGINAL_RESULTS.zip'),'--prefix-bundle',str(base/'shared_prefix_20261218/independent_v2/results/ORIGINAL_RESULTS.zip'),'--original-root',str(base/'desktop_admission_v3/results/desktop_science_20261217_v1'),'--output',str(root/'results_v1'),'--source-commit',data['commit']]
env=os.environ.copy()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[k]='1'
env['PYTHONDONTWRITEBYTECODE']='1'
start=datetime.datetime.now(datetime.timezone.utc).isoformat();clock=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
(e/'START.json').write_text(json.dumps({'source_commit':data['commit'],'started_utc':start,'command':args,'source_sha256':data['files'],'outer_wall_seconds':150,'cpu_seconds':120,'address_space_bytes':1073741824,'threads':1},indent=2)+'\n')
def limits():
 resource.setrlimit(resource.RLIMIT_CPU,(120,123));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
timed_out=False
with (e/'STDOUT.raw.txt').open('xb') as out,(e/'STDERR.raw.txt').open('xb') as err:
 try: completed=subprocess.run(args,cwd=root,env=env,stdout=out,stderr=err,timeout=150,preexec_fn=limits);exit_code=completed.returncode
 except subprocess.TimeoutExpired:exit_code=124;timed_out=True
end=resource.getrusage(resource.RUSAGE_CHILDREN);after=hashes()
record={'source_commit':data['commit'],'started_utc':start,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'exit_code':exit_code,'timed_out':timed_out,'wall_seconds':time.perf_counter()-clock,'child_user_cpu_seconds':end.ru_utime-before.ru_utime,'child_system_cpu_seconds':end.ru_stime-before.ru_stime,'child_peak_rss_kib':end.ru_maxrss,'source_unchanged':after==data['files'],'source_after_sha256':after}
(e/'END.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
print((e/'STDOUT.raw.txt').read_text())
print((e/'STDERR.raw.txt').read_text())
raise SystemExit(exit_code if after==data['files'] else 125)
