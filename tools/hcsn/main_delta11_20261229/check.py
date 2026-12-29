"""Verify both revisions and all reported numerical source identities without network access."""
import argparse
from hashlib import sha1,sha256
import json
from pathlib import Path
import re


HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta11_20261229"
HEAD="32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5"
BASE="cd7b07de328be75f9cf33b5c9ad877f31026e529"
RUN="tools/hcsn/qualification_20261229/run_cpu.py"


def check(b,msg):
    if not b:
        raise ValueError(msg)


def blob(root,path,expected):
    p=root/path
    check(not Path(path).is_absolute() and '..' not in Path(path).parts
          and p.resolve().is_relative_to(root.resolve()) and p.is_file() and not p.is_symlink(),path)
    b=p.read_bytes()
    check(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==expected,path)
    return b


def obj(path):
    return json.loads((HERE/path).read_bytes())


def verify(root,source):
    s=obj("SOURCES.json")
    check(s["base"]==BASE and s["commit"]==HEAD and s["commits"][-1]==HEAD,"pin")
    check(len(set(s["commits"]))==len(s["commits"])==11 and len(s["changes"])==69,"history")
    delta={c["filename"]:c["sha"] for c in s["changes"]}
    check(len(delta)==69 and len(s["num"])==40,"inventory")
    sizes=[len(blob(root,p,h)) for p,h in delta.items()]
    cpu=obj("CPU_a.json")
    mapped={p:sha256(blob(source,p,h)).hexdigest() for p,h in s["num"].items()}
    check(all(delta.get(p,h)==h for p,h in s["num"].items()),"inconsistent duplicate")
    check(len(cpu["manifest"])==18 and all(mapped[p]==h for p,h in cpu["manifest"].items()),"source digest")
    check(cpu["runner"]==mapped[RUN] and cpu["untouched"]==40,"runner or staging")
    check(cpu["exit"]==0 and cpu["pass"] is True and cpu["scipy_files"]==761,"execution")
    dec=json.JSONDecoder()
    a,n=dec.raw_decode(cpu["output"])
    b=json.loads(cpu["output"][n:])
    check(a["all_sections_passed"] is True and a["environment"]["cuda_available"] is False,"CPU-only")
    check(a["github_sha"] is None,"test is independent from Actions")
    names={"torch_long_duration","theta_memory","hx_renewal","hx_readout","hx_opposed","analytic_target"}
    d=cpu["details"]
    check(set(d)==set(b["sections"])==names,"sections")
    for key,item in d.items():
        check(item["passed"] is True and all(item[k]==v for k,v in b["sections"][key].items()),key)
        if key=="torch_long_duration":
            check(item["tests"]==4 and item["errors"]==item["failures"]==0,"torch")
        else:
            check(item["returncode"]==0,key)
        if key.startswith("hx_") or key=="analytic_target":
            check(item["record_all_checks_passed"] is True,key)
    for k,t in [("theta_memory",42),("analytic_target",37)]:
        v=d[k]
        check(v["checks_n"]==v["record_passed"]==v["record_checked"]==t and v["failed_names"]==[],k)
    expected={"SUMMARY.json","torch.log"}|{i+j for i in names-{"torch_long_duration"} for j in (".json",".stdout",".stderr")}
    check(set(cpu["artifacts"])==expected and all(re.fullmatch("[0-9a-f]{64}",h) for h in cpu["artifacts"].values()),"receipt inventory")
    return dict(head=HEAD,delta_objects=len(sizes),delta_bytes=sum(sizes),cpu_objects=len(mapped),
                cpu_reported_source_digests=len(cpu["manifest"]),sections=len(d),runner=cpu["runner"],
                runtime=a["environment"],artifact_hash_count=len(expected),reexecuted=False,github_success_inferred=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("snapshot",type=Path)
    ap.add_argument("numerics",nargs="?",type=Path)
    args=ap.parse_args()
    print(json.dumps(verify(args.snapshot,args.numerics or args.snapshot),indent=2))
