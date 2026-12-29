"""Replay a prefix-only controller. Data receipt is checked outside it after issue."""
import argparse
from collections import deque
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import resource
from struct import Struct
import time

from engine import CHECKPOINT,H,LEADS,PROFILE,ROW,TRIALS,check,controller,dump,read_immutable,sha
from supply import SPEC


def checked(p,d):
    check(not p.is_symlink() and p.is_file() and p.stat().st_size<8_000_000,"input")
    b = p.read_bytes()
    check(sha(b)==d,"identity")
    return b


def old(args):
    # Independently bound archive vs live endpoints. Neither is an inference input to the other.
    previous = json.loads(checked(args.result33,"2aa2dec93a2534ef70b9b6b3c6d4f81524c2a37628313db6da3ef998c48e7891"))
    v = previous["old"]
    archive = checked(args.reference/"recorded",v["archive_hash"])
    held = checked(args.reference/"predecessor",v["precursor_hash"])
    history = json.loads(checked(args.old/"ISSUED.json","e49e68f682d8e1ee3d5af0a9b03ce19157496510ca78a0c157e26bd70d18f867"))
    stream = checked(args.old/"stream"/"sealed.bin",history["receipt"]["stream"])
    frozen = checked(args.old/"stream"/"anchor_63.bin",history["retention"]["anchors"]["63"])
    check(held==frozen[4*(12288+1025*9):4*(12288+1025*12)],"parent")
    ancestry = sha256()
    unchanged = different = 0
    for j in range(628):
        if j%32==31:
            sample = checked(args.old/"stream"/("anchor_"+str(j)+".bin"),
                              history["retention"]["anchors"][str(j)])
        for k,h in enumerate(LEADS):
            q = read_immutable(("recover",0,("event","version"),LEADS),h,archive,j)
            check(q==Struct("<d").unpack_from(stream,2912*j+72+936*k+111*8)[0],"committed output")
            if j%32!=31:
                continue
            x = Struct("<1024f").unpack_from(sample,4096*(9+k))
            v0 = read_immutable(("appliances",600,("hidden1024",),LEADS),h,held,x)
            v1 = read_immutable(("appliances",600,("hidden1024",),LEADS),h,bytes(held),x)
            check(v0==v1,"old prediction")
            ancestry.update(Struct("<f").pack(v1))
            unchanged += 1
            different += int(v1!=q)
    return dict(archive_reads=1884,live_reads=unchanged,different_from_archive=different,
                root=sha(held),chain=ancestry.hexdigest(),prior_losses=v["losses"])


def append(f,payload):
    check(f.write(payload)==len(payload),"issue")
    f.flush()
    os.fsync(f.fileno())


def run_one(name,source,receipt,cp,out,metadata):
    # The decision side is instantiated before the input stream is opened.
    engine = controller(PROFILE[name],cp["models"],cp["rules"])
    event = next(engine)
    past = deque(maxlen=4032)
    count,clock = 0,None
    chain,prefix,raw = sha256(),sha256(),sha256()
    rows = out/(name+".rows")
    logs = out/(name+".sealed")
    with source.open("rb") as feed,rows.open("xb") as bx,logs.open("xb") as lx:
        header = feed.readline()
        check(header==b"time,value\n","header")
        raw.update(header)
        def consume(n):
            nonlocal count,clock
            vals = []
            for _ in range(n):
                line = feed.readline()
                stamp,field = line.decode("ascii").split(",")
                t = datetime.fromisoformat(stamp)
                check(clock is None or (t-clock).total_seconds()==600,"clock")
                clock = t
                val = float(field)
                check(isfinite(val),"observation")
                past.append(val)
                vals.append(val)
                count += 1
                prefix.update(line)
                raw.update(line)
            return vals
        consume(4032)
        for j in range(TRIALS):
            check(event==("history",j) and count==4032+25*j,"visible frontier")
            status,index,body,weights = engine.send(tuple(past))
            check((status,index)==("issued",j),"early outcome")
            record = dump([j,count,prefix.hexdigest(),chain.hexdigest(),json.loads(body)])
            append(bx,weights)
            append(lx,record)
            chain.update(sha256(record).digest())
            values = consume(25 if j<TRIALS-1 else 24)
            event = engine.send(tuple(values[h-1] for h in H))
        check(not feed.read(1) and count==7931 and event[0]=="done","terminal")
        check(feed.tell()==receipt["projection_bytes"] and raw.hexdigest()==receipt["projection_sha256"]
              and receipt["git_blob"]==metadata["sha"] and receipt["rows"]==count,"source receipt")
    result = event[1]
    check(next(engine,None) is None,"extra proposal")
    b = checked(rows,result["row_chain"])
    check(len(b)==8424*ROW.size,"complete output")
    sealed = logs.read_bytes().splitlines(keepends=True)
    root = sha256()
    for line in sealed:
        root.update(sha256(line).digest())
    check(root.digest()==chain.digest() and len(sealed)==TRIALS,"seals")
    result["receipt"] = dict(chain=root.hexdigest(),prefix=prefix.hexdigest(),rows=count,
                             sealed_bytes=logs.stat().st_size,weight_bytes=len(b))
    return result


def run(args):
    os.umask(0o077)
    t,cpu = time.perf_counter(),time.process_time()
    spec = json.loads(checked(Path(__file__).resolve().parents[3]/"research"/
                      "hcsn_exchange34_20261229"/"SOURCES.json",SPEC))
    issuance = json.loads(checked(args.receipt,args.receipt_sha256))
    check(issuance["spec"]==SPEC and set(issuance["inputs"])==set(PROFILE),"source set")
    args.out.mkdir(mode=0o700)
    before = old(args)
    cp = json.loads(checked(args.checkpoint,CHECKPOINT))
    tasks = {}
    for name in ("weather","tetuan"):
        tasks[name] = run_one(name,args.data/(name+".csv"),issuance["inputs"][name],
                              cp,args.out,spec["tasks"][name])
        check(sha(dump(cp))==CHECKPOINT,"checkpoint mutation")
    check(old(args)==before,"old service changed")
    return dict(receipt_sha256=args.receipt_sha256,old=before,tasks=tasks,
                descriptive=all(v["tests"]["descriptive"] for v in tasks.values()),
                claim="insufficient_evidence",new_full_model_runs=0,external_observer=False,
                wall_seconds=time.perf_counter()-t,cpu_seconds=time.process_time()-cpu,
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for name in ("result33","reference","old","checkpoint","data","receipt","out"):
        cli.add_argument("--"+name,type=Path,required=True)
    cli.add_argument("--receipt-sha256",required=True)
    print(dump(run(cli.parse_args())).decode(),end="")
