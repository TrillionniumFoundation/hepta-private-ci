"""Package immutable experiment outputs with explicit earlier-archive dependencies."""
from pathlib import Path
import hashlib
import json
import os
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'neuron_audit/Hepta_Neuron_Coverage_Transport_Second64_20261221_a467.private.zip'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def run():
    start,cpu=time.monotonic(),time.process_time();paths=set()
    for folder in ('neuron_audit/e6_coverage_v1','neuron_audit/e6_transport_comparison_v1'):
        paths.update(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    folder=ROOT/'neuron_audit/e6_transport_comparison_v1'
    family=json.loads((folder/'FAMILY.json').read_text())
    for name in family['source_files']:paths.add((folder/name).resolve())
    protocol=json.loads((folder/'fresh_generation/PROTOCOL.json').read_text())
    paths.update(Path(p) for p in protocol['inputs'])
    paths.update(p for p in (ROOT/'neuron_audit/src').rglob('*.py'))
    paths.update(p for p in (ROOT/'representation_transport_20261221_a467').rglob('*')
        if p.is_file() and (p.name in ('run.py','PROTOCOL.json','RESULT.json')))
    for name in ('SECOND64_DELTA_DEPENDENCIES.json','restore_second64_aliases.py','build_second64_delta.py',
        'COVERAGE_GITHUB_RECEIPT.json','TRANSPORT_GITHUB_RECEIPT.json','E6_GITHUB_RECEIPT.json','E6_PRIVATE_ARCHIVE_RECEIPT.json',
        'Hepta_Neuron_Second64_WeightSpace_20261221_a467.zh.md'):
        paths.add(ROOT/'neuron_audit'/name)
    index={};total=0
    with OUT.open('xb') as raw_archive:
        with zipfile.ZipFile(raw_archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
            for path in sorted(paths):
                assert path.is_file() and not path.is_symlink()
                relative=path.resolve().relative_to(ROOT);assert '..' not in relative.parts
                before=path.stat();raw=path.read_bytes();after=path.stat()
                assert (before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)
                item=zipfile.ZipInfo(str(relative),(2026,12,21,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED;item.external_attr=0o100644<<16
                z.writestr(item,raw);index[str(relative)]=pin(raw);total+=len(raw)
            info=dict(schema='hepta.second64-delta-index.v1',files=index,logical_bytes=total,
                prior100MB_archive_included=False,weights_worlds_and_entropy_private=True,
                duplicate_model_aliases='neuron_audit/SECOND64_DELTA_DEPENDENCIES.json')
            item=zipfile.ZipInfo('ARCHIVE_INDEX.json',(2026,12,21,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(item,(json.dumps(info,sort_keys=True,separators=(',',':'))+'\n').encode())
        raw_archive.flush();os.fsync(raw_archive.fileno())
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None
        for name,identity in index.items():assert pin(z.read(name))==identity
    digest=hashlib.sha256()
    with OUT.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    receipt=dict(path=str(OUT),bytes=OUT.stat().st_size,sha256=digest.hexdigest(),files=len(index),
        logical_bytes=total,all_archive_members_readback_verified=True,prior100MB_archive_included=False,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    (ROOT/'neuron_audit/SECOND64_DELTA_BUILD_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':run()
