#!/usr/bin/env python3
"""Rebuild against an exact public checkout with an already populated, offline Cargo home."""
import os
import sys
import json
import subprocess
from pathlib import Path

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from verify84 import validate,run_fixture,doc,need,sha,git,BASE

def main():
    need(len(sys.argv)==3,"usage: build84.py PUBLIC_PROJECT NEW_DIRECTORY")
    root=Path(sys.argv[1]).resolve(strict=True)
    fresh=Path(sys.argv[2]).resolve()
    need(not fresh.is_relative_to(root),"independent target path outside the source")
    os.umask(0o077)
    validate()
    env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",
        CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="1",CARGO_PROFILE_RELEASE_STRIP="symbols",
        CARGO_PROFILE_RELEASE_DEBUG="0",CARGO_TARGET_DIR=str(fresh/"target"),TMPDIR=str(fresh/"temp"),
        TMP=str(fresh/"temp"),TEMP=str(fresh/"temp"),RUSTFLAGS=f"--remap-path-prefix={fresh}=/trial --remap-path-prefix={Path.home()}=/local")
    fresh.mkdir(mode=0o700)
    (fresh/"temp").mkdir()
    def call(*args,cwd=root):
        return subprocess.check_output(args,cwd=cwd,env=env)
    for flags in [[],["--staged"]]:
        need(json.loads(call("bash","scripts/project-preflight.sh",*flags))["result"]=="PASS","project")
    need(call("git","write-tree","--missing-ok").decode().strip()==BASE,"source tree")
    for ent in call("git","ls-files","--stage","-z").decode().split("\0")[:-1]:
        meta,name=ent.split("\t",1)
        mode,obj,stage=meta.split()
        need(stage=="0","index")
        if not name.startswith("evidence/"):
            need(mode in ("100644","100755") and git(b"blob",(root/name).read_bytes())==obj,name)
    ws=root/"trillionnium"
    record=doc("sources.json")["build"]
    need(call("rustc","--version",cwd=ws).decode().strip()==record["rustc"],"compiler")
    need(sha((ws/"Cargo.lock").read_bytes())==record["lock"],"lock")
    flags=doc("commands.json")["lib91"]["argv"]
    need(flags==["cargo","build","--locked","--offline","--release","-j","1","-p",
                 "trnm-data-availability","--lib","--message-format=json-render-diagnostics"],"build argv")
    artifacts=call(*flags,cwd=ws)
    libs={}
    for row in map(json.loads,artifacts.splitlines()):
        if row["reason"]!="compiler-artifact":
            continue
        name=row["target"]["name"]
        if name not in ("trnm_data_availability","sha2","serde_json","serde"):
            continue
        if name=="sha2" and "0.10." not in row["package_id"]:
            continue
        if "lib" not in row["target"]["kind"]:
            continue
        path,=[Path(p)for p in row["filenames"] if p.endswith(".rlib")]
        need(path.is_relative_to(fresh) and name not in libs,"new library")
        libs[name]=path
    need(len(libs)==4,"dependencies")
    compiler=["rustc","--edition=2021","-Dwarnings","-Copt-level=3","-Cstrip=symbols","-Cdebuginfo=0",
              "-Coverflow-checks=yes","-L","dependency="+str(fresh/"target/release/deps"),*env["RUSTFLAGS"].split()]
    for name,path in sorted(libs.items()):
        compiler+=["--extern",name+"="+str(path)]
    binary=fresh/"reader"
    call(*compiler,str(D/"reader.rs"),"-o",str(binary),cwd=ws)
    pins={"source":sha((D/"reader.rs").read_bytes()),"binary":sha(binary.read_bytes())}
    (fresh/"pins.json").write_text(json.dumps(pins,sort_keys=True)+"\n")
    print(json.dumps({"identical_executable":pins["binary"]==doc("pins.json")["binary"],
        "fixture":run_fixture(fresh,False)},sort_keys=True))

if __name__=="__main__":
    main()
