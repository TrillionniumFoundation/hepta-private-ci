"""One bounded dependency setup; never a scientific forward or a retry."""
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time
from owner import bound,verify,write,digest

p,pin=verify()
if os.environ.get("GITHUB_RUN_ATTEMPT")!="1":raise ValueError("no automatic setup rerun")
out=Path(sys.argv[1]);out.mkdir(mode=0o700,exist_ok=False)
soft=Path(sys.argv[2]).resolve();omni=Path(sys.argv[3]).resolve()
sources=json.loads((Path(__file__).parent/"AUTHOR_SOURCES.json").read_bytes())["files"]
for row in sources:
    root=soft if row["repository_full_name"]==p["author_repository"] else omni
    raw=(root/row["path"]).read_bytes()
    if len(raw)!=row["bytes"] or digest(raw)!=row["sha256"]:raise ValueError("checkout source identity")
for root,expected in [(soft,p["author_commit"]),(omni,p["omnilearned_commit"])]:
    # Local checkout metadata only; no remote process or credential read.
    import subprocess
    actual=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    if actual!=expected:raise ValueError("original author Git ref")
write(out/"CLAIM.json",dict(protocol_sha256=pin,author_sources_verified=True,
    python=sys.version,source_commit=os.environ.get("GITHUB_SHA"),scientific_forwards=0))
pip=[sys.executable,"-m","pip","install","--disable-pip-version-check","--no-input","--no-cache-dir","--retries","0","--timeout","30"]
commands=[
    pip+["--index-url","https://download.pytorch.org/whl/cpu","torch==2.6.0+cpu"],
    pip+["numpy==2.2.6","einops==0.8.2","scipy==1.15.3","torchdiffeq==0.2.5",
         "setuptools==75.8.0","wheel==0.45.1","hatchling==1.27.0","hatch-vcs==0.4.0"],
    pip+["--no-deps","--no-build-isolation",str(omni),str(soft)],
]
start=time.monotonic();used=0.;steps=[]
for i,command in enumerate(commands):
    result=bound(command,out/f"SETUP_{i}.log",p["limits"]["setup_cpu_seconds"]-used,
        p["limits"]["setup_wall_seconds"]-(time.monotonic()-start),30)
    steps.append(result);write(out/f"SETUP_{i}.json",result)
    if result["complete_wait4_cpu_seconds"] is not None:used+=result["complete_wait4_cpu_seconds"]
    if not result["reaped"] or not result["cleanup_confirmed"] or result["returncode"]!=0 or result["timeout"] or result["error"]:
        write(out/"RESULT.json",dict(complete=False,steps=steps,scientific_forwards=0,protocol_sha256=pin))
        raise SystemExit(1)
installed=sorted((dist.metadata["Name"],dist.version) for dist in importlib.metadata.distributions())
write(out/"RESULT.json",dict(complete=used<=p["limits"]["setup_cpu_seconds"],
    steps=steps,complete_child_wait4_cpu_seconds=used,wall_seconds=time.monotonic()-start,
    installed_distributions=installed,scientific_forwards=0,protocol_sha256=pin,
    package_resolution_note="Exact five numerical distributions and author imports; dependency transitive versions recorded, not a pre-existing wheel-lock claim."))
if used>p["limits"]["setup_cpu_seconds"]:raise SystemExit(1)
