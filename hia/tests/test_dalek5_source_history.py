"""Physical Dalek successor controls; old source gate is not replaced."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from file_update_oracle import dalek5_source_history as d

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    args=p.parse_args()
    repo=args.repo.resolve(strict=True)
    h,_=d.history()
    old={p:subprocess.check_output(["git","-C",str(repo),"show",h["old_commit"]+":"+p]) for p in h["paths"]}
    actual={p:(repo/p).read_bytes() for p in h["paths"]}
    proof=d.capture(repo)
    require(proof["restored"]==old,"actual Git predecessor differs")
    # Keep the original 17 Dalek controls on the exact Dalek triple. The
    # separate four-edge driver qualifies the physical successor and its sources.
    if "chrono_four_edge_source_history" in proof["report"]:
        from file_update_oracle import chrono_four_edge_source_history as chrono_four
        predecessor=chrono_four.capture(repo)
        actual={p:predecessor["restored"][p] for p in h["paths"]}
        require(d.project(actual,h)==old,"projected Dalek triple differs")
    controls=["physical-exact-inverse"]
    def rejected(fn, name, expected):
        try:
            fn()
        except RuntimeError as exc:
            require(expected in str(exc),f"{name}: unexpected rejection {exc}")
            controls.append(name)
        else:
            raise RuntimeError("accepted invalid input: "+name)
    for mask in range(7):
        mixed={p:(actual if mask&(1<<i) else old)[p] for i,p in enumerate(h["paths"])}
        rejected(lambda:d.project(mixed,h),"mixed-"+str(mask),"unreviewed or mixed")
    for path in h["paths"]:
        changed=dict(actual)
        changed[path]+=b"\n"
        rejected(lambda:d.project(changed,h),"byte-drift-"+path,"unreviewed or mixed")
        with tempfile.TemporaryDirectory(prefix="dalek-source-") as tmp:
            root=Path(tmp)
            for p,b in actual.items():
                target=root/p
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(b)
            initial=d.capture(root)
            replacement=root/"replacement"
            replacement.write_bytes(actual[path])
            os.replace(replacement,root/path)
            rejected(lambda:d.verify(initial),"terminal-inode-"+path,"captured Dalek source identity changed")
            target=root/path
            target.unlink()
            target.symlink_to(repo/path)
            rejected(lambda:d.capture(root),"symlink-"+path,"physical regular")
    d.verify(proof)
    require(len(controls)==17,"control inventory changed")
    with args.report.open("x") as f:
        json.dump({"passed":True,"tests":len(controls),"controls":controls,"proof":proof["report"]},f,indent=2)
        f.write("\n")
    print(json.dumps({"passed":True,"tests":len(controls)}))

if __name__=="__main__":
    main()
