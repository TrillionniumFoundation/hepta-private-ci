"""Attach full-state relay children to the pinned offline test checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
HANDOFF = HERE.with_name("causal_handoff_20261229")
SOURCE = "4e8fa7eadf2cf746ca444d85001aa576faa6553239a64c823211ce1741fb13b7"
PATCH = "c3790737220bc65a3cef10f66ca445560974d25a753348c603840f5e7824e8f8"
ATTACHED = "27903a382c1a957f180c907ab3fc2ab10323251137cee00e6df45c3b254ea292"
MODULE = "causal_registered::dense::handoff::relay::"
TESTS = {192:"compact_relay",1024:"dense_relay_01b"}

if hashlib.sha256((HANDOFF/"run_handoff.py").read_bytes()).hexdigest() != (
        "835844469d7d9882e1757f86e8030a068aae969437660fa3a27c1cc32efe5a33"):
    raise ValueError("unregistered parent")
sys.path.insert(0,str(HANDOFF))
import run_handoff as h


def attach(out,env,wide):
    src = out/"codex-rs/hepta-neuron/src"
    h.patch(out,env,False)
    if wide:
        h.patch(out,env,True)
    h.identity(HERE/"attach.patch",PATCH)
    with (src/"causal_relay.rs").open("xb") as target:
        target.write(h.identity(HERE/"causal_relay.rs",SOURCE))
    for extra in [["--check"],[]]:
        h.command(["git","apply",*extra,str(HERE/"attach.patch")],out,env)
    h.identity(src/"causal_handoff.rs",ATTACHED)
    return {n:h.sha(src/n) for n in
            ("causal_registered.rs","causal_execute.rs","causal_handoff.rs","causal_relay.rs")}


def validate(tests,lines,result,wide,compact):
    ds = [192] if compact else list(TESTS)
    h.check(tests==[MODULE+TESTS[d] for d in ds],"wrong cases")
    expected = [f"RELAY width={d} children=3 journal_commits=2 exact_replays=6 epoch=2 rollback_cases=2"
                for d in ds]
    h.check(lines==expected, "observation mismatch")
    count = len(ds)
    filtered = (355 if wide else 353)-count
    prefix=f"test result: ok. {count} passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out;"
    h.check(result.startswith(prefix),"Cargo summary")
    return dict(tests=tests,lines=lines,result=result)


def parse(output,wide,compact):
    tests=re.findall(r"^test (causal_registered::dense::handoff::relay::[a-z0-9_]+) \.\.\.",output,re.M)
    lines=re.findall(r"RELAY [^\n\r]+",output)
    results=[r for r in output.splitlines() if r.startswith("test result:")]
    h.check(len(results)==1,"missing or duplicate result")
    return validate(tests,lines,results[0],wide,compact)


def audit():
    out={"rust_executed_by_this_check":False}
    for wide in [False,True]:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            root=Path(tmp)
            src=root/"codex-rs/hepta-neuron/src"
            src.mkdir(parents=True)
            reg="causal_registered.rs"
            (src/reg).write_bytes((h.BASE/reg).read_bytes())
            env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(HERE))
            out["with_wide" if wide else "without_wide"]=attach(root,env,wide)
    p=HERE/"RESULTS.json"
    if p.exists():
        saved=json.loads(p.read_bytes())
        h.check((saved["host_commit"], saved["manifest_sha256"])==(h.HOST,h.REGULAR),"wrong host")
        h.check(saved["toolchain"].startswith("rustc 1.96.0 ") and saved["authority"]=="DENY_ALL",
                "conditions")
        h.check(saved["files"]==out["with_wide" if saved["wide"] else "without_wide"],"sources")
        validate(**saved["record"],wide=saved["wide"],compact=saved["compact"])
        out["archived_tests"]=len(saved["record"]["tests"])
    return out


def run(args):
    binary=args.bin.resolve()
    out=args.new_directory.resolve()
    env=dict(os.environ,PATH=str(binary)+os.pathsep+os.environ["PATH"],
             CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_PROFILE_TEST_DEBUG="0",
             CARGO_BUILD_JOBS="4",CARGO_TARGET_DIR=str(out/"target"),TMPDIR=str(out/"tmp"),
             GIT_CEILING_DIRECTORIES=str(out.parent))
    h.check(not env.get("HCSN_RELAY_CHILD_V1"),"child mode is reserved")
    if not args.compact:
        h.check(args.weights is not None,"pass --weights")
        f=args.weights.resolve()/"0.1B.f32"
        h.check(f.is_file() and f.stat().st_size==403292272,"0.1B weights")
        env["HCSN_TEST_ROOT"]=str(f.parent)
    version=h.command([binary/"rustc","-V"],HERE,env).strip()
    h.check(version.startswith("rustc 1.96.0 "),"toolchain")
    rs,_=h.build(args.checkout.resolve(),out,1,env)
    (out/"tmp").mkdir(mode=0o700)
    files=attach(out,env,args.with_wide)
    cargo=[binary/"cargo","test","--offline","--locked","--config",
           "profile.test.package.codex-hepta-neuron.opt-level=3","-p","codex-hepta-neuron","--lib"]
    sel=MODULE+(TESTS[192] if args.compact else "")
    cmd=[*cargo,sel,"--","--test-threads=1","--nocapture"]
    if args.compact:
        cmd.append("--exact")
    result=parse(h.command(cmd,rs,env),args.with_wide,args.compact)
    return dict(host_commit=h.HOST,manifest_sha256=h.REGULAR,toolchain=version,
                authority="DENY_ALL",files=files,wide=args.with_wide,compact=args.compact,record=result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ["checkout","new_directory","bin"]:
        p.add_argument(key,type=Path,nargs="?")
    p.add_argument("--weights",type=Path)
    p.add_argument("--compact",action="store_true")
    p.add_argument("--with-wide",action="store_true",help="also register the two unused wide tests")
    p.add_argument("--check",action="store_true",help="temporary patch and receipt checks only")
    a=p.parse_args()
    if not a.check and not (a.checkout and a.new_directory and a.bin):
        p.error("pass checkout, new_directory, bin or --check")
    print(json.dumps(audit() if a.check else run(a),indent=2))
