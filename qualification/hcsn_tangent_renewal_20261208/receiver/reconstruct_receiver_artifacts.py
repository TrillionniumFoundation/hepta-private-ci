"""Verify semantic artifacts and restore scientific files outside the git tree.

Each large NPZ is represented by complete named-array ZIP local records and
the original ZIP central directory, never arbitrary numbered byte chunks.
The shared law table uses its existing lossless byte-plane XZ representation.
"""
import argparse
import hashlib
import json
import lzma
from pathlib import Path, PurePosixPath


def digest(data):return hashlib.sha256(data).hexdigest()


def safe_path(root,name):
    relative=PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('unsafe artifact path')
    result=root.joinpath(*relative.parts)
    if not result.resolve().is_relative_to(root.resolve()):
        raise ValueError('artifact path escapes its root')
    return result


def checked_bytes(root,record):
    data=safe_path(root,record['stored_file']).read_bytes()
    if len(data)!=record['stored_bytes'] or digest(data)!=record['stored_sha256']:
        raise ValueError('stored identity differs: '+record['stored_file'])
    return data


def restore_file(root,record):
    encoding=record.get('encoding','plain')
    if encoding=='plain':
        data=checked_bytes(root,record)
    elif encoding=='byteplane16-xz':
        shuffled=lzma.decompress(checked_bytes(root,record))
        n=len(shuffled)-len(shuffled)%16;size=n//16
        original=bytearray(len(shuffled))
        for i in range(16):original[i:n:16]=shuffled[i*size:(i+1)*size]
        original[n:]=shuffled[n:];data=bytes(original)
    elif encoding=='npz-named-array-records':
        layout=json.loads(checked_bytes(root,record))
        pieces=[];offset=0
        for member in layout['array_records']:
            if member['original_offset']!=offset:
                raise ValueError('noncontiguous named-array record')
            piece=checked_bytes(root,member);pieces.append(piece);offset+=len(piece)
        if offset!=layout['central_directory_offset']:
            raise ValueError('central directory position differs')
        pieces.append(checked_bytes(root,layout['central_directory']))
        data=b''.join(pieces)
        if digest(data)!=layout['original_sha256'] or len(data)!=layout['original_bytes']:
            raise ValueError('NPZ exact-byte reconstruction differs')
    else:
        raise ValueError('unsupported artifact encoding: '+encoding)
    if digest(data)!=record['materialized_sha256'] or len(data)!=record['materialized_bytes']:
        raise ValueError('materialized identity differs: '+record['path'])
    return data


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'SEMANTIC_ARTIFACTS.json').read_text())
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify-only',action='store_true')
    mode.add_argument('--output',type=Path,help='Fresh output directory outside the git repository')
    parser.add_argument('--collection',action='append',choices=sorted(manifest['collections']))
    args=parser.parse_args();chosen=args.collection or list(manifest['collections'])
    if digest(Path(__file__).read_bytes())!=manifest['reconstruction_script_sha256']:
        raise ValueError('reconstruction script differs from public manifest')
    if args.output:
        location=args.output.resolve()
        repository=next((p for p in root.parents if (p/'.git').exists()),root)
        if location.is_relative_to(repository.resolve()):
            raise ValueError('restore large scientific files outside the git repository')
        if location.exists():raise FileExistsError('use a fresh output directory')
    verified=[]
    for name in chosen:
        collection=manifest['collections'][name]
        for record in collection['files']:
            data=restore_file(root,record)
            if args.output:
                destination=safe_path(args.output/name,record['path'])
                destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(data)
            verified.append({'collection':name,'path':record['path'],
                'bytes':len(data),'sha256':digest(data),
                'original_byte_identity':record.get('original_byte_identity',True)})
    report={'verified':True,'files':len(verified),
        'scientific_arrays_and_checkpoints_reconstructed_exactly':True,
        'archive_container_byte_identity_claimed':False,
        'public_receipt_projections':manifest['public_receipt_projections'],
        'manifest_sha256':digest((root/'SEMANTIC_ARTIFACTS.json').read_bytes()),
        'materialized':verified}
    if args.output:
        (args.output/'RECONSTRUCTION.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:value for key,value in report.items() if key!='materialized'},indent=2))


if __name__=='__main__':main()
