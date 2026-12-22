"""Build a bounded, self-contained private cloud pilot with live progress."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

HERE=Path(__file__).resolve().parent
FILES=("neuron.py","numpy_oracle.py","qualify.py","train_pilot.py",
       "data/pendigits_train_only.npz","upstream/qvi_model.py","DATA_PROVENANCE.json")
stream=io.BytesIO()
manifest={}
with tarfile.open(fileobj=stream,mode="w") as archive:
    for name in FILES:
        data=(HERE/name).read_bytes()
        manifest[name]={"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)}
        info=tarfile.TarInfo(name)
        info.size,info.mtime,info.mode=len(data),0,0o600
        archive.addfile(info,io.BytesIO(data))
package=base64.b64encode(gzip.compress(stream.getvalue(),compresslevel=9,mtime=0)).decode()
program=r'''import base64,gzip,hashlib,io,json,os,pathlib,signal,subprocess,sys,tarfile,threading,time
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",CUBLAS_WORKSPACE_CONFIG=":4096:8")
base=pathlib.Path("/kaggle/working")
root=base/"hcsn_qvi_temporal_b851_v1"
root.mkdir(exist_ok=False)
payload=base64.b64decode(PACKAGE_TOKEN)
source_manifest=MANIFEST_TOKEN
with tarfile.open(fileobj=io.BytesIO(payload),mode="r:gz") as archive:
    for member in archive:
        name=pathlib.PurePosixPath(member.name)
        if not member.isfile() or name.is_absolute() or ".." in name.parts:
            raise ValueError("Unsafe package member")
        path=root/member.name
        path.parent.mkdir(parents=True,exist_ok=True)
        data=archive.extractfile(member).read()
        if hashlib.sha256(data).hexdigest()!=source_manifest[member.name]["sha256"]:
            raise ValueError("Source package identity changed")
        path.write_bytes(data)
(root/"SOURCE_PACKAGE.json").write_text(json.dumps(source_manifest,indent=2)+"\n")
began=time.monotonic()
stages=[]
try:
    for script in ("qualify.py","train_pilot.py"):
        for name,entry in source_manifest.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest()!=entry["sha256"]:
                raise ValueError("Source modified between qualification and training")
        available=max(1.,3450.-(time.monotonic()-began))
        print(json.dumps({"stage":script,"starting":True,"timeout_remaining":available}),flush=True)
        log=root/(script+".log")
        process=subprocess.Popen([sys.executable,"-u",script],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                 text=True,bufsize=1,start_new_session=True)
        def forward_output():
            with log.open("w") as target:
                for line in process.stdout:
                    target.write(line);target.flush();print(line,end="",flush=True)
        thread=threading.Thread(target=forward_output,daemon=True)
        thread.start()
        try:
            code=process.wait(timeout=available)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL)
            code=process.wait()
            stages.append({"script":script,"timed_out":True,"returncode":code})
            thread.join(5)
            break
        thread.join(5)
        stages.append({"script":script,"timed_out":False,"returncode":code})
        if code:break
    success=len(stages)==2 and all(row["returncode"]==0 for row in stages)
    launch={"success":success,"stages":stages,"elapsed_seconds":time.monotonic()-began}
except Exception as error:
    launch={"success":False,"stages":stages,"exception_type":type(error).__name__,"exception":str(error)}
(root/"LAUNCH.json").write_text(json.dumps(launch,indent=2)+"\n")
files={}
for path in sorted(root.rglob("*")):
    if path.is_file() and "__pycache__" not in path.parts:
        data=path.read_bytes()
        files[str(path.relative_to(root))]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
(root/"MANIFEST.json").write_text(json.dumps(files,indent=2)+"\n")
artifact=base/"HCSN_QVI_PILOT_B851.tar.gz"
with tarfile.open(artifact,"w:gz") as archive:
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            archive.add(path,arcname="qvi_temporal/"+str(path.relative_to(root)),recursive=False)
print(json.dumps({"launch":launch,"artifact_bytes":artifact.stat().st_size,"artifact_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest()}),flush=True)
'''
program=program.replace("PACKAGE_TOKEN",repr(package)).replace("MANIFEST_TOKEN",repr(manifest))
(HERE/"cloud_launcher.py").write_text(program)
(HERE/"CLOUD_SOURCE_MANIFEST.json").write_text(json.dumps({"files":manifest,"launcher_bytes":len(program.encode()),
    "launcher_sha256":hashlib.sha256(program.encode()).hexdigest()},indent=2)+"\n")
print(json.dumps({"bytes":len(program.encode()),"sha256":hashlib.sha256(program.encode()).hexdigest()}))
