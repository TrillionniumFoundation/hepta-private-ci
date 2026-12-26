"""Verify downloaded original archive and materialize saved evidence only."""
from pathlib import Path, PurePosixPath
import base64,hashlib,io,json,os,tarfile,time,zipfile

def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    p.chmod(0o600)
def main():
    cpu=time.process_time();base=Path(__file__).resolve().parent
    page_root=Path('/dev/shm/e044_r26/neuron_remote')
    receipt=json.loads((base/'ARCHIVE_RECEIPT.json').read_bytes());pages={}
    for p in sorted(page_root.glob('archive_download*.json')):
        for off,row in json.loads(p.read_bytes()).items():
            assert int(off)==row['offset']
            if off in pages:assert row==pages[off]
            pages[off]=row
    raw=bytearray();version=None
    for off,row in sorted(pages.items(),key=lambda it:int(it[0])):
        assert int(off)==len(raw) and row['size']==receipt['archive']['bytes']
        version=version or row['version'];assert row['version']==version
        chunk=base64.b64decode(row['data_base64'],validate=True)
        assert hashlib.sha256(chunk).hexdigest()==row['chunk_sha256']
        assert row['next_offset']==int(off)+len(chunk)
        raw.extend(chunk)
    assert row['eof'] and ident(raw)==receipt['archive']
    archive=base.parents[1]/'Hepta_WSP_Safe_Action_Margin_V6_20261226.private.zip'
    put(archive,raw)
    out=Path('/dev/shm/e044_r26/neuron_v6_complete');assert not out.exists()
    objects={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist()==['MANIFEST.json','objects.tar.xz']
        manifest_bytes=z.read('MANIFEST.json');assert ident(manifest_bytes)==receipt['manifest']
        manifest=json.loads(manifest_bytes)
        with tarfile.open(fileobj=io.BytesIO(z.read('objects.tar.xz')),mode='r:xz') as tar:
            for m in tar:
                assert m.isfile() and len(PurePosixPath(m.name).parts)==2 and m.name.startswith('objects/')
                sha=m.name.split('/')[1];assert sha not in objects
                b=tar.extractfile(m).read();assert ident(b)==manifest['objects'][sha] and ident(b)['sha256']==sha
                objects[sha]=b
    assert set(objects)==set(manifest['objects']) and len(objects)==receipt['unique_object_count']
    for name,row in manifest['files'].items():
        p=PurePosixPath(name);assert not p.is_absolute() and '..' not in p.parts
        assert ident(objects[row['sha256']])=={k:row[k] for k in ('bytes','sha256')}
    assert len(manifest['files'])==receipt['file_count']
    put(out/'MANIFEST.json',manifest_bytes)
    prefix='startup_and_science/science_run_r1/'
    index_bytes=objects[manifest['files'][prefix+'ARTIFACT_INDEX.json']['sha256']]
    index=json.loads(index_bytes);put(out/'ARTIFACT_INDEX.json',index_bytes)
    for name,row in index.items():
        p=PurePosixPath(name);assert not p.is_absolute() and '..' not in p.parts
        b=objects[row['identity']['sha256']];assert ident(b)==row['identity']
        put(out/'artifacts'/name,b)
    for name in ('PIPELINE_RESULT.json','AUTHORITY.json','HOST_START.json','DEPENDENCY_PREFLIGHT.json'):
        key=prefix+name
        if key in manifest['files']:put(out/name,objects[manifest['files'][key]['sha256']])
    delivered={'schema':'hepta-v6-local-archive-delivery-verified','archive_path':str(archive),'archive':ident(raw),'archive_manifest':ident(manifest_bytes),'original_remote_archive_path':receipt['archive_path'],'binary_snapshot_version':version,'download_pages':len(pages),'verified_unique_objects':len(objects),'verified_original_file_paths':len(manifest['files']),'logical_scientific_artifacts':len(index),'materialized_logical_artifacts_root':str(out/'artifacts'),'all_original_file_identities_verified':True,'new_Actor_calls':0,'new_fits':0,'new_worlds':0,'verification_CPU_seconds':time.process_time()-cpu,'coverage':manifest['coverage']}
    put(base/'LOCAL_ARCHIVE_DELIVERY_VERIFIED.json',json.dumps(delivered,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps(delivered,sort_keys=True))
if __name__=='__main__':main()
