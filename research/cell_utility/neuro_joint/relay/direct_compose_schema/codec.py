"""Per-frame reversible public structural coding, no previous observations."""
import json
from struct import pack,unpack
import zlib
import msgpack
import zstandard as zstd
from prefix import encoded
from ..direct_repeated.study import check


SHAPES = ("json","message","fields")
FORMATS = ("raw","zlib","zstd3","zstd10")+tuple(
            s+"_"+c for s in SHAPES for c in ("plain","zlib","zstd3"))
MODES = FORMATS+("mixed",)


def schema(model):
    obj = type(model).model_json_schema()
    # Only declared static property names. No description or default.
    keys = set(obj.get("properties",{}))
    for node in obj.get("$defs",{}).values():
        keys.update(node.get("properties",{}))
    return encoded(sorted(keys))


def rewrite(node,book,decode=False):
    if isinstance(node,list):
        return [rewrite(v,book,decode) for v in node]
    if isinstance(node,dict):
        result = {}
        for k,v in node.items():
            if decode:
                if type(k) is int:
                    check(0<=k<len(book),"property code")
                    name = book[k]
                else:
                    check(isinstance(k,str),"key type")
                    name = k
            else:
                check(isinstance(k,str),"field name")
                name = book.get(k,k)
            check(name not in result,"duplicate")
            result[name] = rewrite(v,book,decode)
        return result
    return node


def mp(value):
    return msgpack.packb(value,use_bin_type=True,use_single_float=False)


def nested(raw):
    return [[name,k,json.loads(record)] for name,k,record in json.loads(raw)]


def canonical(rows):
    return encoded([[name,k,json.dumps(record,sort_keys=True,default=str,allow_nan=False)]
                    for name,k,record in rows])


class Codec:
    def __init__(self,public=None):
        self.levels = {f"zstd{k}":zstd.ZstdCompressor(level=k) for k in (3,10)}
        self.decoder = zstd.ZstdDecompressor()
        self.book = None
        if public is not None:
            names = json.loads(public)
            check(isinstance(names,list) and all(isinstance(k,str) for k in names),"schema")
            check(sorted(set(names))==names,"ordering")
            self.book = names
            self.ids = {k:i for i,k in enumerate(names)}

    def transform(self,obj,scheme):
        if scheme=="json":
            return encoded(obj)
        if scheme=="message":
            return mp(obj)
        check(scheme=="fields" and self.book is not None,"no book")
        return mp(rewrite(obj,self.ids))

    def encode(self,raw,mode):
        if mode=="raw":
            return raw
        if mode=="mixed":
            obj = nested(raw)
            inputs = {s:self.transform(obj,s) for s in SHAPES}
            options = [raw]+[self.wrap(raw,k) for k in FORMATS[1:4]]
            options.extend(self.wrap(inputs[name],compress) for name in SHAPES
                           for compress in ("plain","zlib","zstd3"))
            i = min(range(len(options)),key=lambda j:len(options[j]))
            return bytes([i])+options[i]
        check(mode in FORMATS,"codec")
        if "_" in mode:
            scheme,mode = mode.split("_")
            raw = self.transform(nested(raw),scheme)
        return self.wrap(raw,mode)

    def wrap(self,data,mode):
        if mode=="zlib":
            wire = zlib.compress(data,6)
        elif mode=="plain":
            wire = data
        else:
            wire = self.levels[mode].compress(data)
        return pack(">I",len(wire))+wire

    def decode(self,wire,mode,n):
        if mode=="mixed":
            check(wire and wire[0]<len(FORMATS),"tag")
            mode,wire = FORMATS[wire[0]],wire[1:]
        check(mode in FORMATS,"codec")
        if mode!="raw":
            check(len(wire)>=4 and unpack(">I",wire[:4])[0]==len(wire)-4,"length")
            wire = wire[4:]
            scheme = None
            if "_" in mode:
                scheme,mode = mode.split("_")
            if mode=="zlib":
                z = zlib.decompressobj()
                wire = z.decompress(wire)+z.flush()
                check(z.eof and not z.unused_data,"stream")
            elif mode in self.levels:
                wire = self.decoder.decompress(wire,allow_extra_data=False)
            if scheme is not None:
                if scheme=="json":
                    obj = json.loads(wire)
                else:
                    obj = msgpack.unpackb(wire,raw=False,strict_map_key=False)
                    if scheme=="fields":
                        check(self.book is not None,"missing book")
                        obj = rewrite(obj,self.book,True)
                wire = canonical(obj)
        check(len(wire)==n,"canonical size")
        return wire


def agreement(mode,available,version_matches):
    if not version_matches:
        return None
    if not available and (mode.startswith("fields") or mode=="mixed"):
        return "zlib"
    return mode
