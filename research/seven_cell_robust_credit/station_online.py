"""The policy has one framed input channel. Issue the entire seven-column decision before its reply."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from numpy.random import PCG64
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump
from stack_live import Stack
from station_controller import Account,Machine,Q
from station_data import COLS,CUT,Column,LOCK,PLAN,POINT,ROW,STACK,START
from station_fit import ARMS
from station_validate import Model

B = "26f85ad6d92ba3feaaaa97f4b1cf3011ebe7eeb3f1d9b89cc60557cf64c74bc4"
SEED = 241225
ACTION = struct.Struct("<BHH4BI")


def issue_features(features,t):
    lag = features[:15]
    common = lag[:3]+[abs(v-128) for v in lag[:3]]+[min(t,64)]
    tail = features[19:27]
    return dict(instant=common+[0]*8,recent=common+features[15:19]+[0]*4,raw=lag,
                slow=common+[0]*4+tail[4:],dual=common+tail,season=common+features[27:])


def run(stack,credit,compiled,train,start,n):
    check(start in (CUT,START) and start<n-1<=30000,"range")
    check(digest(HERE/"station_validate.json")==B and digest(HERE/"STATION_PLAN.md")==PLAN,"study")
    b = json.loads((HERE/"station_validate.json").read_bytes())
    check(b["code"]==digest(HERE/"station_validate.py"),"B code")
    tests = json.loads((HERE/"station_checks.json").read_bytes())
    check(tests["controller"]==digest(HERE/"station_controller.py"),"tested controller")
    metadata = json.loads((HERE/"station_data.json").read_bytes())
    check(metadata["code"]==digest(HERE/"station_data.py"),"data code")
    refs = [ARMS.index(d["parent"]) for d in b["decisions"]]
    source = sys.stdin.buffer
    output = sys.stdout.buffer
    heads = ARMS[2:]
    api = Stack(stack)
    device = Machine(compiled)
    owned = []
    try:
        check(api.lock==STACK,"stack")
        fn = mapped(credit,LOCK,"year",owned)["year_credit"]
        models = {k:Model(api,train/"fit",k) for k in heads}
        check(all(b["report"][k]["ticket"]==v.ticket for k,v in models.items()),"tickets")
        def read():
            raw = source.read(POINT.size)
            check(len(raw)==POINT.size,"frame")
            receipt.update(raw)
            return POINT.unpack(raw)
        receipt,states,actions = sha256(),sha256(),sha256()
        warm = [read() for _ in range(START)]
        columns = [Column(ys,api,fn) for ys in zip(*warm,strict=True)]
        for _ in range(START,start):
            for col,v in zip(columns,read(),strict=True):
                col.advance(v)
        accounts = [Account(device) for _ in COLS]
        random = PCG64(SEED)
        for t in range(start,n-1):
            k = t-start
            chunk = bytearray()
            for i,(col,account) in enumerate(zip(columns,accounts,strict=True)):
                check(len(col.x)==t,"lag")
                x = col.snapshot()
                states.update(ROW.pack(i,t,0,0,*x))
                points = issue_features(x,t)
                votes = (0,1)+tuple(m.tree.evaluate(points[key])[1] for key,m in models.items())
                mask = sum(v<<j for j,v in enumerate(votes))
                u = account.issue(k,votes,votes[refs[i]],int(random.random_raw())&(Q-1))
                chunk.extend(ACTION.pack(mask,u.p,u.coin,u.base,u.proposed,u.actual,u.leader,account.cash))
            output.write(chunk)
            output.flush()
            actions.update(chunk)
            for col,account,v in zip(columns,accounts,read(),strict=True):
                matured = col.advance(v)
                if k:
                    account.settle(k+1,matured)
        for col,account,v in zip(columns,accounts,read(),strict=True):
            account.settle(n-start,col.advance(v))
        check(not source.read(1),"trailing input")
        for model in models.values():
            model.tree.verify()
        record = dict(B=B,plan=PLAN,source=receipt.hexdigest(),states=states.hexdigest(),
                      actions=actions.hexdigest(),start=start,n=n,seed=SEED,
                      code=digest(Path(__file__)),reports=[a.report() for a in accounts])
        output.write(dump(record))
        output.flush()
    finally:
        api.close()
        device.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:5]),*map(int,sys.argv[5:]))
