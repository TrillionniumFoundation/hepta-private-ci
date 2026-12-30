"""First two observation messages. No previous or current expert field is exposed."""
import sys,json
from pathlib import Path
DIR=Path(__file__).resolve().parent
START=DIR.parent/"action_start"
sys.path[:0]=[str(START),str(DIR.parent/"action_plan")]
from view import BASE,one,many,fields,text,check,current,tokens,window,agree,sha
from start import raw_name,Reader,Library,match,P,WORDS
from source16 import load
from empty import canonical
from mask import current as ident,history,with_dev

from library import extend_seen
from decode import records,prefixes,inside,near,center


def old(root,key):
    if key=="train":
        for path,meta in prefixes(root,"dev"):
            yield from records(path,meta)
    elif key in ("old","new"):
        yield from load(root,key)
    else:
        raise ValueError("split")


def stream(record):
    data={}
    for e in many(one(memoryview(record),1),1):
        name=bytes(one(e,1))
        if name in (b"goal",b"accessibility_trees"):
            data[name]=one(one(e,2),1)
    return text(one(data[b"goal"],1)),(v for n,v in fields(data[b"accessibility_trees"]) if n==1)


def names(boxes):
    return {s for b in boxes for s in b.names if s and len(tokens(s))<=6}
