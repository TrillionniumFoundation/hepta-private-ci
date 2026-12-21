import os,sys,pathlib,json,subprocess,re,hashlib
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-actual-joint-f64-adjoint-functional-v2")
source=root/"source"/"run_joint_functional.py"; inputs=root/"INPUT.json"
assert source.is_file() and not source.is_symlink() and hashlib.sha256(source.read_bytes()).hexdigest()=="7ef0f0665c0a6a063ff76cc2d6048a4db2c1f514b1d4b5647e7b414559b2617d"
assert inputs.is_file() and not inputs.is_symlink() and hashlib.sha256(inputs.read_bytes()).hexdigest()=="fd76bd674fcf73f63748c61d604a45142d255f52c126db52d08bab7d320e9436"
assert not (root/"actual_one").exists()
rows=[line[3:] for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")];assert len(rows)==1
cg=pathlib.Path("/sys/fs/cgroup")/rows[0].lstrip("/");unit=cg.name
assert unit.startswith("hepta-runtime-job-") and unit.endswith(".service") and re.fullmatch("[0-9a-f]+-[0-9a-f]+-[0-9a-f]+",unit[len("hepta-runtime-job-"):-len(".service")])
assert 0 in os.sched_getaffinity(0)
change=subprocess.run(["/usr/bin/systemctl","--user","set-property","--runtime",unit,"MemorySwapMax=0"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
assert len(change.stdout)<=4096 and len(change.stderr)<=4096 and change.returncode==0
os.sched_setaffinity(0,{0})
limits={n:(cg/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max")}
assert limits=={"memory.max":"1073741824","memory.swap.max":"0","cpu.max":"100000 100000"}
assert os.sched_getaffinity(0)=={0} and os.getpriority(os.PRIO_PROCESS,0)==15
print(json.dumps({"schema":"root-joint-f64-functional-bootstrap-v2","input_sha256":"fd76bd674fcf73f63748c61d604a45142d255f52c126db52d08bab7d320e9436","source_sha256":"7ef0f0665c0a6a063ff76cc2d6048a4db2c1f514b1d4b5647e7b414559b2617d","own_unit":unit,"limits":limits,"affinity":[0],"nice":15,"bootstrap_systemctl_calls":1,"science_subprocesses":0},sort_keys=True),flush=True)
exe="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
os.execv(exe,[exe,"-B",str(source),"--input",str(inputs),"--input-sha256","fd76bd674fcf73f63748c61d604a45142d255f52c126db52d08bab7d320e9436"])
