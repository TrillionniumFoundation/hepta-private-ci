"""Build the single-agent comparison from clean old and new workspaces on Linux."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def build(tree,dest,tag):
    root = tree/"codex-rs"
    recorded = json.loads((HERE/"settle_manifest_build.json").read_bytes())
    sources = {
        "codex-rs/hepta-fleet/src/registry.rs":
            "15484dcc13217484a7adcf53d27750a21b9cd53ff0399c49b6c0b3ee9e47243d",
        "codex-rs/hepta-fleet/src/registry_isolation_tests.rs":
            "2d523394796650f5140d818c8be207d61672ca7984de3be3e9afab3c2846b47b",
    } if tag=="prior" else recorded["source"]
    if any(sha256((tree/k).read_bytes()).hexdigest()!=h for k,h in sources.items()):
        raise ValueError("unexpected registry source")
    target = dest/("build-"+tag)
    env = dict(os.environ,CARGO_TARGET_DIR=str(target))
    args = ["cargo"]
    for option in recorded["profile"]:
        args.extend(["--config","profile.signedcheck."+option])
    args.extend(["build","--profile","signedcheck","--locked","--offline","--lib",
                 "-p","codex-hepta-fleet","--message-format=json","--jobs","2"])
    raw = subprocess.check_output(args,cwd=root,env=env)
    names = {"codex_hepta_fleet","codex_hepta_paths","codex_hepta_contracts","toml"}
    files = {}
    for line in raw.splitlines():
        item = json.loads(line)
        if item.get("reason")!="compiler-artifact":
            continue
        name = item["target"]["name"]
        if name in names:
            for path in item["filenames"]:
                if path.endswith(".rlib"):
                    files[name] = path
    if set(files)!=names:
        raise ValueError("missing build dependency")
    args = ["rustc","--edition=2024","-C","opt-level=2","-C","debug-assertions=yes",
            "-C","overflow-checks=yes","-L","dependency="+str(target/"signedcheck/deps")]
    for name,path in sorted(files.items()):
        args.extend(["--extern",name+"="+path])
    subprocess.run([*args,HERE/"manifest_micro.rs","-o",dest/("read-"+tag)],cwd=root,env=env,check=True)


if __name__=="__main__":
    os.umask(0o077)
    old,new,folder = [Path(arg).resolve() for arg in sys.argv[1:]]
    folder.mkdir(mode=0o700)
    build(old,folder,"prior")
    build(new,folder,"next")
