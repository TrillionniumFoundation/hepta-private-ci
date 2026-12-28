"""Prepare aligned public requests without sending evaluation labels to training."""
import hashlib
import json
import sys
import tarfile
import unicodedata
import zlib
from pathlib import Path

ARCHIVE = "7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8"
LANG = ("en-US","fr-FR","it-IT")
HELD = ("calendar","transport","cooking")
SIZES = (128,512,2048,8192)


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def body(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode()+b"\n"


def normalize(text):
    out = []
    for ch in unicodedata.normalize("NFKD",text).lower():
        if unicodedata.combining(ch):
            continue
        if ch.isspace():
            if out and out[-1]!=27:
                out.append(27)
        else:
            out.append(ord(ch)-97 if "a"<=ch<="z" else 26 if ch.isdigit() else 28)
    if out and out[-1]==27:
        out.pop()
    return bytes(out)


def read(path):
    check(sha(Path(path).read_bytes())==ARCHIVE,"public archive")
    rows = {}
    with tarfile.open(path) as source:
        for i,lang in enumerate(LANG):
            data = {}
            for line in source.extractfile("1.0/data/"+lang+".jsonl"):
                record = json.loads(line)
                key = int(record["id"])
                check(key not in data and record["locale"]==lang,"index")
                data[key] = (record["partition"],record["scenario"],normalize(record["utt"]))
            check(len(data)==16521,"rows")
            if i:
                check(set(rows)==set(data),"aligned keys")
            for k,(part,scenario,content) in data.items():
                if not i:
                    rows[k] = [part,scenario,[]]
                check(rows[k][:2]==[part,scenario],"aligned meta")
                rows[k][2].append(content)
    return rows


def split(rows):
    def order(prefix):
        return sorted(rows,key=lambda i:(sha((prefix+str(i)).encode()),i))
    accepted = []
    known = [set() for _ in LANG]
    for i in order("stream-v1/"):
        p,s,z = rows[i]
        if p!="train" or s in HELD or not all(z):
            continue
        if any(v in pool for v,pool in zip(z,known)):
            continue
        accepted.append(i)
        for v,pool in zip(z,known):
            pool.add(v)
        if len(accepted)==SIZES[-1]:
            break
    check(len(accepted)>SIZES[-2],"ladder")
    excluded = set().union(*known)
    by = {s:0 for p,s,z in rows.values()}
    validation = []
    for i in order("eval-v1/"):
        p,s,z = rows[i]
        if p!="test" or by[s]==28 or min(map(len,z))<16 or any(v in excluded for v in z):
            continue
        excluded.update(z)
        validation.append([i,s,[v.hex() for v in z]])
        by[s]+=1
    check(len(by)==18 and min(by.values())>0,"coverage")
    check(set(accepted).isdisjoint(t[0] for t in validation),"separate IDs")
    return accepted,validation,by


def train_blob(samples):
    check(all(row and max(row)<29 for row in samples),"training symbols")
    return zlib.compress(b"\xff".join(samples),9)


def run(archive,directory):
    rows = read(archive)
    train,test,counts = split(rows)
    root = Path(directory)
    root.mkdir()
    raw = body(test)
    (root/"evaluation.json").write_bytes(raw)
    catalog = {}
    for j,lang in enumerate(LANG):
        samples = [rows[i][2][j] for i in train]
        blob = train_blob(samples)
        (root/(lang+".train")).write_bytes(blob)
        catalog[lang] = dict(bytes=len(blob),sha256=sha(blob),
                             events=sum(len(s)+1 for s in samples))
    manifest = dict(archive=ARCHIVE,meaning="suffix-stream-v1",depth=6,symbols=30,
                    train_rows=len(train),train_ids=sha(body(train)),streams=catalog,
                    sizes=[*SIZES[:-1],len(train)],test_rows=len(test),test_sha256=sha(raw),
                    by_scenario=counts,held=list(HELD),unicode=unicodedata.unidata_version)
    (root/"suffix_inputs.json").write_bytes(body(manifest))
    return manifest


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
