"""Independent cold starts in 5 prefix states x 2 persistent layouts, fixed P414 replies."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zlib

P = Path(__file__).resolve().parent
CODE = ("reader408.py","worker419.py","stripe412.py","requests412.py","resume425.py")
PROGRAM = runpy.run_path(str(P/"resume425.py"))
check = PROGRAM["check"]
source = (P/"inputs419.json").read_bytes()
check(hashlib.sha256(source).hexdigest() == "1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a",
      "frozen P414 transcript")
inputs = json.loads(source)
index = base64.b64decode(inputs["index"])
pins = json.loads(base64.b64decode(inputs["pins"]))
sequence = [[(i+1,role,base64.b64decode(q),base64.b64decode(r)) for role,(q,r) in sorted(group.items())]
            for i,group in enumerate(inputs["steps"])]
identity = hashlib.sha256(index).digest()+bytes.fromhex(pins["expected_sha256"]+pins["pin"])


def digest(b):
    return hashlib.sha256(b).hexdigest()


def validate_entries(rows,n):
    check(len(rows) == n, "admitted prefix length")
    for i, row in enumerate(rows):
        ref = pins["frames"][i]
        check((row["seq"],row["us"]) == (i+1,ref["micros"]), "clock")
        check(all(row[k]==ref[k] for k in ("checkpoint","checkpoint_id","hidden","visible")), "native values")


def trial(root,mode,n):
    for name in CODE:
        shutil.copyfile(P/name,root/name)
    db = root/"store"
    db.mkdir()
    expected = bytes.fromhex(pins["frame_sha256"][n-1]) if n else bytes(32)
    head = identity + bytes([n]) + expected
    initial = sum(sequence[:n],[])
    PROGRAM["stage"](db,mode,index,initial,head)
    old_file = PROGRAM["filename"](db,mode,n)
    old_data = old_file.read_bytes()
    check(len(head)==129 and len(list(db.iterdir()))==2, "no other cold store")
    check(all(bytes.fromhex(x) not in old_data+head and x.encode() not in old_data+head
              for x in pins["frame_sha256"][n:]), "no future complete-frame pins stored")
    child = subprocess.Popen([sys.executable,"-ISBO","resume425.py",mode],cwd=root,stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE,text=True)

    def send(line):
        child.stdin.write(line+"\n")
        child.stdin.flush()

    def take(name):
        line = child.stdout.readline()
        check(bool(line),"child closed")
        message = json.loads(line)
        check(message.pop("event")==name,"phase")
        return message

    try:
        cold = take("cold")
        check(cold["n"] == n and cold["trust_sha256"] == digest(head), "cold ordinal")
        validate_entries(cold.pop("entries"),n)
        steps = []
        for i in range(n,4):
            pin = pins["frame_sha256"][i]
            send(pin)
            asks = take("ask")
            check(asks["seq"]==i+1, "next sequence")
            demanded = asks["queries"]
            replies = {}
            for _, role, q, raw in sequence[i]:
                check(demanded[role] == q.hex(),"exact P414 request bytes")
                replies[role] = base64.b64encode(raw).decode()
            check(set(demanded)==set(replies),"no prefix fetch")
            send(json.dumps(replies))
            later = take("published")
            validate_entries(later.pop("entries"),i+1)
            check(later["seq"]==i+1 and later["old_readbacks"]==i+1-n,"retained versions")
            steps.append(dict(request=asks, after=later,expected=pin))
        final = take("final")
        check(final==dict(identity=pins["expected_sha256"],seq=4,prior_reads=4-n),"whole object")
    finally:
        child.stdin.close()
        rc = child.wait()
        child.stdout.close()
    check(rc == 0 and old_file.read_bytes()==old_data,"normal exit and immutable base")
    check((db/"current").read_bytes()==identity+b"\x04"+bytes.fromhex(pins["frame_sha256"][-1]),"latest")
    current = PROGRAM["stored"](PROGRAM["filename"](db,mode,4),(db/"current").read_bytes(),mode)
    validate_entries(current[3],4)
    return dict(mode=mode,prefix=n,cold=cold,steps=steps,exit=rc,final=final)


def main():
    cases = []
    for mode in ("compact","sqlite"):
        for n in range(5):
            with tempfile.TemporaryDirectory(dir=P) as tmp:
                cases.append(trial(Path(tmp),mode,n))
    return dict(modules={k:digest((P/k).read_bytes()) for k in CODE}, source=digest(source),
                python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,zlib=zlib.ZLIB_RUNTIME_VERSION,
                trials=cases)


if __name__ == "__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
