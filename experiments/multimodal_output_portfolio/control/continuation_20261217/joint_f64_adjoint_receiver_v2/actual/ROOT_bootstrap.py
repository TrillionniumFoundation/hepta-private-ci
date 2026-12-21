import os,sys,pathlib,json,subprocess,re,hashlib
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-joint-f64-adjoint-reception-v2")
source=root/"source"/"receive_joint_f64.py"; inputs=root/"INPUT.json"
assert source.is_file() and not source.is_symlink() and hashlib.sha256(source.read_bytes()).hexdigest()=="b4eac31de8ef86837c27c9ee8855aea6e2a652174b37d77710874b775fd999c9"
assert inputs.is_file() and not inputs.is_symlink() and hashlib.sha256(inputs.read_bytes()).hexdigest()=="586930a972be2fca89fbd972606321e815960380731bcca72836a90936b8b20e"
assert not (root/"actual_one").exists()
rows=[line[3:] for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")];assert len(rows)==1
cg=pathlib.Path("/sys/fs/cgroup")/rows[0].lstrip("/");unit=cg.name
assert unit.startswith("hepta-runtime-job-") and unit.endswith(".service") and re.fullmatch("[0-9a-f]+-[0-9a-f]+-[0-9a-f]+",unit[len("hepta-runtime-job-"):-len(".service")])
assert 0 in os.sched_getaffinity(0)
change=subprocess.run(["/usr/bin/systemctl","--user","set-property","--runtime",unit,"MemorySwapMax=0"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
assert len(change.stdout)<=4096 and len(change.stderr)<=4096 and change.returncode==0
os.sched_setaffinity(0,{0})
limits={n:(cg/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max")}
assert limits=={"memory.max":"536870912","memory.swap.max":"0","cpu.max":"100000 100000"}
assert os.sched_getaffinity(0)=={0} and os.getpriority(os.PRIO_PROCESS,0)==15
print(json.dumps({"schema":"root-joint-f64-receiver-bootstrap-v2","input_sha256":"586930a972be2fca89fbd972606321e815960380731bcca72836a90936b8b20e","source_sha256":"b4eac31de8ef86837c27c9ee8855aea6e2a652174b37d77710874b775fd999c9","own_unit":unit,"limits":limits,"affinity":[0],"nice":15,"bootstrap_systemctl_calls":1,"receiver_subprocesses":0},sort_keys=True),flush=True)
exe="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
os.execv(exe,[exe,"-B",str(source),"--input-sha256","586930a972be2fca89fbd972606321e815960380731bcca72836a90936b8b20e"])
