"""Measure actual executable dispatch in one complete eight-slot metered replay."""
from collections import Counter
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from deferred_check import HERE
from meter_peer import attach,extract,fresh
from meter_suite import check,sha,install
from settle_observed_local import relay
from settle_timing import limits


def count(text,program,client):
    counts = Counter()
    for row in text.splitlines():
        m = re.search(r'execve(?:at)?\((?:[^"]*)?"([^"]+)"',row)
        if m:
            f = Path(m.group(1))
            category = "learning" if f==program else "client" if f==client else "other"
            if category=="other" and re.fullmatch(r"[a-z][a-z0-9_.+-]{0,35}", f.name):
                category = "tool_"+f.name
            failed = re.search(r"= -1 ([A-Z0-9_]+) ",row)
            if failed:
                counts[category+"_"+failed.group(1)] += 1
            elif row.rstrip().endswith("= 0"):
                counts[category] += 1
                if category in ("tool_git","tool_git-remote-https") and "https://github.com/openai/plugins.git" in row:
                    counts["curated_entries"] += 1
                    for flag in ("ls-remote","fetch"):
                        if '"'+flag+'"' in row:
                            counts["curated_"+flag] += 1
            else:
                raise ValueError("unparsed dispatch")
    if not counts["learning"] or "<unfinished" in text:
        raise ValueError("incomplete trace")
    return {**dict.fromkeys(("learning","client","other"),0),**dict(counts)}

def prepare(work):
    src = work/"sources"
    src.mkdir(mode=0o700)
    for f in HERE.iterdir():
        if f.suffix in (".py",".json",".hepta") and f.is_file() and not f.is_symlink():
            p = HERE/"dispatch_build.json" if f.name=="meter_build.json" else f
            (src/f.name).write_bytes(p.read_bytes())
    info = install(src,work/"harness",sha((src/"meter_build.json").read_bytes()))
    check((work/"harness"/"dispatch_ledger.py").read_bytes()==Path(__file__).read_bytes())
    return info["build"]


def main(work,raw,sensor,program,client,year):
    check(HERE==work/"harness" and os.sched_getaffinity(0)=={1} and limits())
    ac,b = work/"actor",work/"judge"
    pin = fresh(b,"B",raw,sensor)
    fresh(ac,"AC",raw,sensor)
    check(pin==attach(ac,(b/"public_ids").read_bytes()))
    with TemporaryDirectory(prefix="dc-year-") as tmp,ExitStack() as stack:
        record = Path(tmp)/"calls"
        def spawn(role,root,args):
            cmd = [sys.executable,"-B","-S",HERE/"meter_peer.py","trial",root,role,str(year),*args]
            env = dict(os.environ,HOME=tmp,HEPTA_COGNITIVE_TEST_CODEX_EXE=str(client))
            if role=="AC":
                cmd = ["strace","-q","-ff","-s","1024","-o",record,"-e","trace=execve,execveat",*cmd]
            return stack.enter_context(subprocess.Popen(cmd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE))
        judge = spawn("B",b,[])
        actor = spawn("AC",ac,[program])
        token = relay(f"fremont{year}",actor.stdin,actor.stdout,judge.stdin,judge.stdout)
        settled = monotonic_ns()
        for process in (actor,judge):
            check(process.wait(timeout=660)==0 and process.stdout.read(1)==b"")
        drain_ns = monotonic_ns()-settled
        counters = count("\n".join(s.read_text() for s in Path(tmp).glob("calls.*")),program,client)
        check(counters["learning"]==3*8)  # Main invocation and two separate recovery readers per slot.
    one,two = extract(ac,"AC",year),extract(b,"B",year)
    left,right = (r["result"] for r in (one,two))
    check(token==left["channel"]==right["channel"])
    check(left["stamps"]==right["stamps"] and left["cases"]==right["cases"])
    check(len(one["wire_ns"])==8 and all(len(t)==60 for t in one["wire_ns"]))
    return dict(expected_learning=24,post_relay_wait_ns=drain_ns,executables=counters,year=year,same_host=True,instrumented=True,
                channel=token,counts={**left["counts"],**right["counts"]},
                panels=len(two["payments"]),binary=left["binary"],client=sha(client.read_bytes()))


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="prepare":
        print(prepare(Path(sys.argv[2])))
    else:
        check(sys.argv[1]=="run" and len(sys.argv)==8)
        print(json.dumps(main(*map(Path,sys.argv[2:7]),int(sys.argv[7])),sort_keys=True,indent=2))
