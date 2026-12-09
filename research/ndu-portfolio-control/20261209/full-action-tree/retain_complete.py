"""Retain compact, byte-identical solver inputs and outputs with source and raw-archive bindings."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile


def pin(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def pack(folder,members,dest):
    before={str(p.relative_to(folder)): (p.stat().st_size,pin(p)) for p in members}
    assert before and not dest.exists()
    with tarfile.open(dest,'w:xz',preset=1) as tar:
        for name in sorted(before):
            p=folder/name
            info=tar.gettarinfo(str(p),arcname=name)
            info.mtime=info.uid=info.gid=0
            info.uname=info.gname=''
            with p.open('rb') as f:
                tar.addfile(info,f)
    seen={}
    with tarfile.open(dest,'r|xz') as tar:
        for m in tar:
            assert m.isfile() and m.name not in seen
            seen[m.name]=(m.size,hashlib.file_digest(tar.extractfile(m),'sha256').hexdigest())
    assert seen==before
    return {'file':dest.name,'sha256':pin(dest),'bytes':dest.stat().st_size,'members':len(before),'expanded':sum(v[0] for v in before.values())}


def main(root,dest):
    dest.mkdir(exist_ok=False)
    groups={}
    for fold in ('fit','test'):
        for k in range(0,16,2):
            names=[root/'run'/fold/(f'seed-{j:02d}'+s) for j in range(k,k+2) for s in ('.json','-observations.npz')]
            groups[f'{fold}-{k:02d}-{k+1:02d}']=names
    groups['all-solved-tables']=[root/'PLAN.json',root/'test-frozen-v1.json',*(root/'run'/n for n in ('target.npz','words.json','COLLECTION.json'))]
    for part in ('fit-v1','test-oracle-v1','constrained-price-quarter-fit-v1','constrained-price-quarter-test-oracle-v1'):
        groups['all-solved-tables'].extend(sorted((root/part).glob('*.json')))
    native=root/'native-deployment-v1/real'
    groups['native-160-decisions']=[native/'RESULT.json',native/'ORIGINALS.json',*sorted(native.glob('POLICY-*.json'))]
    for fold,n in [('matched',16),('fresh',64)]:
        for k in range(0,n,16):
            names=[]
            for j in range(k,k+16):
                for arm in ('feedback','static'):
                    p=native/fold/f'seed-{j:02d}'/arm
                    names.extend(sorted((p/'media').glob('*')))
                    names.append(p/'PATH.json')
            assert len(names)==16*2*5
            groups[f'native-160-{fold}-{k:02d}']=names
    parts=[pack(root,v,dest/(k+'.tar.xz')) for k,v in groups.items()]
    (dest/'MANIFEST.json').write_text(json.dumps(parts,indent=2)+'\n')
    print([(r['file'],r['bytes'],r['sha256']) for r in parts],flush=True)


if __name__=='__main__':
    main(*(Path(a) for a in sys.argv[1:]))
