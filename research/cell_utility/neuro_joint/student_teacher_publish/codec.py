"""Lossless snapshots, optional residuals during additions, and fixed state IDs."""
from base64 import b64encode,b64decode
import binascii
import json
import zlib

from prefix import encoded,root
from stream_owner import require
from ..student_teacher_integer.table import OPTIONS

EVENTS = ("begin","user","tool")
LAST = ("begin","speech","mixed","order","profile","change","other")
MASKS = tuple(map(str,range(1,8)))
COARSE = tuple(format(i,"04b") for i in range(16))
KEYS = COARSE+tuple(f"{k}.{e}.{v}.{u}" for k in COARSE for e in EVENTS for v in LAST for u in (0,1))
INDEX = {k:i for i,k in enumerate(KEYS)}
BASE = len(OPTIONS)+1
SPACE = BASE**len(MASKS)
MAX = 65536
FULL = ("plain","zip","table","table_zip")
RESIDUAL = ("delta","delta_zip")


def zip_value(obj):
    return b64encode(zlib.compress(encoded(obj),6)).decode("ascii")


def unpack_zip(raw):
    require(type(raw) is str and len(raw)<=2*MAX,"compressed body")
    decoder = zlib.decompressobj()
    data = decoder.decompress(b64decode(raw,validate=True),MAX+1)
    require(len(data)<=MAX and decoder.eof and not decoder.unused_data,"bounded body")
    obj = json.loads(data)
    require(encoded(obj)==data,"canonical contents")
    return obj


def validate(value):
    require(type(value) is list and len(value)==2 and len(encoded(value))<=MAX,"model")
    model,fit = value
    require(type(model) is dict and set(model)==set(MASKS) and
            all(type(table) is dict and all(key in INDEX and rule in OPTIONS for key,rule in table.items())
                for table in model.values()),"expert dictionary")
    require(type(fit) is dict and set(fit)=={"groups","accepted"} and type(fit["groups"]) is int
            and type(fit["accepted"]) is dict and 0<=len(fit["accepted"])<=fit["groups"],"calibration")


def codebook(model):
    states = set().union(*(part.keys() for part in model.values()))
    rows = {}
    for key in states:
        packed = 0
        for mask in MASKS:
            table = model[mask]
            packed = packed*BASE+(OPTIONS.index(table[key])+1 if key in table else 0)
        rows[INDEX[key]] = packed
    return rows


def reconstruct(rows):
    policies = {k:{} for k in MASKS}
    for i,packed in rows.items():
        for mask in reversed(MASKS):
            packed,digit = divmod(packed,BASE)
            if digit:
                policies[mask][KEYS[i]] = OPTIONS[digit-1]
        require(not packed,"rule range")
    return policies


def changes(value,previous):
    current = codebook(value[0])
    old = {} if previous is None else codebook(previous[0])
    entries = [i*SPACE+current.get(i,0) for i in sorted(set(current)|set(old))
               if current.get(i)!=old.get(i)]
    fit = None if previous and value[1]==previous[1] else value[1]
    return [entries,fit]


def restore(body,previous):
    entries,fit = body
    rows = {} if previous is None else codebook(previous[0])
    last = -1
    require(type(entries) is list and len(entries)<=len(KEYS),"state count")
    for word in entries:
        require(type(word) is int and 0<=word<len(KEYS)*SPACE,"state range")
        i,packed = divmod(word,SPACE)
        require(last<i and rows.get(i,0)!=packed,"ordered changes")
        last = i
        if packed:
            rows[i] = packed
        else:
            del rows[i]
    if fit is None:
        require(previous is not None,"missing full calibration")
        fit = previous[1]
    return [reconstruct(rows),fit]


def candidates(epoch,value,previous):
    validate(value)
    full = changes(value,None)
    options = dict(plain=value,zip=zip_value(value),table=full,table_zip=zip_value(full))
    if previous is not None:
        diff = changes(value,previous)
        options.update(delta=diff,delta_zip=zip_value(diff))
    digest = root(value)
    return {k:["offer",epoch,epoch-1 if k in RESIDUAL else 0,digest,k,body]
            for k,body in options.items()}


def shortest(messages):
    return min(messages,key=lambda k:(len(encoded(messages[k])),k in RESIDUAL))


def decode(epoch,base,digest,kind,body,previous):
    try:
        require(type(epoch) is int and epoch>0 and type(base) is int and kind in FULL+RESIDUAL,"header")
        if kind in RESIDUAL:
            require(previous is not None and base==epoch-1 and base>0,"missing or stale base")
        else:
            require(base==0,"unexpected base")
        if kind=="zip" or kind.endswith("_zip"):
            body = unpack_zip(body)
        if kind in ("plain","zip"):
            value = body
        else:
            value = restore(body,previous if kind in RESIDUAL else None)
        validate(value)
        require(root(value)==digest,"content mismatch")
        return value
    except (ValueError,TypeError,KeyError,IndexError,RecursionError,binascii.Error,zlib.error):
        raise ValueError("invalid candidate") from None
