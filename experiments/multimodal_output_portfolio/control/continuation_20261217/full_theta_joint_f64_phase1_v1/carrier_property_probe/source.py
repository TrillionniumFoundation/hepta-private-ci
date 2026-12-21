import pathlib,subprocess,json,re,os
rows=[x[3:] for x in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::")]
assert len(rows)==1
cg=pathlib.Path("/sys/fs/cgroup")/rows[0].lstrip("/")
unit=cg.name
assert re.fullmatch(r"hepta-runtime-job-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+\.service",unit)
before={n:(cg/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max")}
r=subprocess.run(["/usr/bin/systemctl","--user","set-property","--runtime",unit,"MemorySwapMax=0","RuntimeMaxSec=255s"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
assert len(r.stdout)<=4096 and len(r.stderr)<=4096
after={n:(cg/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max")}
print(json.dumps({"schema":"root-F64-bootstrap-property-diagnostic-v1","own_new_unit":unit,"returncode":r.returncode,"stdout":r.stdout.decode(),"stderr":r.stderr.decode(),"before":before,"after":after,"scientific_executions":0,"old_units_modified":False},sort_keys=True))
