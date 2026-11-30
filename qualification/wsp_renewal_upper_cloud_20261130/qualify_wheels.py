"""One public-software qualification; no research input, entropy or model."""
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import sysconfig
import time
import cloud_dependencies as D

start=time.monotonic();root=Path(sys.argv[1]);root.mkdir(mode=0o700,exist_ok=False)
manifest=json.loads((Path(__file__).parent/"WHEELS.json").read_bytes())
record=dict(schema="hepta-public-numpy-wheel-qualification-v1",actual_scientific_models=0,
    entropy_draws=0,graph_builds=0,manifest_sha256=D.digest(D.canonical(manifest)),packages={},completed=False)
def budget():
    if D.cpu()>180 or time.monotonic()-start>240:raise TimeoutError("public package qualification budget")
try:
    current=sys.implementation.cache_tag
    if current not in manifest["records"]:raise ValueError("qualification interpreter ABI")
    for tag,row in manifest["records"].items():
        work={};directory=root/tag;directory.mkdir();file=directory/"package.whl"
        package=D.download(row,file,manifest,work,budget)
        members,space=D.unpack(file,directory/"site",manifest,work,budget)
        record["packages"][tag]=dict(package=package,storage=space,work=work,
            members_manifest_sha256=D.digest(D.canonical(members)))
        file.unlink();D.sync(directory)
        if tag!=current:shutil.rmtree(directory/"site")
    site=(root/current/"site").resolve()
    command="import hashlib,json,numpy,pathlib,os; p=pathlib.Path(numpy._core._multiarray_umath.__file__); print(json.dumps({'version':numpy.__version__,'extension_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'extension_bytes':p.stat().st_size,'extension_relative':str(p.resolve().relative_to(pathlib.Path(os.environ['PYTHONPATH']).resolve()))}))"
    env=dict(os.environ,PYTHONPATH=str(site),PYTHONNOUSERSITE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
    result=subprocess.run([sys.executable,"-B","-S","-c",command],env=env,cwd=root,capture_output=True,timeout=30)
    record["current_import"]=dict(returncode=result.returncode,stdout=result.stdout.decode(),stderr=result.stderr.decode())
    if result.returncode:raise RuntimeError("owned whole wheel import failed")
    actual=json.loads(result.stdout)
    if actual["version"]!="2.3.5":raise ValueError("actual NumPy version")
    budget();record["completed"]=True
except BaseException as error:
    record["error"]=repr(error);raise
finally:
    record["cpu_seconds"]=D.cpu();record["wall_seconds"]=time.monotonic()-start
    D.save(root/"PUBLIC_WHEEL_RESULT.json",D.canonical(record))
    print("PUBLIC_WHEEL_RESULT="+json.dumps(record,sort_keys=True,allow_nan=False))
