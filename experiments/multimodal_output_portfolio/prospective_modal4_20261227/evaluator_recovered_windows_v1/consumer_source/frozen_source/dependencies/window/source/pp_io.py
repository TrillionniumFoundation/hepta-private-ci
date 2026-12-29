"""Bounded create-only control and archive IO; no dataset/model operation."""
from pathlib import Path
import hashlib
import json
import os
import stat
import zipfile


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,
        allow_nan=False)+'\n').encode('ascii')


def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out: raise ValueError('Duplicate JSON key')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def safe(path):
    p=Path(path)
    if not p.is_absolute() or any(q.is_symlink() for q in (p,*p.parents)):
        raise ValueError('Exact absolute nonsymlink path')
    return p


def relative(root,name):
    if (type(name) is not str or name.startswith('/') or '\\' in name
            or any(x in ('','.','..') for x in name.split('/'))):
        raise ValueError('Canonical relative member')
    return safe(Path(root)/name)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(path,cap,expected=None):
    p=safe(path);fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError('Bounded single-link original')
        chunks=[];n=0
        while n<a.st_size:
            part=os.read(fd,min(1<<20,a.st_size-n))
            if not part:raise OSError('Unexpected complete-file EOF')
            chunks.append(part);n+=len(part)
        b=os.fstat(fd)
        keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink')
        if any(getattr(a,k)!=getattr(b,k) for k in keys) or os.read(fd,1):
            raise ValueError('Original changed during full read')
        raw=b''.join(chunks)
        if expected is not None and pin(raw)!={k:expected[k] for k in ('bytes','sha256')}:
            raise ValueError('Complete bytes/SHA mismatch')
        return raw
    finally:os.close(fd)


def external(record,cap):
    if type(record) is not dict or set(record)!={'path','bytes','sha256'}:
        raise ValueError('Exact external descriptor')
    return read(record['path'],cap,record)


def write(path,raw):
    if type(raw) is not bytes:raise TypeError('Original complete bytes')
    p=safe(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if not 0<n<=len(view):raise OSError('Nonprogressing create-only write')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(p,len(raw))!=raw:raise OSError('Full destination readback')
    return {'path':str(p),**pin(raw)}


def save(path,value):return write(path,canonical(value))


def file_pin(path,cap):
    p=safe(path);h=hashlib.sha256();n=0
    with p.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError('Bounded archive/member')
        for block in iter(lambda:f.read(1<<20),b''):n+=len(block);h.update(block)
        b=os.fstat(f.fileno())
    keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink')
    if any(getattr(a,k)!=getattr(b,k) for k in keys) or n!=a.st_size:
        raise ValueError('File changed during complete hash')
    return {'bytes':n,'sha256':h.hexdigest()}


def source(root,expected_sha):
    p=safe(root);raw=read(p/'SOURCE_MANIFEST.json',1<<20)
    if pin(raw)['sha256']!=expected_sha:raise ValueError('Frozen source manifest')
    value=parse(raw);files=value['files']
    if type(files) is not dict or not 1<=len(files)<=256:raise ValueError('Finite source closure')
    for name,item in files.items():
        if file_pin(relative(p,name),4<<20)!=item:raise ValueError('Source member differs: '+name)
    return files


def verify_archive(path,expected,members,*,cap):
    if file_pin(path,cap)!=expected:raise ValueError('Whole archive SHA')
    if type(members) is not dict or not 1<=len(members)<=50000:
        raise ValueError('Bounded complete archive inventory')
    total=0
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)!=len(members) or len({i.filename for i in infos})!=len(infos):
            raise ValueError('Archive count and unique member names')
        if {i.filename for i in infos}!=set(members):raise ValueError('Whole member set')
        for i in infos:
            relative(Path(path).parent,i.filename)
            if i.is_dir() or i.flag_bits&1 or i.file_size>cap:raise ValueError('Regular bounded ZIP member')
            h=hashlib.sha256();n=0
            with z.open(i) as stream:
                while True:
                    chunk=stream.read(1<<20)
                    if not chunk:break
                    n+=len(chunk);total+=len(chunk);h.update(chunk)
                    if n>i.file_size or total>cap:raise ValueError('Archive expansion cap')
            if {'bytes':n,'sha256':h.hexdigest()}!=members[i.filename]:
                raise ValueError('ZIP complete member SHA/EOF/CRC: '+i.filename)
    return {'all_member_SHA_CRC_EOF':True,'members':len(members),'uncompressed_bytes':total}


def verify_expanded(root,members,*,cap):
    """Bind every later expanded-file read to the admitted complete ZIP."""
    total=0
    for name,item in members.items():
        total+=item['bytes']
        if total>cap or file_pin(relative(root,name),cap)!=item:
            raise ValueError('Expanded original differs from complete archive: '+name)
    return {'expanded_members':len(members),'expanded_bytes':total,'all_original_SHA_checked':True}


def preserve(root,path,*,cap):
    """Returns failures as data; every caller MUST test preservation_passed."""
    root=safe(root);path=safe(path);members={};total=0
    result={'schema':'ndu.prospective-window.archive.v2','preservation_passed':False,
        'full_member_sha_and_eof_crc_checked':False,'archive_record':None,'members':members,'errors':[]}
    try:
        for p in sorted(root.rglob('*')):
            if p.is_symlink():raise ValueError('No archive symlink')
            if p.is_dir():continue
            item=file_pin(p,cap);total+=item['bytes'];members[p.relative_to(root).as_posix()]=item
            if len(members)>50000 or total>cap:raise ValueError('Complete archive inventory cap')
        with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for name in members:z.write(relative(root,name),name)
        fd=os.open(path,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
        rec=file_pin(path,cap);result['archive_record']=rec
        result['verification']=verify_archive(path,rec,members,cap=cap)
        result['full_member_sha_and_eof_crc_checked']=True;result['preservation_passed']=True
    except BaseException as exc:
        result['errors'].append({'type':type(exc).__name__,'message':str(exc)})
    return result


def require_archive(value):
    if (type(value) is not dict or value.get('preservation_passed') is not True
            or value.get('full_member_sha_and_eof_crc_checked') is not True
            or value.get('errors')!=[] or type(value.get('archive_record')) is not dict):
        raise ValueError('Complete archive preservation is a required success gate')
    return value


def tool(raw):
    value=parse(raw)
    if type(value) is not dict:raise ValueError('Original normal object')
    if 'content' in value:
        if value.get('isError'):raise ValueError('Normal tool error')
        structured=value.get('structuredContent')
        if structured is not None:value=structured
        else:
            texts=[x['text'] for x in value['content'] if x.get('type')=='text']
            if len(texts)!=1:raise ValueError('One original tool JSON text')
            value=parse(texts[0])
    return value


def normal(records,*,expected_job,expected_key):
    if set(records)!={'request','start','status','logs'}:raise ValueError('Four normal originals')
    raw={k:external(v,16<<20) for k,v in records.items()}
    request=parse(raw['request']);start,status,logs=(tool(raw[k]) for k in ('start','status','logs'))
    if (request['idempotency_key']!=expected_key or start['job']['id']!=expected_job
            or status['job_id']!=expected_job or logs['job_id']!=expected_job
            or start['launch']['ok'] is not True or status['state']!='succeeded' or status['exit_code']!=0
            or any(status[k] is not True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
            or any(status[k] is not False for k in ('automatic_retry','timed_out','cancelled'))):
        raise ValueError('Actual complete normal exit0, no summary-bit substitute')
    for k in ('args','cwd','executable','host','idempotency_key'):
        if start['job'][k]!=request[k]:raise ValueError('Actual request/start mismatch '+k)
    for name in ('stdout','stderr'):
        item=logs[name];data=bytes.fromhex(item['bytes_hex'])
        if (item['offset']!=0 or item['next_offset']!=item['size'] or item['size']!=len(data)
                or item['eof'] is not True or item['text'].encode('utf8')!=data
                or status['log_bytes'][name]!={'seen':len(data),'stored':len(data)}
                or status['log_errors'][name] is not None or status['log_synced'][name] is not True
                or status['log_truncated'][name] is not False):
            raise ValueError('Complete durable normal streams')
    return {'request':request,'job_id':expected_job,'originals':{k:pin(v) for k,v in raw.items()}}
