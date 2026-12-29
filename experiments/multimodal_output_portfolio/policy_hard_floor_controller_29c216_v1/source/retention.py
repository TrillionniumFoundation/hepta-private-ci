"""Bounded lossless request/return journal. ACK follows fsync and byte readback."""
from pathlib import Path
import hashlib
import os
import struct
import traceback
import contract as C
from records import encode, validate_encoded, json_bytes, make_dir, write_new

class Store:
    def __init__(self,root,budget):
        self.root=make_dir(root)
        self.path=self.root/'RETURNS.bin'
        self.fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)
        os.fsync(self.fd)
        from records import sync_dir
        sync_dir(self.root)
        self.budget=budget
        self.entries=[]
        self.counts={k:0 for k in C.CALL_CAPS}
        self.return_counts={k:0 for k in C.CALL_CAPS}
        self.open_calls={}
        self.failures=[]
        self.next_call=0
        self.bytes=0
        self.snapshots=0
        self.closed=False

    def append(self,event,label,value,*,call_id=None,references=()):
        if self.closed or len(self.entries)>=C.MAX_FRAMES:
            raise RuntimeError('Closed journal or fixed frame bound')
        for ref in references:
            i=ref['record_id']
            if (type(i) is not int or not 0<=i<len(self.entries) or ref.get('durable') is not True
                or ref['sha256']!=self.entries[i]['sha256'] or ref['bytes']!=self.entries[i]['bytes']):
                raise ValueError('Only already durable exact original references')
        encoded,raw=encode(value,self.entries)
        validate_encoded(encoded,raw,len(self.entries))
        header=[event,label,call_id,[r['record_id'] for r in references],encoded]
        hb=json_bytes(header)
        frame=struct.pack('<QQ',len(hb),len(raw))+hb+raw
        if event=='snapshot':
            if self.snapshots>=C.SNAPSHOT_CAP:
                raise RuntimeError('Fixed snapshot budget')
            cap=C.SNAPSHOT_BYTES
        elif event=='failed':
            cap=64*1024
        else:
            cap=C.CALL_CAPS[label][1 if event=='request' else 2]
        if len(frame)>cap or self.bytes+len(frame)>C.RECORDS_CAP:
            raise RuntimeError('Predeclared full original-frame byte bound')
        offset=self.bytes
        cursor=0
        while cursor<len(frame):
            n=os.write(self.fd,frame[cursor:])
            if n<=0:
                raise OSError('Short journal write')
            cursor+=n
        os.fsync(self.fd)
        if os.pread(self.fd,len(frame),offset)!=frame:
            raise OSError('Original frame durable readback differs')
        entry={'record_id':len(self.entries),'offset':offset,'bytes':len(frame),
               'sha256':hashlib.sha256(frame).hexdigest(),'event':event,
               'label':label,'call_id':call_id}
        self.entries.append(entry)
        self.bytes+=len(frame)
        if event=='snapshot':
            self.snapshots+=1
        return {'record_id':entry['record_id'],'bytes':entry['bytes'],
                'sha256':entry['sha256'],'durable':True}

    def snapshot(self,label,value,*,references=()):
        return self.append('snapshot',label,value,references=references)

    def call(self,label,request,fn,*,references=()):
        self.budget.guard_math()
        if label not in C.CALL_CAPS or self.counts[label]>=C.CALL_CAPS[label][0]:
            raise RuntimeError('Unregistered call or exhausted per-label budget')
        if self.next_call>=C.MAX_CALLS:
            raise RuntimeError('Total primitive call bound')
        cid=self.next_call
        req=self.append('request',label,request,call_id=cid,references=references)
        self.next_call+=1
        self.counts[label]+=1
        self.open_calls[cid]={'label':label,'request':req}
        try:
            self.budget.guard_math()
            result=fn()
        except BaseException as exc:
            failure={'type':type(exc).__name__,'message':str(exc),'repr':repr(exc),
                     'traceback':traceback.format_exc()}
            self.failures.append({'call_id':cid,'label':label,'exception':failure})
            try:
                self.append('failed',label,failure,call_id=cid,references=(req,))
                self.open_calls.pop(cid,None)
            except BaseException as retention_error:
                self.failures[-1]['exception_retention_error']={
                    'type':type(retention_error).__name__,'message':str(retention_error)}
            raise
        ret=self.append('return',label,result,call_id=cid,references=(req,))
        self.open_calls.pop(cid)
        self.return_counts[label]+=1
        self.budget.guard_math()
        return result,ret

    def close(self):
        if self.closed:
            raise RuntimeError('Journal can close only once')
        self.closed=True
        sync_error=None
        try:
            os.fsync(self.fd)
        except BaseException as exc:
            sync_error={'type':type(exc).__name__,'message':str(exc)}
        finally:
            os.close(self.fd)
        actual=self.path.stat().st_size
        index={'schema':'ndu.hard-floor.original-stream.v1',
               'entry_layout':'offset,bytes,sha256; original header and F64 payload',
               'entries':[[x['offset'],x['bytes'],x['sha256']] for x in self.entries],
               'calls':self.next_call,'request_counts':self.counts,'return_counts':self.return_counts,
               'snapshots':self.snapshots,'open_calls':self.open_calls,'failures':self.failures,
               'indexed_bytes':self.bytes,'actual_stream_bytes':actual,
               'unindexed_tail_bytes':actual-self.bytes,'close_sync_error':sync_error}
        data=json_bytes(index)
        if len(data)>C.INDEX_CAP:
            raise RuntimeError('Fixed index byte bound')
        pin=write_new(self.root/'INDEX.json',data)
        return {'index':pin,'calls':self.next_call,'frames':len(self.entries),
                'bytes':actual,'unindexed_tail_bytes':actual-self.bytes,
                'open_calls':len(self.open_calls),'failed_calls':len(self.failures),
                'close_sync_error':sync_error}
