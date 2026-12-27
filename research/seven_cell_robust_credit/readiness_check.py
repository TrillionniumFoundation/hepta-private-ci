"""Check the four verified paths and recover the exact pre-format test tree."""
import argparse
from hashlib import sha256
from pathlib import Path
import os
import re
import subprocess
import tempfile

from admission_run_check import check,execution,read


def verify(root,commit,report):
    def git(*v,data=None):
        return subprocess.check_output(["git",*v],cwd=root,input=data,env=env)
    def text(*v,**kw):
        return git(*v,**kw).decode().strip()
    check(re.fullmatch(r"[a-f0-9]{40}",commit))
    with tempfile.TemporaryDirectory() as out:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(out)/"index"))
        check(text("rev-parse",commit+"^:codex-rs")==report["before"])
        check(text("rev-parse",commit+":codex-rs")==report["formatted"])
        changed=text("diff","--name-only",commit+"^",commit,"--","codex-rs").splitlines()
        check(sorted(changed)==sorted(report["diff"]) and len(changed)==4)
        git("read-tree","--prefix=codex-rs/",commit+":codex-rs")
        inventory=git("ls-files","-s","-z").split(b"\0")[:-1]
        check(len(inventory)==report["paths"])
        for path in changed:
            raw=git("show",commit+":"+path)
            check(sha256(raw).hexdigest()==report["published_sha256"][path])
            if path in report["undo_test_format"]:
                formatted,prior=report["undo_test_format"][path]
                check(raw.count(formatted.encode())==1)
                check(re.sub(r"\s+","",formatted).replace(",)",")")==
                      re.sub(r"\s+","",prior).replace(",)",")"))
                raw=raw.replace(formatted.encode(),prior.encode())
                blob=text("hash-object","-w","--stdin",data=raw)
                git("update-index","--cacheinfo","100644",blob,path)
            check(sha256(raw).hexdigest()==report["tested_sha256"][path])
        # Unchanged objects may be absent from a partial clone.
        tree=text("write-tree","--missing-ok")
        check(text("rev-parse",tree+":codex-rs")==report["candidate"])
        records=git("ls-tree","-r","-z",tree,"--","codex-rs").split(b"\0")[:-1]
        check(len({line.split(b"\t",1)[0].split()[-1] for line in records})==report["blobs"])
    check(not report["removed"] and len(report["added"])==1)
    check(report["junit"]["cases"]==433)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    args=p.parse_args()
    receipt=read("readiness.json")
    verify(Path(__file__).resolve().parents[2],args.commit,receipt)
    execution(receipt,"ready19",args.logs,args.cli)
    print("verified",receipt["formatted"],receipt["junit"]["cases"])
