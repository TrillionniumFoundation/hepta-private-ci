"""Resolve a frozen image-level split, verify archive CRC and store patch features only."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import zipfile
import zlib

import numpy as np
from PIL import Image

ROOT=Path(__file__).parent
ORIGIN='https://s3.amazonaws.com/images.cocodataset.org'
ARCHIVE=ORIGIN+'/annotations/annotations_trainval2017.zip'
LENGTH=252907541
MEMBER='annotations/captions_val2017.json'


def fetch(url,start=None,end=None):
    headers={'User-Agent':'HCSN-research/1.0'}
    if start is not None:headers['Range']=f'bytes={start}-{end}'
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=25) as res:
                if start is not None and (res.status!=206 or not res.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/')):raise ValueError('no exact HTTP range')
                return res.read()
        except (TimeoutError,urllib.error.URLError):
            if i==2:raise
            time.sleep(1+i)


def annotations():
    # Verify central directory metadata, local header, uncompressed size, CRC, and keep SHA.
    tail=fetch(ARCHIVE,LENGTH-1024,LENGTH-1);at=tail.rfind(b'PK\x05\x06');entries,cdsize,cdoff=struct.unpack_from('<HII',tail,at+10)
    cd=fetch(ARCHIVE,cdoff,cdoff+cdsize-1);pos=0
    for _ in range(entries):
        if cd[pos:pos+4]!=b'PK\x01\x02':raise ValueError('invalid zip directory')
        crc,packed,unpacked=struct.unpack_from('<III',cd,pos+16);fn,extra,comment=struct.unpack_from('<HHH',cd,pos+28);off=struct.unpack_from('<I',cd,pos+42)[0]
        name=cd[pos+46:pos+46+fn].decode();pos+=46+fn+extra+comment
        if name==MEMBER:
            header=fetch(ARCHIVE,off,off+29)
            if header[:4]!=b'PK\x03\x04' or struct.unpack_from('<H',header,8)[0]!=8:raise ValueError('invalid member')
            nl,ex=struct.unpack_from('<HH',header,26);start=off+30+nl+ex
            raw=zlib.decompress(fetch(ARCHIVE,start,start+packed-1),-15)
            if len(raw)!=unpacked or zlib.crc32(raw)!=crc:raise ValueError('invalid annotation checksum')
            return raw
    raise ValueError('caption member not present')


def patches(raw):
    with Image.open(BytesIO(raw)) as im:
        a=np.asarray(im.convert('RGB').resize((64,64),Image.Resampling.BILINEAR),dtype=np.float32)/255
    a=a.reshape(4,16,4,16,3).transpose(0,2,1,3,4).reshape(16,16,16,3)
    return np.concatenate([a.mean((1,2)),a.std((1,2)),np.abs(np.diff(a,axis=1)).mean((1,2)),np.abs(np.diff(a,axis=2)).mean((1,2))],1)


def extract():
    work=ROOT/'working';work.mkdir(exist_ok=True);metadata=work/'captions.json'
    if not metadata.exists():
        try:raw=annotations()
        except (ValueError,urllib.error.HTTPError):
            import tempfile,shutil
            with tempfile.TemporaryFile() as f:
                with urllib.request.urlopen(ARCHIVE,timeout=45) as resp:shutil.copyfileobj(resp,f)
                f.seek(0);raw=zipfile.ZipFile(f).read(MEMBER)
        metadata.write_bytes(raw)
    source=metadata.read_bytes();ann=json.loads(source)
    ids=sorted([x['id'] for x in ann['images']],key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())[:2816]
    if len(ids)!=2816:raise ValueError('unexpected COCO image count')
    captions={i:[] for i in ids}
    for item in sorted(ann['annotations'],key=lambda a:a['id']):
        if item['image_id'] in captions:captions[item['image_id']].append((item['id'],item['caption']))
    cache=work/'patch';cache.mkdir(exist_ok=True)
    def one(i):
        dest=cache/f'{i:012d}.npz'
        if not dest.is_file():
            raw=fetch(ORIGIN+f'/val2017/{i:012d}.jpg');p=patches(raw);h=hashlib.sha256(raw).hexdigest()
            temp=dest.with_suffix('.tmp');
            with temp.open('wb') as f:np.savez_compressed(f,patch=p,sha=h,n=len(raw))
            temp.replace(dest)
        with np.load(dest) as a:return i,a['patch'],a['sha'].item(),a['n'].item()
    records={};errors={}
    with ThreadPoolExecutor(8) as pool:
        jobs={pool.submit(one,i):i for i in ids}
        for f in as_completed(jobs):
            n=jobs[f]
            try:records[n]=f.result()[1:]
            except Exception as err:errors[n]=str(err)[:220]
            if (len(records)+len(errors))%100==0:print('validated',len(records),'failed',len(errors),flush=True)
    (work/'unavailable.json').write_text(json.dumps(errors,sort_keys=True)+'\n')
    if errors:raise RuntimeError(f'{len(errors)} missing official images; rerun to retry only missing IDs')
    words=lambda s:re.findall(r"[a-z0-9]+(?:'[a-z]+)?",s.lower())[:24]
    counter=Counter(term for i in ids[:2048] for _,caption in captions[i] for term in words(caption));vocab={w:j+2 for j,(w,_) in enumerate(sorted(counter.items(),key=lambda q:(-q[1],q[0]))[:2048])}
    tensor=[];owners=[];caption_ids=[]
    for j,i in enumerate(ids):
        for cid,caption in captions[i]:
            row=[vocab.get(w,1) for w in words(caption)] or [1];tensor.append(row+[0]*(24-len(row)));owners.append(j);caption_ids.append(cid)
    imgs=np.stack([records[i][0] for i in ids]);mean=imgs[:2048].mean((0,1));std=np.maximum(imgs[:2048].std((0,1)),1e-6);imgs=(imgs-mean)/std
    np.savez_compressed(work/'cohort.npz',images=imgs,captions=np.asarray(tensor,np.int16),owners=np.asarray(owners),image_ids=ids,caption_ids=caption_ids)
    proof=''.join(f'{i}\t{records[i][1]}\t{records[i][2]}\n' for i in ids);(ROOT/'image-evidence.tsv').write_text(proof)
    (ROOT/'source.json').write_text(json.dumps(dict(dataset='COCO 2017 val',archive=ARCHIVE,member=MEMBER,member_sha256=hashlib.sha256(source).hexdigest(),images=len(ids),captions=len(tensor),held_captions=sum(i>=2304 for i in owners),raw_jpeg_bytes=sum(rec[2] for rec in records.values()),source_ledger_sha256=hashlib.sha256(proof.encode()).hexdigest(),vocab=len(vocab)),indent=2)+'\n')


if __name__=='__main__':extract()
