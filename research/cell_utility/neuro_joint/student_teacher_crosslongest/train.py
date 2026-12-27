"""Compare shard-wise and pooled deterministic local training, with provenance retained."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
import sys
from types import SimpleNamespace

from ..student_teacher_crosssuffix import train as old

t,h,check = old.t,old.h,old.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","train.py","test_train.py")
HEADER = Struct(">HBB")
MISSING,REJECT,FOREIGN,LOCAL,TWO = range(5)


def encode(rows):
    check(len(rows)==8)
    return b"".join(HEADER.pack(keys[0],len(keys[-1]),y)+keys[-1] for keys,y in rows)


def decode(data):
    rows = []
    i = 0
    while i<len(data):
        check(i+HEADER.size<=len(data))
        key,size,y = HEADER.unpack_from(data,i)
        i += HEADER.size
        check(i+size<=len(data) and key<30*48 and y<=2)
        keys = old.identifiers(SimpleNamespace(roles=data[i:i+size],history=key))
        rows.append((keys,y))
        i += size
    check(len(rows)==8)
    return rows


def shard(row,index):
    conditions = [dict() for key in old.LEVELS]
    for keys,y in row:
        for table,k in zip(conditions,keys,strict=True):
            table[k] = table.get(k,0)|(1<<index if y==2 else 8)
    return conditions


def compile_rows(lessons,parts,mask):
    bits = [dict() for level in old.LEVELS]
    central = [defaultdict(list) for level in old.LEVELS]
    hist = defaultdict(lambda:[0,0,0])
    coarse = [0]*90
    for j,group in enumerate(lessons):
        for keys,y in group:
            hist[keys[0]][y] += 1
            coarse[(keys[0]//48)*3+y] += 1
            for f,k in enumerate(keys):
                central[f][k].append((j,y))
        for table,portion in zip(bits,parts[j],strict=True):
            for k,v in portion.items():
                table[k] = table.get(k,0)|v
    maps = {}
    for d in old.DOMAINS:
        domestic = mask if d=="retail" else 7-mask
        tables = []
        for values,independent in zip(bits,central,strict=True):
            table = {}
            check(values.keys()==independent.keys())
            for k,v in values.items():
                if v&8:
                    code = REJECT
                elif not v&domestic:
                    code = FOREIGN
                else:
                    code = TWO if v.bit_count()>=2 else LOCAL
                rows = independent[k]
                everyone = all(y==2 for j,y in rows)
                same = any((bool(mask&(1<<j))==(d=="retail")) for j,y in rows)
                several = len({j for j,y in rows})>=2
                check(code==1+int(everyone)*(1+int(same)*(1+int(several))))
                table[k] = code
            tables.append(table)
        maps[d] = tables
    return (tuple(coarse),dict(hist)),maps


def run(repo):
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    files["support"] = sha256((old.HERE/"support.json").read_bytes()).hexdigest()
    tick = h.now()
    pool,panels,details,_ = t.previous.lessons(repo)
    source = {}
    for panel,group in enumerate(t.PANELS):
        selection = t.p.select(pool,panels[group],"middle")
        for j in range(3):
            for teacher in range(3):
                source[panel,j,teacher] = [(old.identifiers(x[teacher].context),min(x[teacher].truth,2))
                                   for x in selection[j::3]]
    clocks = dict(projection=h.elapsed(tick))
    start = h.now()
    raw = {k:encode(v) for k,v in source.items()}
    clocks["encode"] = h.elapsed(start)
    start = h.now()
    back = {k:decode(packet) for k,packet in raw.items()}
    check(back==source)
    clocks["decode"] = h.elapsed(start)
    start = h.now()
    counts = {key:shard(row,key[1]) for key,row in back.items()}
    clocks["count"] = h.elapsed(start)
    start = h.now()
    packed,compiled,heads,models,sizes = [],[],[],{d:[] for d in old.DOMAINS},[]
    for panel,mask,tags in t.ORDERS:
        keys = [(panel if mask&(1<<i) else 0,i,int(teacher)) for i,teacher in enumerate(tags)]
        size = sum(len(raw[k]) for k in keys)
        sizes.append(size)
        digest = sha256(b"".join(raw[k] for k in keys)).hexdigest()
        packed.append([size,digest])
        head,tables = compile_rows([source[k] for k in keys],[counts[k] for k in keys],mask)
        heads.append(head)
        for d,table in tables.items():
            models[d].append(table)
            compiled.append([[repr(k),group[k]] for group in table for k in sorted(group)])
    clocks["merge_audit"] = h.elapsed(start)
    report = dict(files=files,material=details["inventory"],shards=len(raw),models=len(heads),
                  collection_bytes=sum(map(len,raw.values())),all_bytes=sum(sizes),
                  smallest=min(sizes),largest=max(sizes),packets=t.compact(packed),
                  conditions=t.compact(compiled))
    clocks["total"] = h.elapsed(tick)
    return report,clocks,heads,models,sizes


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
