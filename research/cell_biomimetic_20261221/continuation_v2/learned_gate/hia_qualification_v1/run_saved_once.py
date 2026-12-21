"""Single saved-only verifier process. No native, training or random generation."""
import hashlib,json,os,pathlib,resource,subprocess,sys,time
root=pathlib.Path("/home/qian-qi/hepta-cell-8250-learned-gate-hia-colab-v1")
run=root/"independent_archive_v1/extracted/run"
control=root/"postfetch_saved_verifier_control_v1"
control.mkdir()
out=root/"postfetch_saved_verification_v1"
if out.exists():raise FileExistsError(str(out))
pins=json.loads((run/"CAPSULE_RESULT.json").read_text())
argv=[sys.executable,str(run/"source/verify_native_saved.py"),"--reviewed-freeze",
"4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef",
"--run",str(run/"upstream"),"--native",str(run/"native_v1"),"--native-manifest-sha256",
pins["native_manifest_sha256"],"--input-manifest-sha256",pins["input_manifest_sha256"],
"--build",str(run/"build"),"--out",str(out)]
env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
start=time.perf_counter()
with (control/"stdout.txt").open("xb") as stdout,(control/"stderr.txt").open("xb") as stderr:
    p=subprocess.Popen(argv,cwd=run/"source",env=env,stdout=stdout,stderr=stderr)
    pid,status,usage=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status)
receipt={"schema":"hepta.learned_gate_hia.postfetch_saved_verifier_process.v1",
"argv":argv,"provider":"ROG CPU post-fetch verification, not Colab and not native execution",
"returncode":p.returncode,"attempts":1,"wall_seconds":time.perf_counter()-start,
"wait4_user_cpu_seconds":usage.ru_utime,"wait4_system_cpu_seconds":usage.ru_stime,
"wait4_total_cpu_seconds":usage.ru_utime+usage.ru_stime,"wait4_peak_rss_bytes":usage.ru_maxrss*1024,
"new_fits":0,"rng_draws":0,"native_calls":0,"outputs":[]}
for path in sorted(out.glob("*")):
    if path.is_file():
        raw=path.read_bytes();receipt["outputs"].append({"path":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
with (control/"PROCESS_RESULT.json").open("x") as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(p.returncode)
