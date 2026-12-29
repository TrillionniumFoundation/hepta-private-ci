"""Create a reversible bounded-size evidence projection; keep original bytes local."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re


def identity(data):
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--evidence-root',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    repo=Path(__file__).resolve().parents[3]
    transforms=[('recovery_repository',r'/home/[^/\s\"\x27]+/work/hepta-native-memory-gate-[^/\s\"\x27]+/repo','<repository>'),
        ('recovery_python',r'/tmp/cell-rsi-torch-[^/\s\"\x27]+/bin/python','<reconstruction-python>'),
        ('repository_checkout',re.escape(str(repo)),'<repository>'),
        ('compiler_python',r'/home/[^/\s\"\x27]+/hepta-hia-release-[^/\s\"\x27]+/venv/bin/python','<compiler-python>'),
        ('compiler_checkout',r'/home/[^/\s\"\x27]+/hepta-hia-release-[^/\s\"\x27]+/hepta','<pinned-compiler>'),
        ('runtime_workspace',r'/home/[^/\s\"\x27]+/hepta-cell-rsi-[^/\s\"\x27]+','<runtime-workspace>')]
    records=[]
    inputs=sorted((args.evidence_root/'build_attempts').rglob('*'))+sorted((args.evidence_root/'qualification_1').rglob('*'))
    for path in inputs:
        if not path.is_file():
            continue
        name=path.relative_to(args.evidence_root).as_posix()
        original=path.read_bytes();data=original;changes=[]
        try:
            text=data.decode('utf-8')
        except UnicodeDecodeError:
            pass
        else:
            for label,pattern,replacement in transforms:
                text,count=re.subn(pattern,replacement,text)
                if count:
                    changes.append(dict(category=label,occurrences=count))
            data=text.encode('utf-8')
            if re.search(r'/home/|/tmp/hepta-cell-rsi-|/workspace/scratch/',text):
                raise ValueError('unprojected private path in '+name)
        record=dict(logical_path=name,original=identity(original),public=identity(data),redactions=changes)
        payload=gzip.compress(data,compresslevel=9,mtime=0) if len(data)>512000 else data
        record['encoding']='gzip' if len(data)>512000 else 'identity'
        pieces=[]
        for index,start in enumerate(range(0,max(1,len(payload)),400000)):
            piece=payload[start:start+400000]
            stored=name+('.gz' if record['encoding']=='gzip' else '')
            if len(payload)>400000:
                stored+=f'.part{index:03d}'
            target=args.out/stored;target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as handle:
                handle.write(piece)
            pieces.append(dict(path=stored,**identity(piece)))
        recovered=b''.join((args.out/p['path']).read_bytes() for p in pieces)
        if record['encoding']=='gzip':
            recovered=gzip.decompress(recovered)
        if recovered!=data:
            raise ArithmeticError('public evidence readback differs')
        record['parts']=pieces;records.append(record)
    manifest=dict(schema='hepta.native-memory-gate-public-projection.v1',
        originals_modified=False,projection_is_not_original_bytes=True,
        all_pieces_below_512000_bytes=True,files=records,
        instruction='Concatenate parts in listed order, then gzip.decompress if encoding=gzip; verify public SHA256. Original SHA256 remains separately recorded.')
    (args.out/'PUBLIC_MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(files=len(records),public_bytes=sum(p.stat().st_size for p in args.out.rglob('*') if p.is_file()),
        redacted_files=sum(bool(r['redactions']) for r in records),all_recovered_bytes_verified=True)))


if __name__=='__main__':
    main()
