"""SOURCE_ONLY bounded original proof bytes; no numerical reconstruction."""
from pathlib import Path
import hashlib
import json
import os
import struct

LIMITS={
 'PRIME_REMAINDERS.u16le':508,
 'INPUT_MODP.u16le':774144,
 'L_RECT.u16le':774144,
 'U_RECT.u16le':774144,
 'ROW_PERMUTATION.u32le':3072,
 'SELECTED_SOURCE_MODP.u16le':508032,
 'PLU_PRODUCT_EXACT.u64le':2032128,
 'PLU_REDUCED.u16le':508032,
}
TRACE_CAP=32256


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def write_once(path,raw):
    with Path(path).open('xb',buffering=0) as f:
        os.fchmod(f.fileno(),0o600)
        at=0
        while at<len(raw):
            n=f.write(raw[at:])
            if not n: raise OSError('short create-only write')
            at+=n
        os.fsync(f.fileno())
    if Path(path).read_bytes()!=raw: raise OSError('original readback')


class Evidence:
    def __init__(self,root):
        self.root=Path(root)
        self.objects=[]
        self.names=set()
        self.poison=None
        self.pending=None
        self.pivots_returned=0
        self.trace_bytes=0
        self.trace_objects=[]
        self.trace=(self.root/'PIVOT_TRACE.bin').open('xb',buffering=0)
        os.fchmod(self.trace.fileno(),0o600)
        self.closed=False

    def object(self,name,raw):
        if self.closed or self.poison or name in self.names or name not in LIMITS:
            raise OSError('closed/poisoned/duplicate/unknown original object')
        if len(raw)!=LIMITS[name]: raise ValueError('fixed proof object size:'+name)
        self.names.add(name)
        try:
            write_once(self.root/name,raw)
        except BaseException as exc:
            self.poison={'name':name,'error':type(exc).__name__,'complete':False}
            raise
        self.objects.append({'name':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})

    def pivot(self,j,position,original_row,value,inverse,status):
        fields=(j,position,original_row,value,inverse)
        if self.closed or self.poison: raise OSError('closed/poisoned pivot stream')
        if not 0<=j<504 or not j<=position<768 or not 0<=original_row<768 or not 0<value<65521 or not 0<inverse<65521:
            raise ValueError('pivot scalar layout')
        if status==1:
            if self.pending is not None or j!=self.pivots_returned:
                raise ValueError('new pivot intent order')
        elif status==2:
            if self.pending!=fields: raise ValueError('pivot return does not match actual intent')
        else:
            raise ValueError('pivot status')
        raw=struct.pack('<8I',*fields,status,767-j,504-j)
        old=self.trace_bytes
        if old+len(raw)>TRACE_CAP: raise ValueError('fixed pivot trace cap')
        try:
            at=0
            while at<len(raw):
                n=self.trace.write(raw[at:])
                if not n: raise OSError('partial pivot frame')
                at+=n;self.trace_bytes+=n
            os.fsync(self.trace.fileno())
        except BaseException as exc:
            self.poison={'name':'PIVOT_TRACE.bin','offset':old,'written_prefix_bytes':self.trace_bytes-old,
                         'error':type(exc).__name__,'complete':False}
            raise
        self.trace_objects.append({'offset':old,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        if status==1:
            self.pending=fields
        else:
            self.pending=None;self.pivots_returned+=1

    def finish(self):
        close_errors=[]
        try:
            self.trace.close()
        except BaseException as exc:
            close_errors.append(type(exc).__name__)
        self.closed=True
        raw=(self.root/'PIVOT_TRACE.bin').read_bytes()
        if len(raw)!=self.trace_bytes: raise OSError('actual trace size')
        for o in self.trace_objects:
            part=raw[o['offset']:o['offset']+o['bytes']]
            if len(part)!=o['bytes'] or hashlib.sha256(part).hexdigest()!=o['sha256']:
                raise OSError('indexed pivot full byte readback')
        for o in self.objects:
            body=(self.root/o['name']).read_bytes()
            if len(body)!=o['bytes'] or hashlib.sha256(body).hexdigest()!=o['sha256']:
                raise OSError('proof object full byte readback')
        index={'schema':'pocket4.modular.proof-index.v1','objects':self.objects,
               'trace':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'objects':self.trace_objects},
               'pivot_pending':self.pending,'pivots_returned':self.pivots_returned,
               'poison':self.poison,'close_errors':close_errors,'only_indexed_records_are_complete':True}
        encoded=json_bytes(index)
        if len(encoded)>262144: raise OSError('proof index cap')
        write_once(self.root/'EVIDENCE_INDEX.json',encoded)
        if self.poison or close_errors: raise OSError('incomplete retained proof stream')
        return index
