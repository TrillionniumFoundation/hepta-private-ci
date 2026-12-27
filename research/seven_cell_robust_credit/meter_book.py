"""Read Cargo's actual successful JSON-lines streams. Never infer a binary from a filename glob."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from meter_suite import LOCK,render,check


def digest(p):
    check(p.is_file() and not p.is_symlink())
    return sha256(p.read_bytes()).hexdigest()


def binary(stream,expected):
    units = rebuilt = 0
    matches = []
    done = False
    with stream.open("rb") as f:
        for item in f:
            rec = json.loads(item)
            check(not done)
            if rec["reason"]=="build-finished":
                check(rec["success"])
                done = True
            if rec["reason"]=="compiler-artifact":
                units += 1
                rebuilt += int(not rec["fresh"])
                if rec["executable"] and Path(rec["executable"]).resolve()==expected.resolve():
                    matches.append(rec)
    check(done and len(matches)==1 and 0<=rebuilt<=units)
    check(matches[0]["target"]["name"]==("codex" if expected.name=="codex" else "learning_runtime"))
    return dict(artifacts=units,rebuilt=rebuilt,binary=expected.name,bytes=expected.stat().st_size,
                sha=digest(expected))


def book(repository,target,stream,cli):
    files = render(Path(__file__).resolve().parent)
    observed,indexed = [json.loads(files[k+"_build.json"]) for k in ("settle_observed","indexed")]
    pins = {**observed["source"],**indexed["source"]}
    check(len(pins)==4)
    for k,v in pins.items():
        check(digest(repository/k)==v)
    home = repository/"codex-rs"
    check(digest(home/"Cargo.lock")==LOCK)
    def version(name):
        return subprocess.check_output([name,"--version"],cwd=home,text=True).strip()
    name = indexed["change"]["binary"]
    learning = binary(target/stream,target/"signedcheck"/"deps"/name)
    command = binary(target/cli,target/"debug"/"codex")
    learning["profile"] = indexed["change"]["profile"]
    check(version("cargo").startswith("cargo 1.96.0 "))
    return dict(source=pins,lock=LOCK,cargo=version("cargo"),rustc=version("rustc"),frozen=True,
                change=learning,cli=command["sha"],command=command,jobs=4,debug=0,
                scope="operator-declared frozen invocation with checked artifacts and four research files")


if __name__=="__main__":
    folder,target,learn,cli = sys.argv[1:]
    print(json.dumps(book(Path(folder),Path(target),learn,cli),indent=2,sort_keys=True))
