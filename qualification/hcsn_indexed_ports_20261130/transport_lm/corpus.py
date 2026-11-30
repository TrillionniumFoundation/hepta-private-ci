"""Verify official WikiText raw corpus and extract frozen nonoverlapping source windows."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile

EXPECTED = {
    'train':'57f3eb280cfe78d8cebe3aa76d7416607845416e22464dd9709ccb487f8d7b92',
    'validation':'fbf387067edf87fc0f11e8cc1708be8ff6c944f6eeb98c1e34140c8a95629a00',
    'test':'7952b062817620ac99b47296dc945942b55068d0e85baf1f95f300c7ad1480ef',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def byte_array(data,rows):
    header=repr({'descr':'|u1','fortran_order':False,'shape':(rows,17)})
    padding=(-10-len(header)-1)%64
    text=(header+' '*padding+'\n').encode('ascii')
    return b'\x93NUMPY\x01\x00'+struct.pack('<H',len(text))+text+data


def pack(archive,out):
    source=Path(archive).read_bytes()
    receipt={'archive_sha256':sha(source),'source':'https://wikitext.smerity.com/wikitext-2-raw-v1.zip','splits':{}}
    with zipfile.ZipFile(io.BytesIO(source)) as z,zipfile.ZipFile(out/'panels.npz','w') as target:
        for split,count in [('train',4096),('validation',512),('test',512)]:
            name='valid' if split=='validation' else split
            path=next(n for n in z.namelist() if n.endswith('/wiki.'+name+'.raw'))
            raw=z.read(path)
            canonical=b''.join(line if line.strip() else b'\n' for line in raw.splitlines(keepends=True))
            assert sha(canonical)==EXPECTED[split],(split,len(canonical),sha(canonical))
            n=(len(canonical)-1)//16
            ids=[round(i*(n-1)/(count-1)) for i in range(count)]
            assert len(set(ids))==count
            chunk=b''.join(canonical[16*i:16*i+17] for i in ids)
            assert len(chunk)==count*17
            receipt['splits'][split]=dict(raw_sha256=sha(raw),source_bytes=len(canonical),
                canonical_sha256=sha(canonical),position_sha256=sha(b''.join(struct.pack('<Q',i) for i in ids)),
                targets=count*16,rows=count,selected_sha256=sha(chunk))
            # A fixed ZIP timestamp makes the distributed bytes reproducible.
            entry=zipfile.ZipInfo(split+'.npy',(2026,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            target.writestr(entry,byte_array(chunk,count))
    receipt['panel_archive_sha256']=sha((out/'panels.npz').read_bytes())
    (out/'corpus.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('archive',type=Path);ap.add_argument('output_directory',type=Path)
    args=ap.parse_args()
    args.output_directory.mkdir(exist_ok=True,parents=True)
    pack(args.archive,args.output_directory)
