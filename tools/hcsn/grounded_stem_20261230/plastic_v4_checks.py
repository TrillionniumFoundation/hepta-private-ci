"""Self-contained schema tests. Artificial frames are never included in measured records."""
from copy import deepcopy
from pathlib import Path
from random import Random
from struct import pack
import json
if __package__:
    from . import plastic_v4_hybrid as h
else:
    import plastic_v4_hybrid as h

e,c,need=h.e,h.c,h.need


def fake(raw,rng,n=4600):
    # Structural test only. Terminal bytes are arbitrary, never used as valid evidence.
    return (pack(">I",n)+b"\3"+rng.randbytes(n-4114)+pack(">Q",512)
            +c.expand(raw)+pack(">QB",9,0)+rng.randbytes(32))


def schema():
    rng=Random(20261230)
    high=dict(index=45,case=dict(context=3,loss=[320]*8,seal="f"*64),table=[[60160]*8 for _ in range(4)])
    low=dict(index=14,case=dict(context=0,loss=[0]*8,seal="0"*64),table=[[0]*8 for _ in range(4)])
    cases=[low,high]
    need(len(c.wire(high))==358,"length proof")
    for index in range(14,46):
        for context in range(4):
            cases.append(dict(index=index,case=dict(context=context,loss=[rng.randrange(321) for _ in range(8)],
                             seal=rng.randbytes(32).hex()),table=[[rng.randrange(60161) for _ in range(8)]
                             for _ in range(4)]))
    for i,d in enumerate(cases):
        raw=c.wire(d)
        need(c.unpack_fields(c.compact(raw))==raw,"canonical")
        frame=fake(raw,rng,4600+i%2)
        encoded=c.encode_frame(frame)
        need(encoded[0]==1 and c.decode_frame(encoded)==frame and len(encoded)==len(frame)-3981,
             "frame")
        need(len(h.encode(frame))<=len(encoded),"hybrid bound")
    changes=[(("index",),46),(("index",),13),(("index",),True),(("case","context"),4),
             (("case","loss",1),321),(("case","loss",3),-1),(("case","seal"),"A"*64),
             (("table",0,1),60161),(("table",3,4),1.5),(("table",2),[1]*9)]
    invalid=[b" "+c.wire(high),b"{}",b"[null]",b"a"*1536,b"\xff",b'{"x":1,"x":2}']
    for route,value in changes:
        d=deepcopy(high)
        row=d
        for k in route[:-1]:
            row=row[k]
        row[route[-1]]=value
        invalid.append(c.wire(d))
    for raw in invalid:
        frame=fake(raw,rng)
        need(c.encode_frame(frame)==b"\0"+frame and c.decode_frame(c.encode_frame(frame))==frame,
             "outside schema")
    d=bytearray(fake(c.wire(high),rng))
    d[-4137]=1
    need(c.encode_frame(bytes(d))==b"\0"+bytes(d),"nonzero high bits")
    long=fake(c.wire(high),rng,4602)
    need(c.encode_frame(long)==b"\0"+long,"wrong layout")
    # Counterexample to imposing the same target on all permitted encoder byte strings.
    huge=fake(bytes(rng.randrange(1,256) for _ in range(1536)),rng)
    sizes=[len(h.encode(x)) for x in (huge,pack(">I",70)+rng.randbytes(102),pack(">I",932)+rng.randbytes(964))]
    need(sum(sizes)+336>2432,"missing outside-domain counterexample")
    print("schema",len(cases),"raw fallbacks",len(invalid)+2,
          "unsupported synthetic group",sum(sizes)+336)


def reports():
    fixed=json.loads((h.HERE/"plastic_v4_results.json").read_bytes())
    hybrid=json.loads((h.HERE/"plastic_v4_hybrid_results.json").read_bytes())
    h.verify(hybrid)
    need(fixed["code"]==e.pins() and fixed["binary"]==hybrid["binary"],"same cold reader")
    for i,mode in enumerate(e.local.MODES):
        reference=fixed["rows"][i]
        newer=hybrid["rows"][i]
        e.summary(reference,mode)
        need(newer["journals"]==reference["journals"] and newer["cold"]==reference["cold"]
             and newer["decoded"]==reference["decoded"] and all(a<=b for a,b in
                zip(newer["counts"],reference["counts"],strict=True)), "strict byte equivalence")
        for route in [("counts",2),("cold","matched_costs"),("cold","cold_replayed")]:
            forged=deepcopy(reference)
            forged[route[0]][route[1]]+=1
            e.reject(lambda:e.summary(forged,mode),str(route))
    print("two archive pairs, 6 altered summaries refused")


if __name__=="__main__":
    schema()
    reports()
