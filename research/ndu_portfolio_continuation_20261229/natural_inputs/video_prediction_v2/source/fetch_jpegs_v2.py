"""Fetch only the 816 preselected fresh JPEG members, with an eight-worker hard budget."""
import hashlib
import json
import multiprocessing
from pathlib import Path
import struct
import time
import urllib.request
import zlib

ROOT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs')
PLAN = ROOT/'davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA = '7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
OUT = ROOT/'davis-video-v2-20261229-jpegs-v1'
URL = 'https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip'
ETAG = '"74b4f757-585a1da143ce4"'
OBJECT_BYTES, BYTE_CAP, SECONDS = 1958016855, 128*1024*1024, 600


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def fetch(row, deadline):
    capture, filename = Path(row['name']).parent.name,Path(row['name']).name
    folder = OUT/capture;folder.mkdir(parents=True,exist_ok=True)
    partial = folder/(filename+'.range.partial');path=folder/filename
    offset = row['local_header_offset']
    count = 30+len(row['name'].encode('ascii'))+64+row['compressed_bytes']
    report = dict(name=row['name'],requested_range=[offset,offset+count-1],requested_bytes=count,
        completed=False,received_bytes=0,overfetch_policy='at most 64 local-extra bytes; only selected member is decoded and retained as JPEG')
    started=time.monotonic()
    try:
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('overall source deadline')
        request=urllib.request.Request(URL,headers={'Range':f'bytes={offset}-{offset+count-1}','If-Range':ETAG,'Accept-Encoding':'identity'})
        with urllib.request.urlopen(request,timeout=min(20,remaining)) as response:
            report.update(status=response.status,etag=response.headers.get('ETag'),content_range=response.headers.get('Content-Range'))
            if response.status!=206 or report['etag']!=ETAG or report['content_range']!=f'bytes {offset}-{offset+count-1}/{OBJECT_BYTES}':
                raise ValueError('immutable object or exact byte-range mismatch; body not consumed')
            with partial.open('xb') as output:
                while report['received_bytes']<count:
                    if time.monotonic()>=deadline:raise TimeoutError('overall source deadline')
                    piece=response.read1(min(65536,count-report['received_bytes']))
                    if not piece:break
                    output.write(piece);report['received_bytes']+=len(piece)
        if report['received_bytes']!=count:raise EOFError('incomplete JPEG member range')
        blob=partial.read_bytes()
        signature,version,flags,method,mtime,mdate,crc,csize,usize,nlen,elen=struct.unpack_from('<4s5H3I2H',blob)
        if signature!=b'PK\x03\x04' or flags!=0 or method not in (0,8) or elen>64:
            raise ValueError('unsupported local-header contract')
        if (flags,method,crc,csize,usize)!=tuple(row[k] for k in ('flags','compression_method','crc32','compressed_bytes','uncompressed_bytes')):
            raise ValueError('local/central ZIP header mismatch')
        if blob[30:30+nlen].decode('ascii')!=row['name'] or nlen!=len(row['name'].encode('ascii')):
            raise ValueError('selected member name mismatch')
        end=30+nlen+elen+csize
        compressed=blob[30+nlen+elen:end]
        if method==8:
            decoder=zlib.decompressobj(-15);raw=decoder.decompress(compressed,usize+1)
            if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError('member inflate extent mismatch')
        else:raw=compressed
        if len(raw)!=usize or zlib.crc32(raw)&0xffffffff!=crc or not raw.startswith(b'\xff\xd8') or not raw.endswith(b'\xff\xd9'):
            raise ValueError('complete JPEG size/CRC/markers mismatch')
        path.write_bytes(raw)
        report.update(completed=True,jpeg_bytes=len(raw),jpeg_sha256=sha(raw),crc32_verified=True,
            local_extra_bytes=elen,range_bytes_after_member=len(blob)-end,path=str(path),pixels_decoded=False)
        partial.unlink()
    except Exception as error:
        report['error']=type(error).__name__+': '+str(error)
    if partial.exists():
        report.update(retained_partial_bytes=partial.stat().st_size,retained_partial_sha256=sha(partial.read_bytes()))
    report['elapsed_seconds']=time.monotonic()-started
    (folder/(filename+'.receipt.json')).write_bytes(canonical(report))


def worker(rows, deadline):
    for row in rows:
        if time.monotonic()>=deadline:break
        fetch(row,deadline)


def main():
    started=time.monotonic();raw=PLAN.read_bytes();assert sha(raw)==PLAN_SHA
    plan=json.loads(raw);assert plan['total_selected_jpegs']==816 and plan['total_compressed_member_bytes']==104913955
    rows=[row for capture in plan['captures'].values() for row in capture['frames']]
    assert len({row['name'] for row in rows})==816
    requested=sum(30+len(row['name'].encode('ascii'))+64+row['compressed_bytes'] for row in rows)
    assert requested<=BYTE_CAP and all('/JPEGImages/480p/' in r['name'] and r['name'].endswith('.jpg') for r in rows)
    OUT.mkdir(parents=True,exist_ok=False)
    deadline=started+SECONDS;context=multiprocessing.get_context('fork')
    workers=[context.Process(target=worker,args=(rows[index::8],deadline)) for index in range(8)]
    for process in workers:process.start()
    while any(p.is_alive() for p in workers) and time.monotonic()<deadline:
        for process in workers:process.join(timeout=min(.25,max(0,deadline-time.monotonic())))
    for process in workers:
        if process.is_alive():process.terminate()
    for process in workers:process.join(timeout=2)
    results={};missing=[]
    for row in rows:
        p=OUT/Path(row['name']).parent.name/(Path(row['name']).name+'.receipt.json')
        if p.exists():results[row['name']]=json.loads(p.read_bytes())
        else:missing.append(row['name'])
    success=sum(item['completed'] for item in results.values())
    report=dict(schema='hepta.davis-selected-jpeg-source-fetch.v2',plan_sha256=PLAN_SHA,
        source_sha256=sha(Path(__file__).read_bytes()),url=URL,etag=ETAG,object_bytes=OBJECT_BYTES,
        byte_cap=BYTE_CAP,seconds_cap=SECONDS,workers=8,requested_bytes_if_all_complete=requested,
        successful_complete_jpegs=success,completed=success==816,missing_receipts=missing,
        results=results,worker_exit_codes=[p.exitcode for p in workers],
        elapsed_seconds=time.monotonic()-started,full_archive_downloaded=False,audio_requested=False,
        any_training=False,pixels_decoded=False,partial_files_preserved=True)
    path=OUT/'FETCH_RECEIPT.json';path.write_bytes(canonical(report))
    print(json.dumps(dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path.read_bytes()),
        completed=report['completed'],successful_complete_jpegs=success,missing_receipts=len(missing),
        requested_bytes=requested,elapsed_seconds=report['elapsed_seconds'],worker_exit_codes=report['worker_exit_codes'],
        failure_examples={n:v.get('error') for n,v in results.items() if not v['completed']})),flush=True)

    return report['completed']


if __name__=='__main__':
    raise SystemExit(0 if main() else 1)
