"""Load the pinned Q48 rows and their stored reference intervals, without CDF calls."""
from fractions import Fraction as F
from struct import Struct
import json
import zlib
from age_runtime import WORK,check,sha,pinned

BASE = WORK/"renewal31"
SPLIT = WORK/"age31"
ORIGIN = "842a7e9d7f150384586e08054b1c8e06d765ce8f082726cb6ab140ae75a7bbd6"
EDIT = "9d32c0083f2f228423ddaf9304034e762ac901e48332592cf8c27d12807a9f25"
Q = 1<<48
S = 1<<160
K = 10**21


def start(L,tag):
    x = sorted([F(i,4*L) for i in range(1,16*L,2)]+[F(".25"),F(".45"),F(".85"),F("1.25")])
    check(x.index(F(".85"))==(9 if L==4 else 16))
    w = [0]*(len(x)+L+1)
    if not tag:
        w[x.index(F(".45"))] = 4
    else:
        w[x.index(F(".25"))] = 2
        w[x.index(F("1.25"))] = 1
        w[len(x)+L//2] = 1
    return w


def binary(parent,meta,m):
    prefix = parent/meta["key"]
    b = prefix.with_suffix(".q48").read_bytes()
    check(len(b)==meta["bytes"]==8*m*(m+1) and sha(b)==meta["field"])
    raw = zlib.decompress(prefix.with_suffix(".proof.z").read_bytes())
    check(sha(raw)==meta["proof"])
    data = json.loads(raw)
    block = Struct("<%dQ"%m)
    *rows,r = block.iter_unpack(b)
    check(len(rows)==m and all(sum(row)==Q for row in rows))
    return b,rows,r,data


def sources():
    signed = []
    for parent,lock in ((BASE,ORIGIN),(SPLIT,EDIT)):
        p = parent/"RESULTS.json"
        pinned(p,lock)
        signed.append(json.loads(p.read_bytes()))
    source,renewed = signed
    check(renewed["source"]==ORIGIN)
    edits = {x["key"]:x for x in renewed["cases"]}
    check(len(source["cases"])==6 and len(edits)==12)
    for item in source["cases"]:
        L = item["L"]
        check(L in (4,8))
        n = 8*L+4
        m = n+L+1
        blob,rows,reward,data = binary(BASE,item,m)
        check(data["stored_matrix"]==list(map(list,rows)) and list(reward)==data["stored_reward"])
        check(data["table_width"]==S)
        v = data["reference"]
        yield item,L,0,blob,rows,reward,v,data["defect"],data["runs"]
        for name in ("moment","half"):
            meta = edits[name+"_"+item["key"]]
            check(meta["source"]==item["field"])
            b,p,r,rec = binary(SPLIT,meta,m)
            check(r==reward and p[n:]==rows[n:])
            check([list(z[n:n+2]) for z in p[:n]]==meta["R0_R1"])
            for i in range(n):
                check(rows[i][:n]+rows[i][n+2:]==p[i][:n]+p[i][n+2:])
                check(p[i][n]+p[i][n+1]==r[i])
            yield meta,L,1,b,p,r,v,[q["defect"] for q in rec["proof"]],rec["runs"]
