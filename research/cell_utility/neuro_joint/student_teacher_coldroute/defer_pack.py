"""Sparse first-query and first-proposal filters. The caller supplies the two ordered heads."""
from math import prod
from struct import pack,unpack_from

from .adjacent import width
from .defer import TABLES
from .routes import CASES,SIZES,valid


def levels(head):
    return 0 if head<0 else prod(x+1 for x in SIZES[head//12])


def header(case,heads,scheme):
    mode,limit=CASES[case][5:7]
    return pack("<BBhhBB",("short","long","count").index(mode),limit,*heads,0,1+TABLES.index(scheme))


def write(case,heads,scheme,entries):
    valid(len(entries)==2)
    if not any(entries):
        return b""
    out=bytearray(header(case,heads,scheme))
    for code,table in zip(heads,entries,strict=True):
        mask=0
        if scheme!="Z":
            out+=pack("<H",len(table))
        for e in sorted(table):
            z,*keys=e
            valid(0<=z<levels(code) and all(0<=h<1440 for h in keys))
            if scheme=="Z":
                valid(not keys)
                mask|=1<<z
            elif scheme=="Z+past":
                valid(keys)
                out+=pack("<BH"+"H"*len(keys),z,len(keys),*keys)
            else:
                valid(len(keys)==1)
                out+=pack("<BH",z,keys[0])
        if scheme=="Z":
            out+=mask.to_bytes(width(code),"little")
    return bytes(out)


def read(case,heads,scheme,raw):
    if not raw:
        return [set(),set()]
    valid(raw[:8]==header(case,heads,scheme))
    pointer=8
    entries=[]
    for code in heads:
        if scheme=="Z":
            length=width(code)
            value=int.from_bytes(raw[pointer:pointer+length],"little")
            table={(z,) for z in range(levels(code)) if value&(1<<z)}
            pointer+=length
        else:
            count,=unpack_from("<H",raw,pointer)
            pointer+=2
            table=set()
            for _ in range(count):
                z=raw[pointer]
                pointer+=1
                if scheme=="Z+past":
                    n,=unpack_from("<H",raw,pointer)
                    pointer+=2
                else:
                    n=1
                table.add((z,*unpack_from("<"+"H"*n,raw,pointer)))
                pointer+=n*2
        entries.append(table)
    valid(pointer==len(raw) and write(case,heads,scheme,entries)==raw)
    return entries


def enabled(key,prefix,scheme,table):
    if prefix is None:
        return False
    if scheme=="Z":
        return (key,) in table
    if scheme=="Z+past":
        return (key,*prefix) in table
    valid(scheme in ("Z+first","Z+at"))
    return (key,prefix[0 if scheme=="Z+first" else -1]) in table
