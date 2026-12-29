"""Restore a guarded virtual view of the 290+82 historical publication records.

Only the new physical layout and the migration table are required. Nothing in
the supplied checkout is changed. The old program is invoked only from a fresh
temporary directory after all related paths and content digests match.
"""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from trees import digest,oid,relative,HERE

if not __debug__:
    raise RuntimeError('assertions required')
EDIT='research/hcsn_continuation_20261228/editing/'
NATIVE=EDIT+'native_bridge/'
TOOLS='tools/hcsn/editing_continuation_20261228/'
RESULT=EDIT+'results/'
POCKET=RESULT+'pocket4_v1/'
OLD=POCKET+'QUALIFICATION_STATUS.json'
NEW=POCKET+'JOB_COMPLETION_RECEIPT.json'
M1=EDIT+'PUBLICATION_MANIFEST.json'
M2=NATIVE+'PUBLICATION_MANIFEST.json'
V1=TOOLS+'verify_collection.py'
V2=NATIVE+'verify_native_collection.py'
R1=RESULT+'COLLECTION_VERIFICATION.json'
R2=NATIVE+'COLLECTION_VERIFICATION.json'
PINS={
    M1:'08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db',
    M2:'df489929e0f23680a86f82e2b21f1210f735e6727c634a41c076cceb88fd3c99',
    V1:'07200282ce358235f79161d78caf7ae22fc73d2f23031545543407c18e2e18f2',
    V2:'5ada816628c25115fa228ca8f46c38a448b3bdb5239210c387bad04da07f5801',
    R1:'0c1cec05cebb98226230c0c354df887a9b1fc9ad586069a302cc8761192a59f5',
    R2:'a0e598ae9562f6e2fc2966c3d6cec6dbfa729412d1697fc468f6643b28d50e53',
    OLD:'341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99',
}
COLUMN_HEADER='scope\tmode\told\tnew\tbytes\tgit_blob\tsha256\n'
COUNTS={'editing':290,'bridge':82,'manifest':2,'staging':13,'capsule':165}
MAP_PIN='15bc61f51d7e97a788bc011af3943931bc65918a4ed4ab6f98576e42f82a59f1'


def forward(name):
    return NEW if name==OLD else name


def read(root,name,n=None,pin=None):
    file=root/relative(name)
    assert file.is_file() and file.resolve()==file
    assert file.stat().st_size<=4*1024*1024
    value=file.read_bytes()
    if n is not None:
        assert len(value)==n
    if pin is not None:
        assert digest(value)==pin
    return value


def entry_names(root):
    names={}
    stamps={}
    for p,h in PINS.items():
        if p in (M1,M2):
            manifest=json.loads(read(root,p,pin=h))
            assert manifest['baseline_commit']=='a09f6a410113eea200c5d4651d1c61d8dc7e0fea'
            assert manifest['file_count']==len(manifest['files'])==(290 if p==M1 else 82)
            assert manifest['total_bytes']==sum(x['bytes'] for x in manifest['files'])
            if p==M2:
                assert manifest['prior_publication_manifest_sha256']==PINS[M1]
            names[p]='manifest'
            for x in manifest['files']:
                name=relative(x['path'])
                assert name not in names
                names[name]='editing' if p==M1 else 'bridge'
                stamps[name]=x['bytes'],x['sha256']
    items=json.loads(read(root,POCKET+'STAGING.json',*stamps[POCKET+'STAGING.json']))['files']
    for item in items:
        name=relative(item['path'])
        if name in names:
            assert stamps[name]==(item['bytes'],item['sha256'])
        else:
            names[name]='staging'
            stamps[name]=item['bytes'],item['sha256']
    cap=NATIVE+'CAPSULE_SOURCE.json'
    for name,pin in json.loads(read(root,cap,*stamps[cap]))['original_source_sha256'].items():
        assert relative(name) not in names and name.startswith('codex-rs/')
        names[name]='capsule'
        stamps[name]=None,pin
    assert dict(Counter(names.values()))==COUNTS
    for name,pin in PINS.items():
        if name in stamps:
            assert stamps[name][1]==pin
        else:
            stamps[name]=None,pin
    return names,stamps


def encode_map(root,index):
    names,stamps=entry_names(root)
    rows=[COLUMN_HEADER]
    for name in sorted(names):
        source=read(root,name,*stamps[name])
        mode,blob=index[name]
        assert mode in ('100644','100755') and blob==oid('blob',source)
        fields=names[name],mode,name,forward(name),str(len(source)),blob,digest(source)
        assert not any('\t' in w or '\n' in w for w in fields)
        rows.append('\t'.join(fields)+'\n')
    return ''.join(rows).encode()


def parse(data):
    if digest(data)!=MAP_PIN or not data.startswith(COLUMN_HEADER.encode()):
        raise ValueError('wrong migration table')
    entries={}
    physical=set()
    for row in data.decode().splitlines()[1:]:
        scope,mode,old,new,length,blob,pin=row.split('\t')
        assert scope in COUNTS and mode in ('100644','100755')
        assert relative(old) not in entries and relative(new) not in physical
        assert new==forward(old)
        if old in PINS:
            assert PINS[old]==pin
        physical.add(new)
        entries[old]=(new,int(length),blob,pin,scope,mode)
    assert len(entries)==len(physical)==552 and set(PINS)<=entries.keys()
    assert dict(Counter(x[4] for x in entries.values()))==COUNTS
    return entries


def bounds(name,raw):
    # The fixed archives were reviewed. Keep all receipt mirrors inside those archives.
    if not name.endswith(('.zip','.npz')):
        return 0
    with ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        assert len(members)==len(set(z.namelist()))<=256
        assert sum(i.file_size for i in members)<4*1024*1024
        assert max(i.file_size for i in members)<1024*1024
    return 1


def inverse(new_root,out,entries):
    assert not (new_root/OLD).exists() and not (new_root/OLD).is_symlink()
    assert not out.exists()
    out.mkdir()
    sizes=Counter()
    archives=0
    for old,(new,n,blob,pin,area,mode) in entries.items():
        value=read(new_root,new,n,pin)
        assert oid('blob',value)==blob
        archives+=bounds(new,value)
        dest=out/old
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as handle:
            handle.write(value)
        dest.chmod(0o755 if mode=='100755' else 0o644)
        sizes[area]+=len(value)
    assert not (out/NEW).exists()
    names,stamps=entry_names(out)
    assert set(names)==set(entries)
    for p in names:
        assert names[p]==entries[p][4]
        read(out,p,*stamps[p])
    return dict(files=len(entries),bytes_by_scope=dict(sizes),bounded_archives=archives)


def process(root,program,args):
    cmd=[sys.executable,'-I','-B',str(root/program),*args]
    # Both sources are hash-pinned, inspected, local-only evidence readers.
    return subprocess.run(cmd,cwd=root,timeout=90,capture_output=True,
        check=False,env={'LANG':'C.UTF-8','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1',
                         'MKL_NUM_THREADS':'1','BLIS_NUM_THREADS':'1'})


def replay(root,scratch):
    assert root==scratch/'old' and not root.is_symlink()
    for name,pin in PINS.items():
        read(root,name,pin=pin)
    # Original CLI requires exclusive creation. Save its old receipt before making
    # the slot vacant in this disposable reconstruction only. The source is untouched.
    old=read(root,R1,pin=PINS[R1])
    (root/R1).unlink()
    first=process(root,V1,[])
    assert first.returncode==0
    assert read(root,R1)==old
    a=json.loads(old)
    assert a['passed'] and a['verifier_sha256']==PINS[V1]
    target=scratch/'new_native.json'
    second=process(root,V2,['--output',str(target)])
    assert second.returncode==0
    regenerated=target.read_bytes()
    assert regenerated==read(root,R2,pin=PINS[R2])
    b=json.loads(regenerated)
    assert b['passed'] and b['source_sha256']==PINS[V2]
    assert all(c['passed'] for c in b['checks'])
    assert b['new_body_calls']==b['new_native_calls']==0
    return dict(editing=dict(replayed_receipt_sha256=digest(old),
                      archive_members=a['archive_members_verified'],
                      saved_run_checks=[x['checks'] for x in a['runs']],
                      unchanged_bytes=True),
                native=dict(replayed_receipt_sha256=digest(regenerated),
                      new_verification_checks=len(b['checks']),original_members=b['original_members'],
                      unchanged_bytes=True,retained_offline_failure=True),
                fresh_model_runs=0,fresh_native_runs=0)


def restore(new_root,scratch):
    data=(HERE/'mapping.tsv').read_bytes()
    entries=parse(data)
    old=scratch/'old'
    reconstructed=inverse(new_root,old,entries)
    result=replay(old,scratch)
    for name,(_,size,_,pin,_,_) in entries.items():
        read(old,name,size,pin)
    return dict(mapping_sha256=digest(data),reconstructed=reconstructed,replay=result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('new_layout',type=Path)
    args=p.parse_args()
    with TemporaryDirectory(dir=HERE) as t:
        result=restore(args.new_layout.resolve(),Path(t))
    print(json.dumps(result,sort_keys=True,indent=2))
