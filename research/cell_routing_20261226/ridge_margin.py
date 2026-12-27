"""Only native readouts and source bindings feed this call to the compiled HIA decision."""
from base64 import b64decode
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import sys
from struct import unpack

from four_sum import OUTPUT,Four,Q,reference as four
from native_life import need
from ridge_gram import VIEWS,canonical,digest
from ridge_peer import read
from ridge_solve import WINDOWS

PIN = "4c6caa32c89b8ce1f2537d70cc2429cea43e0fe9e95fc747eb62f5c984ccfd17"


def reference(raw,out,work):
    code,data = four(raw,out,work)
    if code:
        return code,data
    *scores,mask = OUTPUT.unpack(data)
    flags = sum((abs(v-4*Q)<124)<<i for i,v in enumerate(scores))
    return 0,OUTPUT.pack(*scores,mask|(flags<<4))


class Margin(Four):
    def __init__(self,folder):
        lib = Path(folder)/"ridge_margin.so"
        need(lib.is_file() and not lib.is_symlink() and sha256(lib.read_bytes()).hexdigest()==PIN,"library")
        self.library = ct.CDLL(str(lib.resolve()))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64
        self.reference = reference


def decision(engine,mat):
    code,values = engine.score(mat,15)
    return code&15,code>>4,values


def select(engine,records,anchor):
    modes = WINDOWS[int("free" in records[0]["groups"])]
    need(len(records)==4 and len(set(r["executable"] for r in records))==1 and
         all(r["view"]==i and set(r["groups"])==set(modes) and r["request"]==anchor
             for i,r in enumerate(records)),"binding")
    request = dict(profile="near-ridge-v1",requests={},source=anchor,records=[digest(r) for r in records])
    retained = {}
    for mode in modes:
        native = []
        for r in records:
            cells = r["groups"][mode]["cells"]
            need([c["tool"] for c in cells]==list(VIEWS),"tools")
            series = [unpack("<2638i",b64decode(c["scores"],validate=True)) for c in cells]
            native.append(list(zip(*series,strict=True)))
        mask = []
        codes = []
        for i,mat in enumerate(zip(*native,strict=True)):
            predicted,flags,raw = decision(engine,mat)
            codes.append(predicted)
            if flags:
                mask.append([i,flags])
        request["requests"][mode] = mask
        retained[mode] = codes
    return request,retained


def main(lib,remote,prefix,folder):
    rows = [read(remote/f"{prefix}_{j}.json") for j in VIEWS]
    message = read(folder/"return.json")
    req,_ = select(Margin(lib),rows,digest(message))
    (folder/"queries.json").write_bytes(canonical(req)+b"\n")
    print(digest(req),[(k,len(v),sum(m.bit_count() for j,m in v)) for k,v in req["requests"].items()])


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
