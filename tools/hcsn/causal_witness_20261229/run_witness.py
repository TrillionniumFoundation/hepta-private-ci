"""Install the separate state-witness fixture in a new, offline host copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PRE = HERE.with_name("causal_precommit_20261229")
TEST = "causal_registered::dense::handoff::relay::precommit::witness::compact_witness"
PATCH = "d77e7ff8a9304b07d7aa28cc9da5111202c32eb38a9bdf46c2ed3b5c916d5ada"
SOURCE = "36d140a509b6292172eb0ab52f1b0894ed25a0458b240bdb224850ae5519c872"
PARENT = "9cd63da8eab7b2bedf7ae2a3b3fcf5b3c89c7b34557757424a803d18a01f3d81"
if hashlib.sha256((PRE/"run_precommit.py").read_bytes()).hexdigest()!=(
        "0a8a3d850f7e3736af5c47fce83cc8d57300ff7f9cc3050fe6781072fa4a382c"):
    raise ValueError("parent mismatch")
sys.path.insert(0,str(PRE))
import run_precommit as r
h=r.h


def attach(out,env,wide):
    files=r.attach(out,env,wide)
    src=out/"codex-rs/hepta-neuron/src"
    h.identity(HERE/"attach.patch",PATCH)
    with (src/"causal_witness.rs").open("xb") as f:
        f.write(h.identity(HERE/"causal_witness.rs",SOURCE))
    for extra in (["--check"],[]):
        h.command(["git","apply",*extra,str(HERE/"attach.patch")],out,env)
    h.identity(src/"causal_precommit.rs",PARENT)
    for name in ["causal_precommit.rs","causal_witness.rs"]:
        files[name]=h.sha(src/name)
    return files


def parse(output,wide):
    tests=re.findall(r"^test (causal_registered::dense::[a-z0-9_:]+) \.\.\.",output,re.M)
    lines=re.findall(r"WITNESS [^\r\n]+",output)
    results=[x for x in output.splitlines() if x.startswith("test result:")]
    h.check(tests==[TEST] and len(results)==1,"missing test or summary")
    h.check(lines==["WITNESS compact processes=28 recovered=4 blocked=10 readback=1 replays=3 resumed=4"],"cases")
    skip=356 if wide else 354
    h.check(results[0].startswith(
        f"test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {skip} filtered out;"),"result")
    return dict(tests=tests,lines=lines,result=results[0])


def audit():
    files={}
    for wide in (False,True):
        with tempfile.TemporaryDirectory(dir=HERE) as temp:
            root=Path(temp)
            src=root/"codex-rs/hepta-neuron/src"
            src.mkdir(parents=True)
            f="causal_registered.rs"
            (src/f).write_bytes((h.BASE/f).read_bytes())
            env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(HERE))
            files[wide]=attach(root,env,wide)
    p=HERE/"RESULTS.json"
    if p.exists():
        u=json.loads(p.read_bytes())
        h.check((u["host_commit"],u["manifest_sha256"])==(h.HOST,h.REGULAR),"host")
        h.check(u["files"]==files[u["wide"]] and u["toolchain"].startswith("rustc 1.96.0 ")
                and u["authority"]=="DENY_ALL","inputs")
        rec=u["record"]
        text="test "+rec["tests"][0]+" ... "+rec["lines"][0]+"\nok\n"+rec["result"]
        h.check(parse(text,u["wide"])==rec,"receipt")
    return {"ran_rust":False,"archived_result":p.exists(),"with_wide":files[True],
            "without_wide":files[False]}


def run(args):
    out,binary=args.new_directory.resolve(),args.bin.resolve()
    env=dict(os.environ,PATH=str(binary)+os.pathsep+os.environ["PATH"],
             CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_PROFILE_TEST_DEBUG="0",
             CARGO_BUILD_JOBS="4",CARGO_TARGET_DIR=str(out/"target"),TMPDIR=str(out/"tmp"),
             GIT_CEILING_DIRECTORIES=str(out.parent))
    h.check(not env.get("HCSN_RELAY_CHILD_V1"),"reserved child mode")
    version=h.command([binary/"rustc","-V"],HERE,env).strip()
    h.check(version.startswith("rustc 1.96.0 "),"toolchain")
    rs,_=h.build(args.checkout.resolve(),out,1,env)
    (out/"tmp").mkdir(mode=0o700)
    files=attach(out,env,args.with_wide)
    cmd=[binary/"cargo","test","--offline","--locked","--config",
         "profile.test.package.codex-hepta-neuron.opt-level=3","-p","codex-hepta-neuron",
         "--lib",TEST,"--","--exact","--test-threads=1","--nocapture"]
    record=parse(h.command(cmd,rs,env),args.with_wide)
    return dict(host_commit=h.HOST,manifest_sha256=h.REGULAR,toolchain=version,
                authority="DENY_ALL",files=files,wide=args.with_wide,record=record)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("checkout","new_directory","bin"):
        p.add_argument(key,type=Path,nargs="?")
    p.add_argument("--with-wide",action="store_true")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    if not a.check and not (a.checkout and a.new_directory and a.bin):
        p.error("pass checkout, new_directory, bin or --check")
    print(json.dumps(audit() if a.check else run(a),indent=2))
