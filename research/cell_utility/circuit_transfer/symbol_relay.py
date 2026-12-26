"""Prepare isolated training shards and verify returned counts against a public replay."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import feature_gap_fit as f
import symbolic_tape as st
import symbol_cell as s
from symbol_cell import check


def slot(j):
    return (j%4+j//4)%4


def streams(tape):
    for topic in f.td.TOPICS:
        for target in f.e.TARGETS:
            yield topic,target,list(st.training(tape,topic,target))


def batches(tape,device,generation=0):
    check(s.OLD==f.e.ORIGINAL and s.natural(device,4),"constants")
    out = []
    for fold,(_,_,episodes) in enumerate(streams(tape)):
        for band in range(4):
            start = 32*band
            piece = [episodes[j] for j in range(start,start+32) if slot(j)==device]
            out.append([[fold,device,band,generation],piece])
    return out


def request(batch):
    return base64.b64encode(zlib.compress(s.compact(batch),9)).decode("ascii")


def verify(batch,d):
    check(len(d)==len(batch),"incomplete")
    reports = []
    for (key,seq),record in zip(batch,d,strict=True):
        summary,direct = s.packet(key,seq)
        index,digest,unc,coded,replay,replay_z,blob = record
        content = base64.b64decode(blob,validate=True)
        check(index==key and len(content)==coded and s.inflate(content)==summary
              and sha256(summary).hexdigest()==digest and len(summary)==unc
              and len(direct)==replay and type(replay_z) is int and replay_z>0,"result")
        _,n,names,x,y,_ = s.parse(summary)
        reports.append(dict(key=key,sha=digest,plain=unc,compressed=coded,rows=replay,rows_z=replay_z,
                            local_z=len(zlib.compress(summary,9)),local_rows_z=len(zlib.compress(direct,9)),
                            n=n,symbols=len(names),width=len(x),columns=len(y)))
    return reports


def prepare(path,folder):
    tape = st.read(path)
    for device in range(4):
        data = request(batches(tape,device))
        (folder/("input"+str(device))).write_text(data,encoding="ascii")
        print(device,len(data))


def receipt(path,folder):
    tape = st.read(path)
    records = []
    for device in range(4):
        data = json.loads((folder/("out"+str(device))).read_bytes())
        records.extend(verify(batches(tape,device),data))
    return dict(public=st.identify(tape),records=records,production=False)


if __name__=="__main__":
    op,path,folder = sys.argv[1:]
    if op=="input":
        prepare(path,Path(folder))
    elif op=="check":
        print(json.dumps(receipt(path,Path(folder)),separators=(",",":"),sort_keys=True))
    else:
        raise ValueError("operation")
