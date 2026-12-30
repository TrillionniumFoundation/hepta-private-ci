"""Only the already evaluated public test slice. Never reads training data."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import urllib.request

HERE=Path(__file__).resolve().parent
SHA="dbf1a8dd9dab2a549a8c262bf7f7f1b451513d33e7da996ed2c7f0608ed9f446"
SIZE=37619233
URL="https://huggingface.co/datasets/ckg/AndroidControlParsed-20k/resolve/534125ceefa3814c7c4af6de85c5d2fb1fce81a8/data/test-00000-of-00001.parquet"


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def pack(v):
    return json.dumps(v,separators=(",",":"),ensure_ascii=True).encode("ascii")


def validated(b):
    check(len(b)==SIZE and digest(b)==SHA,"wrong public test bytes")
    return b


def fetch(dst):
    with urllib.request.urlopen(URL,timeout=120) as response:
        data=validated(response.read(SIZE+1))
    with Path(dst).open("xb") as f:
        f.write(data)


def episodes(path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    groups=defaultdict(dict)
    with pa.BufferReader(validated(Path(path).read_bytes())) as data:
        parquet=pq.ParquetFile(data)
        for batch in parquet.iter_batches(batch_size=32,columns=["episode_id","step_id","messages"],use_threads=False):
            for row in batch.to_pylist():
                task,t=row["episode_id"],row["step_id"]
                check(type(task)==type(t)==int and t>=0,"missing index")
                check(t not in groups[task],"duplicate episode and step")
                groups[task][t]=row["messages"]
    check(len(groups)==6155 and sum(map(len,groups.values()))==8417,"coverage")
    for i in sorted(groups):
        yield [(t,groups[i][t]) for t in sorted(groups[i])]


def field(row,key):
    parts=[m["content"] for m in row if m["role"]==key]
    check(len(parts)==1 and type(parts[0]) is str,"missing message")
    return parts[0]


def chronology(path):
    # Structural audit of prefix metadata only. This is not a model input.
    out=Counter()
    gaps=Counter()
    for group in episodes(path):
        last=None
        prev=[]
        all_steps=set()
        question=None
        for t,row in group:
            all_steps.add(t)
            q=digest(field(row,"instruction").encode())
            if question is None:
                question=q
            check(q==question,"mixed questions in one task")
            hist=[digest(z.encode()) for z in field(row,"previous_actions").splitlines() if z.strip()]
            out["rows"]+=1
            out["t0"]+=int(t==0)
            out["lists_t_minus_one"]+=int(len(hist)==max(0,t-1))
            out["full_prefix_rows"]+=int(len(all_steps)==t+1)
            if last is not None:
                out["observed_earlier"]+=1
                out["adjacent"]+=int(last+1==t)
                out["extends_previous_list"]+=int(hist[:len(prev)]==prev)
                gaps[t-last]+=1
            last=t
            prev=hist
        out["tasks"]+=1
        out["gap_free_to_last"]+=int(all_steps==set(range(last+1)))
    return dict(counts=dict(out),gap_histogram=dict(sorted(gaps.items())))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("--fetch",action="store_true")
    a=p.parse_args()
    if a.fetch:
        fetch(a.path)
    print(json.dumps(chronology(a.path),indent=2))
