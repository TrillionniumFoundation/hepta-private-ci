"""Read a single list from the parent per round trip, validate and reply with a single list."""
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys


def ensure(value):
    if not value:
        raise ValueError("inconsistent packet")


def packets(source,sink,capture):
    for line in source:
        batch = json.loads(line)
        ensure(type(batch) is list and 1<=len(batch)<=512)
        ensure(all(type(q) is list and len(q)==4 and q[0]==batch[0][0] for q in batch))
        if len(batch)>1:
            ensure(all(q[3]>=0 for q in batch))
        for query in batch:
            yield json.dumps(query)
        values = [json.loads(x) for x in capture.getvalue().splitlines()]
        ensure(len(values)==len(batch))
        print(json.dumps(values,separators=(",",":")),file=sink,flush=True)
        capture.seek(0)
        capture.truncate(0)


def main(folder):
    script = Path(__file__).with_name("duty_score.py")
    ensure(sha256(script.read_bytes()).hexdigest()=="eadd0af68e73a5985052f413a37ab81f5889285586f250e50199a099cec5c306")
    score = runpy.run_path(str(script))
    read = score["read"]
    feed = read(script.with_name("sharp_feed.json"),
                "bf045d2b9bb217b5ec5d64e003773335ee95d9f1be66818afc9d2f3545201a30")
    visible = read(folder/"arms",feed["proposals"])
    targets = read(folder/"gold",feed["evaluation"])
    print("ready",flush=True)
    stream,sink = sys.stdin,sys.stdout
    capture = io.StringIO()
    try:
        sys.stdin = packets(stream,sink,capture)
        sys.stdout = capture
        score["serve"](visible,targets,feed["pairs"])
    finally:
        sys.stdin,sys.stdout = stream,sink


if __name__=="__main__":
    main(Path(sys.argv[1]))
