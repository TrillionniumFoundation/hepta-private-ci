"""Create-only reviewed-byte transport; never imports a study module."""
from pathlib import Path
import base64,hashlib,json,os,resource,sys,time

DEST=Path('/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1')


def main():
    wall=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    raw=sys.stdin.buffer.read((1<<20)+1)
    if len(raw)>1<<20:raise ValueError('bounded source transport input')
    request=json.loads(raw)
    if request['destination']!=str(DEST) or request['operation']!='create-only-reviewed-source-no-science':
        raise ValueError('fixed source staging identity')
    files=request['files']
    if type(files) is not list or len(files)!=20:raise ValueError('exact source and original receipt count')
    decoded={}
    for row in files:
        name=row['name']
        if type(name) is not str or '/' in name or name in ('','.','..') or name in decoded:
            raise ValueError('safe unique stage filename')
        data=base64.b64decode(row['base64'],validate=True)
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError('transport full byte identity')
        decoded[name]=data
    protocol=json.loads(decoded['PROTOCOL_FROZEN.json'])
    if protocol['status']!='FROZEN_REVIEWED_ONCE' or protocol['remote_root']!=str(DEST) or \
       hashlib.sha256(decoded['PROTOCOL_FROZEN.json']).hexdigest()!=request['protocol_sha256']:
        raise ValueError('reviewed scientific protocol bytes')
    required=set(protocol['sources'])|set(protocol['transport_only_attachments'])|{'PROTOCOL_FROZEN.json'}
    if set(decoded)!=required:raise ValueError('no extra staged source or receipt')
    for name,ref in (protocol['sources']|protocol['transport_only_attachments']).items():
        data=decoded[name]
        if len(data)!=ref['bytes'] or hashlib.sha256(data).hexdigest()!=ref['sha256']:
            raise ValueError('original reviewed source/attachment pin')
    if sum(map(len,decoded.values()))>256<<10:raise ValueError('total staged source-byte cap')
    DEST.mkdir(mode=0o700,exist_ok=False)
    rows=[]
    for name,data in decoded.items():
        path=DEST/name
        with path.open('xb') as handle:
            handle.write(data);handle.flush();os.fsync(handle.fileno())
        if path.read_bytes()!=data:raise ValueError('complete stage readback')
        rows.append(dict(name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    receipt=dict(destination=str(DEST),complete=True,source_files=len(rows),files=rows,
        scientific_modules_imported=False,synthetic_qualification_executed=False,
        actual_candidates_or_distributions_executed=False,CPU=time.process_time(),wall=time.monotonic()-wall)
    data=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (DEST/'SOURCE_STAGE_RECEIPT.json').open('xb') as handle:
        handle.write(data);handle.flush();os.fsync(handle.fileno())
    print(data.decode(),end='',flush=True)


if __name__=='__main__':main()
