"""Create-only complete-call originals, explicit row-level durability and readback."""
from pathlib import Path
import hashlib
import json
import os
import traceback
import zipfile
import profile as P
from words import canonical_json

def digest(data):
    return hashlib.sha256(data).hexdigest()

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def mkdir(path):
    path=Path(path)
    path.mkdir()
    sync_dir(path);sync_dir(path.parent)

def encoded(value):
    return (json.dumps(canonical_json(value),ensure_ascii=False,sort_keys=True,
                       separators=(',',':'),allow_nan=False)+'\n').encode()

def write(path,data):
    path=Path(path)
    if type(data) is not bytes:
        raise TypeError('Complete bytes required')
    with path.open('xb') as f:
        if f.write(data)!=len(data):
            raise OSError('Short original write')
        f.flush();os.fsync(f.fileno())
    sync_dir(path.parent)
    if path.read_bytes()!=data:
        raise OSError('Complete original readback mismatch')
    return {'path':str(path),'bytes':len(data),'sha256':digest(data)}

class Store:
    def __init__(self,root):
        self.root=Path(root)
        mkdir(self.root/'records')
        mkdir(self.root/'original_frames')
        mkdir(self.root/'original_index')
        mkdir(self.root/'original_small')
        self.entries=[];self.files=[];self.total=0;self.record_bytes=0
        self.calls=0;self.pending={};self.failures=[];self.closed=False

    @staticmethod
    def encode(value):
        return encoded(value)

    def file(self,name,data):
        if self.closed or type(name) is not str or Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('New bounded relative original required')
        if self.total+len(data)>P.EVIDENCE_CAP:
            raise ValueError('Complete evidence byte cap exhausted')
        if not name.startswith('records/') and len(data)>P.SMALL_CAP:
            raise ValueError('Fixed non-record original byte cap')
        path=self.root/name
        if not path.parent.is_dir():
            raise ValueError('Directory must be created and synced explicitly')
        pin=write(path,data)
        item={'name':name,'bytes':pin['bytes'],'sha256':pin['sha256']}
        self.files.append(item);self.total+=len(data)
        return item

    def _record(self,event,label,cid,value,cap):
        if self.closed or len(self.entries)>=P.MAX_RECORDS:
            raise ValueError('Closed/limited original journal')
        body={'event':event,'label':label,'call_id':cid,'value':value}
        data=encoded(body)
        if len(data)>cap or self.record_bytes+len(data)>P.RECORDS_CAP:
            raise ValueError('Fixed complete-call/record byte cap exhausted')
        name='records/%03d.%s.json'%(len(self.entries),event)
        pin=self.file(name,data)
        entry=dict(pin,event=event,label=label,call_id=cid)
        self.entries.append(entry);self.record_bytes+=len(data)
        return entry

    def call(self,label,request,fn,*,cap,trace=None):
        cid=self.calls;self.calls+=1
        req=self._record('request',label,cid,request,16*1024)
        self.pending[cid]=req
        try:
            value=fn()
        except BaseException as exc:
            failure={'exception':type(exc).__name__,'message':str(exc),
                     'traceback':traceback.format_exc(),
                     'completed_internal_originals_and_pending':trace.saved() if trace else None}
            # Best effort under the same active deadline. Hard shutdown does not
            # claim this write completed; the earlier request remains durable.
            try:
                ref=self._record('failed',label,cid,failure,max(cap,3*1024**2))
                self.pending.pop(cid);self.failures.append(ref)
            except BaseException:
                pass
            raise
        complete={'return':value,'internal_originals':trace.saved() if trace else None}
        try:
            ref=self._record('return',label,cid,complete,cap)
        except BaseException as exc:
            failure={'exception':type(exc).__name__,'message':str(exc),
                     'complete_computed_return_not_acknowledged':complete}
            try:
                failed=self._record('failed',label,cid,failure,max(cap,3*1024**2))
                self.pending.pop(cid);self.failures.append(failed)
            except BaseException:
                pass
            raise
        self.pending.pop(cid)
        return value,ref

    def close(self):
        if self.closed:
            raise RuntimeError('One final journal close only')
        data={'schema':'ndu.portable-strict-values.originals.v1',
              'durability_unit':'complete call, including all bounded internal primitive originals',
              'entries':self.entries,'files':self.files,'calls':self.calls,
              'pending':self.pending,'failures':self.failures,
              'record_bytes':self.record_bytes,'tracked_file_bytes':self.total}
        pin=write(self.root/'INDEX.json',encoded(data))
        self.closed=True
        return pin

def readback(root):
    root=Path(root)
    index=json.loads((root/'INDEX.json').read_bytes())
    seen=set();total=0
    for item in index['files']:
        name=item['name']
        if name in seen or Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe or repeated complete original')
        seen.add(name)
        data=(root/name).read_bytes();total+=len(data)
        if len(data)!=item['bytes'] or digest(data)!=item['sha256']:
            raise ValueError('Complete original identity mismatch')
    pending={};returns=0;failures=0
    for entry in index['entries']:
        obj=json.loads((root/entry['name']).read_bytes())
        for key in ('event','label','call_id'):
            if obj[key]!=entry[key]:
                raise ValueError('Original event/index mismatch')
        cid=obj['call_id']
        if obj['event']=='request':
            if cid in pending:
                raise ValueError('Duplicate request')
            pending[cid]=obj['label']
        elif obj['event'] in ('return','failed'):
            if pending.pop(cid,None)!=obj['label']:
                raise ValueError('Unmatched complete return')
            returns+=obj['event']=='return';failures+=obj['event']=='failed'
        else:
            raise ValueError('Unknown journal event')
    if sorted(pending)!=sorted(int(x) for x in index['pending']) or total!=index['tracked_file_bytes']:
        raise ValueError('Complete prefix/index mismatch')
    return {'schema':'ndu.portable-strict-values.readback.v1','files':len(seen),
            'records':len(index['entries']),'calls':index['calls'],'returns':returns,
            'failed_returns':failures,'open_calls':len(pending),'bytes':total,
            'all_file_bytes_read_back':True,'all_calls_closed':not pending,
            'passed':not pending and not failures}

def archive(root,guard):
    root=Path(root)
    names=sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())
    if len(names)>1500:
        raise ValueError('Fixed archive member count cap')
    uncompressed=sum((root/n).stat().st_size for n in names)
    if uncompressed>P.EVIDENCE_CAP:
        raise ValueError('Evidence total cap before archive')
    target=root/'ORIGINALS.zip'
    guard('archive-create')
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in names:
            guard('archive-member')
            z.write(root/name,name)
            if z.fp.tell()>P.ARCHIVE_CAP:
                raise ValueError('Fixed archive cap')
    with target.open('rb') as f:
        os.fsync(f.fileno())
    sync_dir(root)
    if target.stat().st_size>P.ARCHIVE_CAP:
        raise ValueError('Complete archive cap')
    items=[]
    guard('archive-complete-readback')
    with zipfile.ZipFile(target) as z:
        if z.namelist()!=names:
            raise ValueError('Complete archive inventory')
        for name in names:
            guard('archive-readback-member')
            h=hashlib.sha256();n=0
            with z.open(name) as f:
                while True:
                    block=f.read(1024**2)
                    if not block:
                        break
                    h.update(block);n+=len(block)
            original=root/name;oh=hashlib.sha256()
            with original.open('rb') as f:
                while True:
                    block=f.read(1024**2)
                    if not block:
                        break
                    oh.update(block)
            if n!=original.stat().st_size or h.digest()!=oh.digest():
                raise ValueError('Full ZIP member SHA/EOF/CRC/original mismatch')
            items.append({'name':name,'bytes':n,'sha256':h.hexdigest()})
    h=hashlib.sha256()
    with target.open('rb') as f:
        while True:
            guard('archive-whole-hash')
            block=f.read(1024**2)
            if not block:
                break
            h.update(block)
    return {'path':str(target),'bytes':target.stat().st_size,'sha256':h.hexdigest(),
            'uncompressed_bytes':uncompressed,'members':items,
            'full_member_sha_and_eof_crc_checked':True,'preservation_passed':True}
