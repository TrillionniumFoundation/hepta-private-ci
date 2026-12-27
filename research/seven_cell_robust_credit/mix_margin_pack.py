"""Re-use only the verified, compressed development contrasts from the earlier T4 job."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from scale_audit import check

HERE = Path(__file__).resolve().parent


def digest(blob):
    return sha256(blob).hexdigest()


def build(previous,target):
    row = json.loads((HERE/"margin_pack.json").read_bytes())
    old = previous.read_bytes()
    check(digest(old)==row["job"])
    payload, = [s for s in old.splitlines() if s.startswith(b"EXAMPLES = {")]
    data = json.loads(payload.split(b" = ",1)[1])
    check(data["code"]==row["input"] and set(data)=={"code","schedule","payload"})
    check(data["schedule"]==[[c,(int(k[-4:])-2016)//2,n] for c,k,n,*_ in row["rows"]])
    src = (HERE/"mix_margin_device.py").read_bytes()
    check(src.count(b"EXAMPLES = None")==1)
    new = src.replace(b"EXAMPLES = None",payload)
    check(len(new)<256*1024)
    compile(new,"frozen.py","exec")
    with target.open("xb") as out:
        out.write(new)
    check(target.read_bytes()==new)
    return dict(source=digest(src),job=digest(new),bytes=len(new),contrast=row["input"],parent=row["job"])


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
