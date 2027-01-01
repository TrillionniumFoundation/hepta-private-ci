"""Optional clean, offline replay. Use only with the retained P196 private inputs."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

LIBS = {"infer_worker_host": "4ac01be291ffefb7", "infer_core": "e37a136105c69a6d", "types": "0e3cb37cd032f2c4"}
FILES = {
    "infer-worker-host":["composition","model_worker","model_worker_shared_v2","model_worker_sequence_v3","model_worker_stem_v4"],
    "infer-core":["neuron_feature","neuron_feature_journal","durable_control"],
    "types":["digest"],
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def measure(root, source):
    root=root.resolve(strict=True)
    codex=root/"workspace"/"codex-rs"
    deps=root/"building"/"worker"/"debug"/"deps"
    sysroot=Path(subprocess.check_output(["rustc","--print","sysroot"],cwd=codex,text=True).strip())
    bins={}
    units={}
    argv=["/tool/bin/rustc","--edition=2024","--crate-name=probe","-Ccodegen-units=1",
          "-Clinker=/usr/bin/x86_64-linux-gnu-gcc-13","-Cdebuginfo=0","-Cstrip=symbols","-Ldependency=/deps","-o","/tmp/program","/tmp/probe.rs"]
    for pkg,key in LIBS.items():
        name="codex_hepta_"+pkg
        lib=f"lib{name}-{key}.rlib"
        path=deps/lib
        bins[lib]=[path.stat().st_size,sha(path.read_bytes())]
        fp=deps.parent/".fingerprint"/(name.replace("_","-")+"-"+key)/("lib-"+name)
        graph=json.loads(fp.with_suffix(".json").read_bytes())
        units[pkg]=[int.from_bytes(bytes.fromhex(fp.read_text().strip()),"little"), graph["features"]]
        if pkg!="infer_worker_host":
            argv.extend(["--extern",name+"=/deps/"+lib])
    files={}
    for pkg,modules in FILES.items():
        for module in modules:
            path=codex/("hepta-"+pkg)/"src"/(module+".rs")
            raw=path.read_bytes()
            files[str(path.relative_to(codex.parent))]=hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()
    command=["bwrap","--die-with-parent","--new-session","--unshare-net","--unshare-pid","--unshare-ipc",
             "--ro-bind","/usr","/usr","--ro-bind","/lib","/lib","--ro-bind","/lib64","/lib64",
             "--ro-bind","/bin","/bin","--ro-bind",str(sysroot),"/tool","--ro-bind",str(deps),"/deps",
             "--ro-bind",str(codex/"hepta-infer-worker-host"/"src"),"/modules",
             "--dev","/dev","--proc","/proc","--tmpfs","/tmp","--chdir","/tmp","--clearenv",
             "--setenv","HOME","/tmp","--setenv","TMPDIR","/tmp","--setenv","PATH","/tool/bin:/usr/bin:/bin",
             "--setenv","LANG","C.UTF-8","--","/usr/bin/python3","-ISBO","-c",INNER]
    p=subprocess.run(command,input=json.dumps([source,argv]),capture_output=True,text=True,timeout=240)
    if p.returncode:
        raise ValueError((p.returncode,p.stderr[-1500:]))
    data=json.loads(p.stdout)
    data.update(sources=files,libs=bins,units=units,cmd=argv,source_sha256=sha(source.encode()))
    for lib,(_,expected) in bins.items():
        if sha((deps/lib).read_bytes())!=expected:
            raise ValueError("changed input")
    return data

INNER=r'''
from pathlib import Path
import hashlib,json,sys,subprocess
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
source,argv=json.load(sys.stdin)
Path("probe.rs").write_text(source)
out={"rustc":subprocess.check_output(["rustc","--version"],text=True).strip()}
comp=subprocess.run(argv,capture_output=True,timeout=205)
out["build_rc"]=comp.returncode
out["build_stderr_bytes"]=len(comp.stderr)
out["build_stderr_sha256"]=sha(comp.stderr)
if comp.returncode:
    out["failure"]=comp.stderr.decode()[-2500:]
    print(json.dumps(out))
    sys.exit(0)
binary=Path("program")
out["executable"]=[binary.stat().st_size,sha(binary.read_bytes())]
journal=Path("example.journal")
phases=[]
for stage in ("prepare","compute","settle","read","read"):
    t=subprocess.run(["/tmp/program",stage],capture_output=True,timeout=2)
    raw=journal.read_bytes() if journal.exists() else b""
    phases.append(dict(stage=stage,rc=t.returncode,stderr_bytes=len(t.stderr),text=t.stdout.decode(),
                       stdout_sha256=sha(t.stdout),journal=[len(raw),raw.count(b"\n"),sha(raw)]))
    if t.returncode:
        out["failure"]=t.stderr.decode()[-1500:]
        break
out["phases"]=phases
print(json.dumps(out))
'''
if __name__=="__main__":
    data=measure(Path(sys.argv[1]),Path(__file__).with_name("probe.rs").read_text())
    print(json.dumps(data,sort_keys=True,indent=2))
