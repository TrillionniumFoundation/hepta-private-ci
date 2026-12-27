"""Inspect executable dispatch in a fresh fixture. No argument or environment logs are exported."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


def trace(program,client,label):
    with TemporaryDirectory(prefix="dc-route-") as tmp:
        home = Path(tmp)
        record = home/"calls"
        env = dict(PATH=os.environ["PATH"],TMPDIR=tmp,HOME=tmp,
                   RUST_MIN_STACK="8388608",HEPTA_COGNITIVE_TEST_CODEX_EXE=str(client))
        q = subprocess.run(["strace","-q","-ff","-s","1024","-o",record,"-e","trace=execve,execveat",
                            program,"--exact",label,"--test-threads=1"],cwd=home,env=env,
                           capture_output=True,timeout=160)
        text = "\n".join(s.read_text() for s in home.glob("calls.*"))
        if q.returncode or b"1 passed" not in q.stdout:
            raise ValueError((label,q.returncode,"fixture failed"))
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
                else:
                    raise ValueError("unparsed dispatch")
        if not counts["learning"] or "<unfinished" in text:
            raise ValueError("incomplete trace")
        return {**dict.fromkeys(("learning","client","other"),0),**dict(counts)}


def identify(path):
    return sha256(path.read_bytes()).hexdigest()


if __name__=="__main__":
    program,client = map(Path,sys.argv[1:])
    if not (program.is_absolute() and client.is_absolute() and program.is_file() and client.is_file()):
        raise ValueError("paths")
    tests = {k:trace(program,client,k) for k in ("learning_runtime_qualified","learning_runtime_no_update")}
    print(json.dumps(dict(learning=identify(program),client=identify(client),tests=tests),sort_keys=True,indent=2))
