"""Reassemble the original ZIP and check saved bytes only; no project imports."""
from pathlib import Path, PurePosixPath
import argparse
import gzip
import hashlib
import io
import json
import os
import stat
import zipfile

PARTS = (
    ('ORIGINALS.complete.zip.part00',6482868,'69c1f1b5d8731b111893db11a7e2d64867c064b5ff5267ffd713893368c98203'),
    ('ORIGINALS.complete.zip.part01',6482868,'d4742ba7e0743735da13106bf3cec86a0bfe8e187083cb99e5e3bf79361ef1b8'),
)
WHOLE = (12965736,'122514ea4040c87726607170fbe1d85b33ea31e70ccb97a7846b8f172c4159ff')
INNER = (24357575,'40c14c255b3e3cdd20b1a9ef911c93e1a2461943eda0ef10eb7582a509b48b19')
INDEX = (33450,'a87f73f06d2163c8bd0ff062900616cf25129ca1736e963d1270f11f72f85f38')
SOURCE = (15199,'4ed8757eaaab8e2b2b8f7e95af6f67dac149cb84ea33d018034ab27f0fc54043')


def pin(raw):
    return len(raw),hashlib.sha256(raw).hexdigest()


def token(s):
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode


def stable(path,limit):
    with path.open('rb') as f:
        before=token(os.fstat(f.fileno())); assert before==token(path.lstat())
        assert before[2]<=limit
        raw=f.read(limit+1); assert f.read(1)==b'' and len(raw)==before[2]
        assert token(os.fstat(f.fileno()))==before==token(path.lstat())
    return raw


def check_members(z,count):
    infos=z.infolist(); assert len(infos)==count and sum(i.file_size for i in infos)<=64<<20
    rows={}
    for i in infos:
        p=PurePosixPath(i.filename)
        assert i.filename not in rows and not p.is_absolute() and '..' not in p.parts
        assert not i.is_dir() and not i.flag_bits&1 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG)
        assert 0<=i.file_size<=32<<20
        with z.open(i) as f:
            b=f.read(i.file_size+1); assert len(b)==i.file_size and f.read(1)==b''
        n,h=pin(b); rows[i.filename]={'bytes':n,'sha256':h}
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('ORIGINALS.complete.zip'))
    args=parser.parse_args(); base=Path(__file__).resolve().parent
    pieces=[stable(base/n,size) for n,size,digest in PARTS]
    for raw,(_,size,digest) in zip(pieces,PARTS): assert pin(raw)==(size,digest)
    whole=b''.join(pieces); assert pin(whole)==WHOLE
    with gzip.GzipFile(fileobj=io.BytesIO(stable(base/'ROOT_COMPLETE_MEMBER_INDEX.original.json.gz',1<<20))) as g:
        index_raw=g.read(INDEX[0]+1); assert len(index_raw)==INDEX[0] and g.read(1)==b''
    assert pin(index_raw)==INDEX; expected=json.loads(index_raw)
    with zipfile.ZipFile(io.BytesIO(whole)) as z:
        members=check_members(z,226); assert members==expected
        assert sum(r['bytes'] for r in members.values())==51188319
        inner=z.read('F3/input/ACTUAL_ORIGINALS.zip'); assert pin(inner)==INNER
        with zipfile.ZipFile(io.BytesIO(inner)) as iz: embedded=check_members(iz,205)
        assert embedded=={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in json.loads(z.read('F3/member_index/00000.json'))}
        mfraw=z.read('source/SOURCE_MANIFEST.json'); assert pin(mfraw)==SOURCE
        mf=json.loads(mfraw); assert len(mf['files'])==96
        assert {n[7:] for n in members if n.startswith('source/')}==set(mf['files'])|{'SOURCE_MANIFEST.json'}
        assert all(members['source/'+n]==d for n,d in mf['files'].items())
        assert z.read('SOURCE_BEFORE.json')==z.read('SOURCE_AFTER.json')
        assert json.loads(z.read('SOURCE_BEFORE.json'))['files']==mf['files']
    output=args.output
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:
            f.write(whole); f.flush(); os.fsync(fd)
    finally: os.close(fd)
    directory=os.open(output.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    assert pin(stable(output,WHOLE[0]))==WHOLE
    print(json.dumps({'schema':'ndu.f3-n1.exact-archive-reassembly.v1','passed':True,
        'output':str(output),'bytes':WHOLE[0],'sha256':WHOLE[1],
        'reader_members':226,'embedded_F3_members':205,'source_payloads':96,
        'new_typed_or_scientific_verification':False,'original_96877479_producer_archive_reconstructed':False}))


if __name__=='__main__': main()
