"""Derive the second-round challenge from the first-round replies alone."""
from pathlib import Path
import sys

from suffix_inputs import LANG, check, sha, body
from suffix_remote import (WIDTH, ROW, seal, open_packet, reply_meta, decode_request,
                           number, valid_path)


def verified(request,replies,second=None,needed=None):
    head,rows = decode_request(request)
    check(len(replies)==len(LANG),"source count")
    data = []
    for j,(name,reply) in enumerate(zip(LANG,replies)):
        tag,raw = open_packet(reply)
        n = len(rows) if second is None else needed
        check(tag==reply_meta(name,head["states"][j],request,second,n),"response binding")
        data.append(raw)
    return data


def propose(request,replies):
    head,rows = decode_request(request)
    streams = verified(request,replies)
    stride = WIDTH*2+8
    check(all(len(s)==len(rows)*stride for s in streams),"answer lengths")
    accepted = {}
    winners = []
    challenge = bytearray()
    for i in range(len(rows)):
        a = i*stride
        b,c = a+WIDTH,a+2*WIDTH
        upper = [number(s[a:b]) for s in streams]
        margins = [number(s[b:c]) for s in streams]
        paths = [s[c:c+8] for s in streams]
        check(all(valid_path(p) for p in paths) and min(upper)>0 and
              all(0<=v<=u for u,v in zip(upper,margins)),"round one")
        k = upper.index(max(upper))
        winners.append(k)
        if margins[k]>sum(upper)-upper[k]:
            accepted[i] = paths[k]
        else:
            challenge.extend(ROW.pack(i,paths[k]))
    second = seal(dict(round=2,request=sha(request),first=[sha(r) for r in replies],
                       count=len(rows)-len(accepted)),bytes(challenge))
    return accepted,winners,second


def read(paths):
    return [Path(p).read_bytes() for p in paths]


if __name__=="__main__":
    taken,winners,challenge = propose(Path(sys.argv[1]).read_bytes(),read(sys.argv[2:]))
    with Path("challenge").open("xb") as f:
        f.write(challenge)
    sys.stdout.buffer.write(body(dict(accepted=len(taken),asked=len(winners)-len(taken),
                                      bytes=len(challenge),sha256=sha(challenge))))
