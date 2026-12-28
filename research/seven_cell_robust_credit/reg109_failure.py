from pathlib import Path
from hashlib import sha256
import sys,json
from lineage_source import check,digest,wire


def records(base,label):
    relay=(base/(label+".json")).read_bytes()
    data=json.loads(relay)
    check(data["label"]==label and not data["complete"])
    check(wire(data)==relay)
    peers={}
    for role in ("actor","scorer"):
        d=base/(label+role)
        logs={}
        for p in sorted(d.iterdir()):
            if p.suffix not in (".log",".err",".jsonl",".json",".end"):
                continue
            raw=p.read_bytes()
            text=raw.decode("ascii",errors="replace")
            check(str(base) not in text and str(Path.home()) not in text)
            logs[p.name]=[sha256(raw).hexdigest(),text]
        peers[role]=logs
    return dict(relay=data,files=peers)


if __name__=="__main__":
    sys.stdout.buffer.write(wire([records(Path(sys.argv[1]),name) for name in sys.argv[2:]]))
