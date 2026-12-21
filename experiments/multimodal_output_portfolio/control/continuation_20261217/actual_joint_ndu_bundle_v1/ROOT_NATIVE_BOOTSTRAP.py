import os,sys,pathlib,json,subprocess,re,hashlib
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-actual-joint-ndu-bundle-functional-v1")
source=root/"source"/"run_joint_functional.py"; inputs=root/"INPUT.json"
assert source.is_file() and not source.is_symlink() and hashlib.sha256(source.read_bytes()).hexdigest()=="18d44020b16809649f5a3020b1905167b84b474f78da5d9f4391f290632f6036"
assert inputs.is_file() and not inputs.is_symlink() and hashlib.sha256(inputs.read_bytes()).hexdigest()=="20be6c4f02194966a7424d4be79e6c38d67220959bc47c9aaa2a5feed77b2114"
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
print(json.dumps({"schema":"root-joint-functional-bootstrap-v1","input_sha256":"20be6c4f02194966a7424d4be79e6c38d67220959bc47c9aaa2a5feed77b2114","source_sha256":"18d44020b16809649f5a3020b1905167b84b474f78da5d9f4391f290632f6036","own_unit":unit,"limits":limits,"affinity":[0],"nice":15,"bootstrap_systemctl_calls":1,"science_subprocesses":0},sort_keys=True),flush=True)
exe="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
os.execv(exe,[exe,"-B",str(source),"--input",str(inputs),"--input-sha256","20be6c4f02194966a7424d4be79e6c38d67220959bc47c9aaa2a5feed77b2114"])
