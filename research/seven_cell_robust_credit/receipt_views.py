"""Custodian for one year of the four additional cities in UCI 394."""
import csv
import ctypes as ct
import ctypes.util
from datetime import datetime, timedelta
from decimal import Decimal
import io
import os
from pathlib import Path
import struct
import sys
import zipfile

from share_core import digest, encode, require, save

ZIP = "3d1e830a3950fe8c92bd8d034644f91b6185280fe315ee4bc8814b88ef7c303b"
RAR = "b1228b1516e0146c562efce5e7fd9d14e42a4a50e9d29baffc0242a00f27a7a3"
CITIES = ("Chengdu","Guangzhou","Shanghai","Shenyang")
RECORD = struct.Struct(">4sQI")
NONE = (1<<32)-1
CUTS = [25000,50000,75000,100000,150000]


def unpack(source,rar):
    require(digest(source)==ZIP,"UCI 394")
    with zipfile.ZipFile(source) as z:
        data=z.read("FiveCitiePMData.rar")
    if not rar.exists():
        save(rar,data)
    require(digest(rar)==RAR,"RAR")


def streams(path):
    require(digest(path)==RAR,"fixed archive")
    lib=ct.CDLL(ctypes.util.find_library("archive"))
    I,P,S=ct.c_int,ct.c_void_p,ct.c_char_p
    def fn(name,result,*args):
        f=getattr(lib,"archive_"+name)
        f.restype=result
        f.argtypes=list(args)
        return f
    new=fn("read_new",P)
    support=fn("read_support_format_rar",I,P)
    start=fn("read_open_filename",I,P,S,ct.c_size_t)
    nxt=fn("read_next_header",I,P,ct.POINTER(P))
    get=fn("entry_pathname",S,P)
    size=fn("entry_size",ct.c_int64,P)
    data=fn("read_data",ct.c_ssize_t,P,P,ct.c_size_t)
    close=fn("read_free",I,P)
    archive=new()
    names={city+"PM20100101_20151231.csv":city for city in CITIES}
    try:
        require(support(archive)==0 and start(archive,os.fsencode(path),32768)==0,"libarchive")
        entry=P()
        while True:
            code=nxt(archive,ct.byref(entry))
            if code==1:
                break
            require(code==0,"member")
            name=get(entry).decode("ascii")
            if name in names:
                n=size(entry)
                require(0<n<=4000000,"extent")
                raw=ct.create_string_buffer(n)
                require(data(archive,raw,n)==n,"CSV extent")
                yield names.pop(name),raw.raw
        require(not names,"cities")
    finally:
        close(archive)


def read_column(raw,year):
    out={}
    for r in csv.DictReader(io.TextIOWrapper(io.BytesIO(raw),encoding="ascii",newline="")):
        y=int(r["year"])
        if y<year:
            continue
        if y>year:
            break
        t=datetime(y,int(r["month"]),int(r["day"]),int(r["hour"]))
        require(t not in out,"repeated timestamp")
        x=r["PM_US Post"].strip()
        v=None
        if x not in ("NA",""):
            exact=Decimal(x)*1000
            require(exact.is_finite() and 0<=exact<NONE and exact==int(exact),"milliunit")
            v=int(exact)
        out[t]=v
    require(len(out)==365*24,"calendar")
    return out


def key(t):
    return int(t.strftime("%Y%m%d%H"))


def build(source,year,target):
    require(year in (2014,2015),"stage")
    target.mkdir(mode=0o700)
    rar=source.with_suffix(".rar")
    unpack(source,rar)
    result={}
    for name,buf in streams(rar):
        series=read_column(buf,year)
        y0=datetime(year,1,1)
        labels=bytearray()
        sides=[bytearray(),bytearray()]
        for day in range(365):
            for step in range(10):
                t=y0+timedelta(days=day,hours=8+step)
                x,y=series[t],series[t+timedelta(hours=1)]
                labels.append(6 if x is None else sum(x>=z for z in CUTS))
                for i in (0,1):
                    value=y if y is not None and (y>=75000)==i else NONE
                    sides[i]+=RECORD.pack(b"PMR1" if i else b"PMR0",key(t+timedelta(hours=1)),value)
        result[name]={}
        for suffix,body in zip(("input","0","1"),[labels,*sides],strict=True):
            q=target/f"{name}.{suffix}"
            save(q,body)
            q.chmod(0o400)
            result[name][suffix]=digest(q)
    return dict(source=ZIP,year=year,files=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(build(Path(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))))
