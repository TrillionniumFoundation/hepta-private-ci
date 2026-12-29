"""Install the concurrent HCSN recovery fixture in a new, offline host copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PRE = HERE.with_name("causal_witness_20261229")
TEST = "causal_registered::dense::handoff::relay::precommit::witness::race::compact_race"
PATCH = "52c851f5bb2fca2a03fe1ebc935d5b1bd132d40cbbbd1a894f9fcd1183f39726"
SOURCE = "80808de2df5ebcf857bcf087a4971a01c2c4d5208da5817f1482ce655e24c1e8"
PARENT = "6b62978587f120aeb28b6a5b7a48c63e27a83402b32f440d4f993c8ef5364324"
if hashlib.sha256((PRE/"run_witness.py").read_bytes()).hexdigest()!=(
        "87eef17cc9b7374c7dc037730a19e573d51265f49e78fa20e4e3b68a3751de9b"):
    raise ValueError("parent mismatch")
sys.path.insert(0,str(PRE))
import run_witness as r
h=r.h


def attach(out,env,wide):
    files=r.attach(out,env,wide)
    src=out/"codex-rs/hepta-neuron/src"
    h.identity(HERE/"attach.patch",PATCH)
    with (src/"causal_race.rs").open("xb") as f:
        f.write(h.identity(HERE/"causal_race.rs",SOURCE))
    for extra in (["--check"],[]):
        h.command(["git","apply",*extra,str(HERE/"attach.patch")],out,env)
    h.identity(src/"causal_witness.rs",PARENT)
    for name in ["causal_witness.rs","causal_race.rs"]:
        files[name]=h.sha(src/name)
    return files


def parse(output,wide):
    tests=re.findall(r"^test (causal_registered::dense::[a-z0-9_:]+) \.\.\.",output,re.M)
    lines=re.findall(r"RACE [^\r\n]+",output)
    results=[x for x in output.splitlines() if x.startswith("test result:")]
    h.check(tests==[TEST] and len(results)==1,"missing test or summary")
    h.check(lines==["RACE compact trials=4 processes=12 busy_pairs=4 journal_blocks=4 commits=4 retry_readbacks=1 retry_replays=3"],"cases")
    skip=357 if wide else 355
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
