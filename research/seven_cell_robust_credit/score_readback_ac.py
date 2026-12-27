"""Reserve actual ten-output groups on AC before any fresh B operation."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import encoded,require
from fremont_live import join
from score_readback import reserve,pending,accept,readonly
from settle_observed import valid
from settle_store import token


def negatives(path,epoch,mode,ids,slot,answer):
    def changed():
        return json.loads(encoded(answer))
    trials = []
    for position in (1,2,3,4):
        copy = changed()
        copy[1][position] = "0"*64
        trials.append(copy)
    a = changed()
    a[0] = token(encoded(epoch))
    trials.append(a)
    a = changed()
    a[1][5][0] ^= 1
    trials.append(a)
    for trial in trials:
        try:
            accept(path,epoch,mode,ids,slot,trial)
        except ValueError:
            continue
        raise ValueError("accepted a misbound score")
    return len(trials)


def operate(root,path,epoch,replies=None):
    init = replies is None
    require(valid(epoch) and path.exists()!=init,"new owner or existing journal")
    if not init:
        require(len(replies)==96,"width")
    out = []
    seen = set()
    channels = []
    bad = 0
    for year in range(2013,2025):
        mode = "fremont"+str(year)
        old = root/mode
        ids = join(old,(old/"public").read_bytes())
        source = json.loads((old/"observed").read_bytes())
        require(source["mode"]==mode and source["role"]=="AC","source")
        channel = sha256()
        raw = source["observations"]
        require(len(raw)==80,"rows")
        for slot in range(8):
            rows = raw[slot*10:slot*10+10]
            receipts = {line.rsplit(" ",1)[1] for line in rows}
            require(len(receipts)==10 and not seen.intersection(receipts),"repeat receipt")
            seen.update(receipts)
            if init:
                packet = reserve(path,epoch,mode,ids,slot,rows)
            else:
                packet = pending(path,epoch,mode,ids,slot)
            require(packet[1][4]==source["stamps"][slot]==token(encoded(rows)),"original identity")
            if not init:
                reply = replies[len(out)]
                before = token(path.read_bytes())
                bad += negatives(path,epoch,mode,ids,slot,reply)
                require(before==token(path.read_bytes()),"invalid writes")
                require(accept(path,epoch,mode,ids,slot,reply)=="recorded","first delivery")
                before = token(path.read_bytes())
                require(accept(path,epoch,mode,ids,slot,reply)=="cached","second delivery")
                require(before==token(path.read_bytes()),"duplicate writes")
                key = reply[1][1:-1]
                for row in (packet[1],reply[1],["replayed",*key],["verified",*key]):
                    channel.update(encoded(row))
            out.append(packet)
        if not init:
            require(channel.hexdigest()==source["channel"],"different historical channel")
            channels.append(channel.hexdigest())
    if init:
        return out
    with readonly(path) as db:
        saved = db.execute("SELECT answer FROM sent ORDER BY mode,slot").fetchall()
    require([v[0] for v in saved]==list(map(encoded,replies)),"reply journal")
    return dict(requests=token(encoded(out)),answers=token(encoded(replies)),recorded=len(out),
                cached=len(out),rejected=bad,channels=channels,receipts=len(seen))


if __name__=="__main__":
    os.umask(0o077)
    source,path,epoch,*args = sys.argv[1:]
    require(len(args)<=1,"args")
    data = None if not args else json.loads(Path(args[0]).read_bytes())
    sys.stdout.buffer.write(encoded(operate(Path(source),Path(path),epoch,data)))
