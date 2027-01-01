"""Bounded pinned reads; the controller owns phase-specific path admission."""
from pathlib import Path
import hashlib,json,math,os,re,stat,zlib
from filter_rule import need

FILE_CAP=4<<20
EXPANDED_CAP=16<<20


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def identity(ref):
    need(type(ref) is dict and type(ref['bytes']) is int and 0<=ref['bytes']<=FILE_CAP and
         type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}',ref['sha256']), 'fixed bounded identity')
    return {key:ref[key] for key in ('bytes','sha256')}


def unique(raw):
    need(type(raw) is bytes and len(raw)<=EXPANDED_CAP,'bounded JSON')
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'duplicate JSON key');result[key]=value
        return result
    def integer(text):
        need(len(text.lstrip('-'))<=4933,'bounded JSON integer');return int(text)
    def floating(text):
        value=float(text);need(math.isfinite(value),'finite JSON float');return value
    return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,
        parse_constant=lambda _:need(False,'nonfinite JSON constant'))


def read(ref,allowed,log,budget):
    expected=identity(ref);path=Path(ref['path'])
    need(path.is_absolute() and '..' not in path.parts and str(path) in allowed,'explicit admitted input')
    for part in (path,*path.parents):need(not part.is_symlink(),'no source symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
             before.st_size==expected['bytes'],'regular exact input extent')
        chunks=[];left=before.st_size
        while left:
            budget();chunk=os.read(fd,min(left,65536))
            need(bool(chunk),'complete descriptor read');chunks.append(chunk);left-=len(chunk)
        after=os.fstat(fd);keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        need(tuple(getattr(before,k) for k in keys)==tuple(getattr(after,k) for k in keys),'stable descriptor')
    finally:os.close(fd)
    raw=b''.join(chunks);need(pin(raw)==expected,'complete input bytes and SHA')
    need(len(log)<4096,'bounded read accounting')
    log.append(dict(path=str(path),**expected));return raw


def expanded(raw,counts):
    decoder=zlib.decompressobj(16+zlib.MAX_WBITS)
    body=decoder.decompress(raw,EXPANDED_CAP+1)
    need(len(body)<=EXPANDED_CAP and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail,'single bounded gzip member')
    counts['expanded_bytes']+=len(body)
    need(counts['expanded_bytes']<=256<<20,'fixed total expanded byte cap')
    return body


def manifest(rows):
    need(type(rows) is list and len(rows)<=2048,'bounded original manifest')
    result={}
    for row in rows:
        name=row['name']
        need(type(name) is str and not name.startswith('/') and '..' not in Path(name).parts and
             name not in result,'unique relative output path')
        result[name]=identity(row)
    return result


def unwrap(value):
    if value.get('structuredContent') is not None:return value['structuredContent']
    texts=[row['text'] for row in value['content'] if row['type']=='text']
    need(len(texts)==1,'single original tool text');return unique(texts[0].encode())


def completed_h(meta,prefix,protocol_raw,event,job_id,digest,root):
    job=unwrap(meta[prefix+'_start'])['job'];state=unwrap(meta[prefix+'_status'])
    logs=unwrap(meta[prefix+'_log'])
    need(job['id']==job_id and job['idempotency_key']==event and job['request_digest']==digest and
         job['cwd']==root and job['args'][-1]==pin(protocol_raw)['sha256'],'original predecessor identity')
    need(state['job_id']==logs['job_id']==job_id and state['state']=='succeeded' and
         state['exit_code']==0 and state['output_durable'] is True and state['output_complete'] is True and
         state['terminal_publication_confirmed'] is True and not state['timed_out'] and not state['cancelled'],
         'original durable complete successful predecessor')
    for stream in ('stdout','stderr'):
        row=logs[stream]
        need(row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==
             state['log_bytes'][stream]['stored']==state['log_bytes'][stream]['seen'] and
             state['log_truncated'][stream] is False and state['log_synced'][stream] is True and
             state['log_errors'][stream] is None,'complete original stream')
        value=bytes.fromhex(row['bytes_hex'])
        need(value==row['text'].encode() and len(value)==row['size'],'exact original stream bytes')
    need(logs['stderr']['size']==0 and unique(logs['stdout']['text'].encode())['event']==event,
         'successful original event stdout')
