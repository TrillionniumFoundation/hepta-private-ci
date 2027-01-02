"""Restore every retained original byte without Torch, networking or model execution."""
from pathlib import Path, PurePosixPath
import gzip
import hashlib
import json
import sys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reconstruct(root=None):
    root=Path(root or Path(__file__).resolve().parent)
    manifest=json.loads((root/'STORAGE_MANIFEST.json').read_bytes())
    outputs={}
    def stored(item):
        p=PurePosixPath(item['storage'])
        assert not p.is_absolute() and '..' not in p.parts
        raw=(root/p).read_bytes()
        assert len(raw)==item['stored_bytes']<=512000 and sha(raw)==item['stored_sha256']
        return raw
    def unpack(item):
        raw=gzip.decompress(stored(item))
        assert len(raw)==item['raw_bytes'] and sha(raw)==item['raw_sha256']
        return raw
    for recipe in manifest['original_files']:
        name=recipe['path'];p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and name not in outputs
        kind=recipe['kind']
        if kind=='original_file':
            raw=stored(recipe)
        elif kind=='whole_file_gzip':
            raw=gzip.decompress(stored(recipe))
        elif kind=='jsonl_by_split_condition_model':
            lines=[None]*recipe['lines']
            for group in recipe['groups']:
                members=unpack(group).splitlines(keepends=True)
                assert len(members)==len(group['line_positions'])
                for pos,line in zip(group['line_positions'],members):
                    assert type(pos) is int and 0<=pos<len(lines) and lines[pos] is None
                    lines[pos]=line
            assert all(line is not None for line in lines)
            raw=b''.join(lines)
        elif kind=='torch_zip_members_by_named_module':
            groups={k:unpack(v) for k,v in recipe['groups'].items()}
            pieces=[];cursor=0
            for item in recipe['pieces']:
                assert item['source_offset']==cursor
                buffer=groups[item['group']];lo=item['offset'];hi=lo+item['bytes']
                assert 0<=lo<hi<=len(buffer)
                pieces.append(buffer[lo:hi]);cursor+=hi-lo
            raw=b''.join(pieces)
        else:
            raise ValueError(kind)
        assert len(raw)==recipe['bytes'] and sha(raw)==recipe['sha256'], name
        outputs[name]=raw
    assert len(outputs)==53
    original=json.loads(outputs['FILES.json'])
    assert sha(outputs['FILES.json'])==manifest['original_evidence_manifest_sha256']
    for item in original['files']:
        assert len(outputs[item['path']])==item['bytes'] and sha(outputs[item['path']])==item['sha256']
    return outputs


if __name__=='__main__':
    data=reconstruct()
    if len(sys.argv)>1:
        assert len(sys.argv)==2
        out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
        for name,raw in data.items():
            p=out/name;p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(raw)
    print(json.dumps({'original_files':len(data),'original_bytes':sum(map(len,data.values())),
                      'all_original_sha256_match':True,'model_calls':0,'torch_imports':0},sort_keys=True))
