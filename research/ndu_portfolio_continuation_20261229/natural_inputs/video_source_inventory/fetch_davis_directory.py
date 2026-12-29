"""Read only the pinned official image archive central directory, never media."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import signal
import struct
import time
import urllib.request

URL='https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip'
ETAG='"74b4f757-585a1da143ce4"'
TOTAL, OFFSET, SIZE, MEMBERS=1958016855,1956452716,1564117,14038
OUT=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/davis-data-zip-directory-20261229-v1')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def timeout(signum,frame):
    raise TimeoutError('absolute120secondcentraldirectorybudget')


def parse(raw):
    rows=[];offset=0
    while offset<len(raw):
        if len(rows)>=MEMBERS or offset+46>len(raw):
            raise ValueError('unexpected central-directory extent')
        fields=struct.unpack_from('<4s6H3I5H2I',raw,offset)
        signature,version,needed,flags,method,mtime,mdate,crc,csize,usize,nlen,elen,clen,disk,internal,external,local=fields
        if signature!=b'PK\x01\x02' or disk!=0 or flags&1 or nlen>4096:
            raise ValueError('unsupported central-directory record')
        end=offset+46+nlen+elen+clen
        if end>len(raw):
            raise ValueError('truncated central-directory record')
        name=raw[offset+46:offset+46+nlen].decode('utf-8' if flags&2048 else 'cp437')
        path=Path(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or (external>>16)&61440==40960:
            raise ValueError('unsafe archive path or symlink')
        if local>=OFFSET or csize>TOTAL or usize>64*1024*1024:
            raise ValueError('member metadata exceeds bounded source contract')
        rows.append(dict(name=name,compressed_bytes=csize,uncompressed_bytes=usize,crc32=crc,
            compression_method=method,flags=flags,local_header_offset=local,central_extra_bytes=elen))
        offset=end
    if len(rows)!=MEMBERS or len({row['name'] for row in rows})!=MEMBERS:
        raise ValueError('unexpected member count or duplicate names')
    return rows


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();partial=OUT/'central_directory.partial'
    report=dict(schema='hepta.davis-data-central-directory.v1',url=URL,expected_etag=ETAG,
        object_bytes=TOTAL,requested_range=[OFFSET,OFFSET+SIZE-1],exact_network_byte_cap=SIZE,
        absolute_seconds=120,source_sha256=sha(Path(__file__).read_bytes()),directory_complete=False,
        full_archive_downloaded=False,media_members_fetched=False,model_execution=False)
    signal.signal(signal.SIGALRM,timeout);signal.alarm(120)
    try:
        request=urllib.request.Request(URL,headers={'Range':f'bytes={OFFSET}-{OFFSET+SIZE-1}','If-Range':ETAG,'Accept-Encoding':'identity'})
        with urllib.request.urlopen(request,timeout=20) as response:
            report.update(http_status=response.status,content_range=response.headers.get('Content-Range'),
                actual_etag=response.headers.get('ETag'))
            if response.status!=206 or report['content_range']!=f'bytes {OFFSET}-{OFFSET+SIZE-1}/{TOTAL}' or report['actual_etag']!=ETAG:
                raise ValueError('version or exact byte-range mismatch; no response body consumed')
            count=0
            with partial.open('xb') as output:
                while count<SIZE:
                    chunk=response.read1(min(65536,SIZE-count))
                    if not chunk:break
                    output.write(chunk);count+=len(chunk)
            if count!=SIZE:
                raise EOFError('incomplete requested central-directory range')
        raw=partial.read_bytes();rows=parse(raw)
        directory=OUT/'CENTRAL_DIRECTORY.bin';partial.rename(directory)
        inventory=OUT/'MEMBER_INVENTORY.json';inventory.write_bytes(canonical(rows))
        captures=defaultdict(list)
        for row in rows:
            if '/JPEGImages/480p/' in row['name'] and row['name'].endswith('.jpg'):
                captures[Path(row['name']).parent.name].append(row)
        summaries={}
        for name,items in sorted(captures.items()):
            items.sort(key=lambda row:row['name'])
            ids=[int(Path(row['name']).stem) for row in items]
            summaries[name]=dict(frames=len(items),first=items[0]['name'],last=items[-1]['name'],
                contiguous_from_zero=ids==list(range(len(ids))),first_24_compressed_bytes=sum(row['compressed_bytes'] for row in items[:24]))
        report.update(directory_complete=True,directory_sha256=sha(raw),inventory_sha256=sha(inventory.read_bytes()),
            inventory_private_path=str(inventory),members=len(rows),image_480p_captures=summaries,
            extensions=dict(Counter(Path(row['name']).suffix.lower() for row in rows if not row['name'].endswith('/'))),
            source_text_candidates=[row for row in rows if any(word in row['name'].lower() for word in ('license','readme','imagesets')) and not row['name'].endswith('/')])
    except Exception as error:
        report['error']=type(error).__name__+': '+str(error)
    finally:
        signal.alarm(0)
    retained=OUT/'CENTRAL_DIRECTORY.bin' if report['directory_complete'] else partial
    report.update(retained_bytes=retained.stat().st_size if retained.exists() else 0,
        retained_sha256=sha(retained.read_bytes()) if retained.exists() else None,elapsed_seconds=time.monotonic()-started)
    receipt=OUT/'DIRECTORY_RECEIPT.json';receipt.write_bytes(canonical(report))
    print(json.dumps(dict(path=str(receipt),sha256=sha(receipt.read_bytes()),report=report)),flush=True)


if __name__=='__main__':
    main()
