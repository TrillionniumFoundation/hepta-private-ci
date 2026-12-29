"""Verify or reconstruct the exact frozen native-update evidence, without running it."""
import argparse,hashlib,io,json,lzma,tarfile
from pathlib import Path,PurePosixPath

def main():
    root=Path(__file__).resolve().parent
    p=argparse.ArgumentParser()
    p.add_argument('--archive',type=Path,default=root/'raw_io/qualification_original.tar.xz')
    p.add_argument('--manifest',type=Path,default=root/'RAW_ARCHIVE_MANIFEST.json')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text())
    packed=args.archive.read_bytes()
    digest=hashlib.sha256(packed).hexdigest()
    if len(packed)!=manifest['archive_bytes'] or digest!=manifest['archive_sha256']:
        raise ValueError('archive identity mismatch')
    raw=lzma.decompress(packed)
    if len(raw)!=manifest['tar_bytes']:raise ValueError('tar extent mismatch')
    data={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as tf:
        for member in tf.getmembers():
            name=member.name;path=PurePosixPath(name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or name in data:
                raise ValueError('unsafe or duplicate archive entry')
            if name not in manifest['files']:raise ValueError('unexpected archive entry')
            content=tf.extractfile(member).read();expected=manifest['files'][name]
            if len(content)!=expected['bytes'] or hashlib.sha256(content).hexdigest()!=expected['sha256']:
                raise ValueError('file identity mismatch '+name)
            data[name]=content
    if set(data)!=set(manifest['files']) or len(data)!=manifest['file_count']:
        raise ValueError('missing archive entries')
    if sum(map(len,data.values()))!=manifest['original_bytes']:
        raise ValueError('original extent mismatch')
    if args.output:
        args.output.mkdir(parents=True,exist_ok=False)
        for name,content in data.items():
            destination=args.output/PurePosixPath(name)
            destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open('xb') as f:f.write(content)
    print(json.dumps({'ok':True,'files':len(data),'original_bytes':sum(map(len,data.values())),
                      'archive_sha256':digest,'science_executed':False,
                      'output':str(args.output) if args.output else None}))
if __name__=='__main__':main()
