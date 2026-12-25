"""Build against the audited owner crates in a dedicated target directory."""
import subprocess,os,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
PIN="7f467abbd6d64bf4c939010d2f0863499f3fd09c"

def build(work,target):
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=work,text=True).strip()
    if sha!=PIN:
        raise ValueError("source revision")
    if subprocess.check_output(["git","status","--porcelain","--","codex-rs"],cwd=work):
        raise ValueError("use a clean pinned tree")
    env=dict(os.environ,CARGO_TARGET_DIR=str(target),CARGO_BUILD_JOBS="3",CARGO_PROFILE_DEV_DEBUG="0")
    deps=target/"debug/deps"
    args=["rustc","--edition=2024","-O",str(HERE/"bind.rs"),"-L",f"dependency={deps}"]
    import json
    names=("ndu","neuron","types")
    cmd=["cargo","build","--locked","--offline","--lib","--message-format=json"]
    libs={}
    for name in names:
        cmd+=["-p","codex-hepta-"+name]
    result=subprocess.run(cmd,env=env,cwd=work/"codex-rs",capture_output=True,text=True,check=True)
    for row in result.stdout.splitlines():
        data=json.loads(row)
        if data["reason"]=="compiler-artifact":
            for path in data["filenames"]:
                if path.endswith(".rlib"):
                    libs[data["target"]["name"]]=path
    for name in names:
        key="codex_hepta_"+name
        args+=["--extern",f"{key}={libs[key]}"]
    subprocess.run(args+["-o",str(target/"bind")],cwd=work/"codex-rs",env=env,check=True)

if __name__=="__main__":
    build(*(Path(x).resolve() for x in sys.argv[1:]))
