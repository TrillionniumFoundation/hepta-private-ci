"""Exact inclusive-key window events and independently framed retained records."""
import hashlib
import json
import os
import struct
import zlib

MAGIC=b'HEV1\r\n\x00\x00'
MAX_RECORD=4<<20

def plan(mask,low,high,left,right):
    if type(left) is not int or type(right) is not int or not 0<=left<=right<=0x3ff0000000000000:
        raise ValueError('finite nonnegative binary64 alpha domain')
    if not (len(mask)==len(low)==len(high)) or not mask:raise ValueError('complete nonempty rows')
    initial=[];changes={}
    for s,(row,lrow,hrow) in enumerate(zip(mask,low,high)):
        if len(row)!=6 or len(lrow)!=6 or len(hrow)!=6 or any(type(v) is not bool for v in row) or not any(row):raise ValueError('nonempty six-action parent mask')
        now=[]
        for a,allowed in enumerate(row):
            lo,hi=lrow[a],hrow[a]
            if type(lo) is not int or type(hi) is not int:raise ValueError('integer window keys')
            if not allowed:
                if lo!=-1 or hi!=-1:raise ValueError('empty window sentinel')
                now.append(False);continue
            if not left<=lo<=hi<=right:raise ValueError('window inside parent')
            now.append(lo==left)
            if lo>left:changes.setdefault(lo,[]).append((s,a,True))
            if hi<right:changes.setdefault(hi+1,[]).append((s,a,False))
        if not any(now):raise ValueError('empty first-cell mask')
        initial.append(now)
    boundaries=[left,*sorted(changes),right+1]
    return initial,[(boundaries[i],boundaries[i+1]-1,changes.get(boundaries[i],[])) for i in range(len(boundaries)-1)]

def write_frame(stream,record,max_total=28<<20):
    plain=json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if len(plain)>MAX_RECORD:raise OverflowError('record cap')
    payload=zlib.compress(plain,6)
    if len(payload)>MAX_RECORD:raise OverflowError('compressed record cap')
    raw=struct.pack('>Q',len(payload))+hashlib.sha256(payload).digest()+payload
    if stream.tell()+len(raw)>max_total:raise OverflowError('whole journal cap')
    stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return len(raw),hashlib.sha256(plain).hexdigest()

def frames(raw):
    if raw[:len(MAGIC)]!=MAGIC:raise ValueError('event journal magic')
    pos=len(MAGIC)
    while pos<len(raw):
        h=raw[pos:pos+40]
        if len(h)!=40:raise ValueError('complete frame header')
        size=struct.unpack('>Q',h[:8])[0]
        if size>MAX_RECORD:raise ValueError('frame size cap')
        payload=raw[pos+40:pos+40+size]
        if len(payload)!=size or hashlib.sha256(payload).digest()!=h[8:]:raise ValueError('frame complete SHA')
        d=zlib.decompressobj();plain=d.decompress(payload,MAX_RECORD+1)
        if len(plain)>MAX_RECORD or not d.eof or d.unused_data or d.unconsumed_tail:raise ValueError('bounded complete decompression')
        record=json.loads(plain)
        if json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False).encode()!=plain:raise ValueError('canonical frame JSON')
        yield record
        pos+=40+size
    if pos!=len(raw):raise ValueError('complete frame tail')
