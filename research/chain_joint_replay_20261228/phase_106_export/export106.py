"""Single-use opt-in public fixture export. Isolated target, checkout, crate cache and stdout."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tomllib

COMMIT = "878b8f9bbdd03b642ff9745283126232fa83210e"
TREE = "e8c27b7b1dc739044b3caece4ee346994e826513"
LOCK = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
PIN = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
EX = "export::export_ordinary_npq6_task_and_evaluator_control_material"
CARGO = ["cargo","test","--locked","--offline","--manifest-path","trillionnium/Cargo.toml",
         "-p","trnm-pon-node","--features","pq-native-openssl","--test","pq_application_local_cli"]
ARGS = ["--","--ignored","--exact",EX,"--test-threads=1","--nocapture"]
ORIGIN = "https://github.com/TrillionniumFoundation/Trillionnium-Chain"
FINAL = ("task","evaluator","owner-mismatch","provider-loader")
ROOT = Path(__file__).resolve().parent


def need(v,m):
    if not v:
        raise ValueError(m)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def pin(f):
    need(f.is_file() and f.resolve()==f, "regular local material")
    with f.open("rb") as stream:
        return {"bytes":os.fstat(stream.fileno()).st_size,"sha256":hashlib.file_digest(stream,"sha256").hexdigest()}


def save(f,data):
    with f.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def store(f,value):
    save(f,(json.dumps(value,indent=2,sort_keys=True)+"\n").encode())


def free(root):
    n=shutil.disk_usage(root).free
    need(n>=54*(2**30),"54 GiB floor")
    return n


def setup(root):
    os.umask(0o077)
    os.environ.update(
        GIT_ALLOW_PROTOCOL="file",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",
        GIT_TERMINAL_PROMPT="0",CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",
        CARGO_PROFILE_TEST_DEBUG="0",CARGO_BUILD_JOBS="3",CARGO_TARGET_DIR=str(root/"target"),
        CARGO_HOME=str(root/"cargo"),TMPDIR=str(root/"tmp"),PATH=str(Path.home()/".cargo/bin")+":/usr/bin:/bin",
        HEPTA_PON_CHAIN_SOURCE=COMMIT,HEPTA_PON_NPQ6_FIXTURE_OUT=str(root/"native"),CARGO_TERM_COLOR="never")


def git(root,*params):
    x=subprocess.run(["git",*params],capture_output=True,cwd=root,timeout=120)
    need(x.returncode==0,"git "+params[0])
    return x.stdout.strip().decode()


def source(src):
    need(git(src,"rev-parse","HEAD")==COMMIT and git(src,"rev-parse","HEAD^{tree}")==TREE and
         git(src,"status","--porcelain=v1")=="" and pin(src/"trillionnium/Cargo.lock")['sha256']==LOCK,"tracked source")
    return {f:pin(src/f) for f in ["AGENTS.md","scripts/project-preflight.sh","trillionnium/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml","trillionnium/crates/trnm-pon-node/tests/pq_application_local_cli.rs",
            "trillionnium/crates/trnm-pon-node/tests/pq_application_local_cli/export.rs",
            "trillionnium/crates/trnm-pon-node/tests/pq_application_local_cli/fixture.rs",
            "trillionnium/crates/trnm-pon-node/tests/pq_application_local_cli/fixture/tasks.rs"]}


def preflight(root,src,suffix):
    pf=subprocess.run(["bash","scripts/project-preflight.sh"],cwd=src,capture_output=True,timeout=120)
    path=root/("pf"+suffix+".json")
    save(path,pf.stdout)
    need(pf.returncode==0 and json.loads(pf.stdout)["result"]=="PASS","project preflight")
    return dict(receipt=pin(path),exit=pf.returncode,result="PASS",free=free(root))


def run(root,src,tag,args):
    log=root/(tag+".stdout")
    err=root/(tag+".stderr")
    check=free(root)
    with log.open("xb") as out,err.open("xb") as errors:
        rc=subprocess.run(args,cwd=src,stdout=out,stderr=errors,timeout=490).returncode
    info=dict(argv=args,stdout=pin(log),stderr=pin(err),exit=rc,before=check,after=free(root))
    store(root/(tag+".process.json"),info)
    print(tag,rc,info["stdout"]["bytes"],info["stdout"]["sha256"],info["after"],flush=True)
    need(rc==0,"run "+tag)
    return info


def main(root):
    setup(root)
    anchor=root.parent.parent
    orig=anchor/"step97/exchange"
    src=root/"src"
    prior=orig/"src878"
    need(root==anchor/"step106/export" and (orig/"built.json").is_file() and
         all(not (root/k).exists() for k in ("tmp","src","target","native","cargo","export.json")),"isolated new path")
    need(free(root)>=60*(2**30),"build margin")
    before=source(prior)
    need(pin(orig/"build/debug/trnm-pon-node")["sha256"]==PIN,"prior CLI")
    (root/"tmp").mkdir()
    git(root,"init","--quiet","--initial-branch","feature/chain-ordinary-fixture-ce49",str(src))
    odb=Path(git(prior,"rev-parse","--absolute-git-dir"))/"objects"
    save(src/".git/objects/info/alternates",(str(odb)+"\n").encode())
    save(src/".git/shallow",(COMMIT+"\n").encode())
    git(src,"remote","add","origin",ORIGIN)
    git(src,"update-ref","HEAD",COMMIT)
    git(src,"read-tree","--reset","-u","HEAD")
    need(before==source(src),"new source tree")
    first=preflight(root,src,"-before")
    print("official preflight",first["result"],first["free"],flush=True)
    name="index.crates.io-1949cf8c6b5b557f"
    old=orig/"cargo/registry"
    reg=root/"cargo/registry"
    for item in ("index","cache"):
        (reg/item/name).mkdir(parents=True)
    cfg=Path("index")/name/"config.json"
    shutil.copyfile(old/cfg,reg/cfg)
    packages=[p for p in tomllib.loads((src/"trillionnium/Cargo.lock").read_text())["package"] if "checksum" in p]
    need(len(packages)==162,"expected locked packages")
    for p in packages:
        k=p["name"]
        item=Path("cache")/name/(k+"-"+p["version"]+".crate")
        data=(old/item).read_bytes()
        need(digest(data)==p["checksum"],"locked crate")
        save(reg/item,data)
        rel=(str(len(k)) if len(k)<3 else "3/"+k[0] if len(k)==3 else k[:2]+"/"+k[2:4])+"/"+k
        path=Path("index")/name/".cache"/rel
        (reg/path).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(old/path,reg/path)
    tools={name:subprocess.check_output([name,"version" if name=="openssl" else "--version"],cwd=src).decode().strip()
           for name in ("cargo","rustc","openssl")}
    need(all(tools[n].startswith(n+" 1.95.0 ") for n in ("cargo","rustc")),"version")
    print("tools",tools,"packages",len(packages),flush=True)
    build=run(root,src,"test-build",CARGO+["--no-run","--message-format=json-render-diagnostics"])
    listing=[json.loads(s) for s in (root/"test-build.stdout").read_bytes().splitlines()]
    tests=[p for p in listing if p.get("reason")=="compiler-artifact" and p["target"]["name"]=="pq_application_local_cli"]
    need(len(tests)==1 and listing[-1]=={"reason":"build-finished","success":True},"test binary")
    exe=Path(tests[0]["executable"])
    need(exe.parent==root/"target/debug/deps" and "pq-native-openssl" in tests[0]["features"],"pinned target")
    binary=pin(exe)
    need(not (root/"native").exists() and before==source(src),"pre-export")
    actual=run(root,src,"export",CARGO+ARGS)
    need(pin(exe)==binary and before==source(src)==source(prior) and
         pin(orig/"build/debug/trnm-pon-node")["sha256"]==PIN,"unchanged sources and original CLI")
    final=preflight(root,src,"-after")
    input_files={}
    for name in ["application.json","manifest.json"]+[n+"/packet.bin" for n in FINAL]+[n+"/receiver/native.sqlite" for n in FINAL]:
        input_files[name]=pin(root/"native"/name)
    m=json.loads((root/"native/manifest.json").read_bytes())
    need(m["chain_source"]==COMMIT and m["public_test_material"] is True and
         m["production_activation"] is False and m["target_admitted"] is False,"manifest posture")
    need((root/"native/manifest.json").read_bytes() in (root/"export.stdout").read_bytes(),"manifest stdout")
    info=dict(source=COMMIT,tree=TREE,lock=LOCK,source_files=before,tools=tools,packages=len(packages),
              preflight_before=first,preflight_after=final,runner=pin(root/"export106.py"),build=build,
              test_binary=binary,features=tests[0]["features"],test_target=exe.name,export=actual,materials=input_files,
              old_cli=PIN,original_unchanged=True,empty_before=True,production=False)
    store(root/"export.json",info)
    print("exported",pin(root/"export.json"),input_files["manifest.json"],flush=True)


if __name__=="__main__":
    main(ROOT)
