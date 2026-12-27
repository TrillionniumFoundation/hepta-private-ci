"""Reference split scorer. Reads one JSON cell bundle from stdin. No NumPy, storage or networking."""
from hashlib import sha256
from time import process_time_ns
import base64
import json
import struct
import sys
import zlib

REQ = struct.Struct("<32sQB64b")
REP = struct.Struct("<32sQBBq")
HEADER = struct.Struct("<32sBBQ")
COLUMNS = 15
LENGTH = HEADER.size+4*COLUMNS*(64+2080)


def require(value):
    if not value:
        raise ValueError("bad cell batch")


def encode(data):
    return base64.b64encode(zlib.compress(data,6)).decode("ascii")


def decode(text,bound):
    require(len(text)<=1000000)
    dec = zlib.decompressobj()
    buf = dec.decompress(base64.b64decode(text,validate=True),bound+1)
    require(dec.eof and not dec.unconsumed_tail and not dec.unused_data and len(buf)<=bound)
    return buf


def load(meta,cell,epoch,state):
    data = decode(meta["model"],LENGTH)
    require(len(data)==LENGTH and sha256(data).hexdigest()==meta["model_sha256"])
    tag,s,c,e = HEADER.unpack_from(data)
    require(tag.hex()==meta["version"] and (s,c,e)==(state,cell,epoch))
    values = struct.unpack_from("<"+str((64+2080)*COLUMNS)+"i",data,HEADER.size)
    p = [values[j*64:(j+1)*64] for j in range(COLUMNS)]
    offset = COLUMNS*64
    w = [values[offset+j*2080:offset+(j+1)*2080] for j in range(COLUMNS)]
    return tag,p,w


def checked(raw,cell,tag):
    require(len(raw)==REQ.size)
    v,identifier,owner,*z = REQ.unpack(raw)
    require(v==tag and owner==cell and identifier<8640 and z[-1]==31 and max(map(abs,z))<=124)
    return identifier,z


def response(x,p,w):
    g = sum(v*v for v in x)
    terms = [(1 if i==j else 2)*x[i]*x[j] for i in range(64) for j in range(i,64)]
    scores = [g*sum(a*b for a,b in zip(x,base))+31*sum(a*b for a,b in zip(terms,q))
              for base,q in zip(p,w)]
    winner = max(range(COLUMNS),key=scores.__getitem__)
    return winner,scores[winner]


def process(doc):
    cell = doc["cell"]
    require(type(cell) is int and 0<=cell<4 and len(doc["waves"])==2)
    waves = []
    previous = None
    for epoch,state in ((1,7),(2,3)):
        record = doc["waves"][epoch-1]
        tag,p,w = load(record,cell,epoch,state)
        if previous:
            require(tag!=previous)
            stale = REQ.pack(previous,0,cell,*([0]*63+[31]))
            try:
                checked(stale,cell,tag)
            except ValueError:
                pass
            else:
                raise ValueError("incorrect version accepted")
        previous = tag
        answer = {}
        for level in ("8","12"):
            rows = decode(record["requests"][level],8640*REQ.size)
            require(len(rows)%REQ.size==0)
            data = bytearray()
            last = -1
            start = process_time_ns()
            for i in range(0,len(rows),REQ.size):
                seq,x = checked(rows[i:i+REQ.size],cell,tag)
                require(seq>last)
                last = seq
                j,score = response(x,p,w)
                data.extend(REP.pack(tag,seq,cell,cell*COLUMNS+j,score))
            cpu = process_time_ns()-start
            answer[level] = dict(n=len(rows)//REQ.size,cpu_ns=cpu,
                request_sha256=sha256(rows).hexdigest(),reply_sha256=sha256(data).hexdigest(),replies=encode(data))
        waves.append(dict(version=tag.hex(),model_sha256=record["model_sha256"],levels=answer))
    return dict(cell=cell,waves=waves,stale_rejected=True)


if __name__=="__main__":
    print(json.dumps(process(json.load(sys.stdin)),sort_keys=True,separators=(",",":")))
