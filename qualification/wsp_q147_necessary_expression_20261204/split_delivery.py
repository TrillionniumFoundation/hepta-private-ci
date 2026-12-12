"""Preserve original scientific bytes in semantic assets below the blob cap."""
from collections import defaultdict
from pathlib import Path
import gzip
import hashlib
import io
import json
import lzma
import tarfile

ROOT = Path(__file__).resolve().parent


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def pack(files, xz=False):
    out = io.BytesIO()
    with tarfile.open(fileobj=out,mode='w') as stream:
        for name,raw in sorted(files.items()):
            info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;info.mtime=0
            stream.addfile(info,io.BytesIO(raw))
    return lzma.compress(out.getvalue(),preset=6) if xz else gzip.compress(out.getvalue(),mtime=0)


def main():
    originals = {'q147_evidence.tar.gz':'c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32',
                 'oracle_regret_attribution.tar.gz':'af9bc850e561ae57e56a12da1ce528d4e61c700d7348967b47dad5e8d65a7a7c'}
    groups=defaultdict(dict);provenance={};attribution_members={}
    for filename,expected in originals.items():
        raw=(ROOT/filename).read_bytes()
        if identity(raw)['sha256'] != expected: raise ValueError('original archive identity')
        provenance[filename]=identity(raw)
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as source:
            for member in source:
                if not member.isfile(): raise ValueError('unexpected original member')
                name=member.name;data=source.extractfile(member).read()
                if filename.startswith('q147'):
                    if name.startswith('original/source/') or name.startswith('original/build'):
                        group='q147_native_sources.tar.gz'
                    elif (name.startswith('recovery/') and ('_worker/' in name or 'TERMINAL' in name)) or name=='PROOF_INPUTS.json':
                        group='q147_certificates.tar.gz'
                    else:
                        group='q147_execution.tar.gz'
                else:
                    attribution_members[name]=identity(data)
                    group=('oracle_regret_aggregate.tar.xz' if name.startswith('source/') or
                           name.endswith(('DIAGNOSTIC.json','SUMMARY.json','STARTED.json')) else 'oracle_regret_worlds.tar.gz')
                if name in groups[group]: raise ValueError('duplicate member')
                groups[group][name]=data
    assets={}
    for name,files in groups.items():
        raw=pack(files,name.endswith('.xz'))
        if len(raw)>512000: raise ValueError('blob cap exceeded: '+name)
        (ROOT/name).write_bytes(raw)
        assets[name]={**identity(raw),'members':len(files)}
    record={'schema':'hepta-q147-semantic-delivery-repack-v2','superseded_head':'5c8f6aeda7ae945add73d89f28a269838b2924dc',
            'reason':'Initial two aggregate blobs exceeded the unchanged 512000-byte repository limit.',
            'scientific_member_bytes_changed':False,'new_scientific_executions':0,
            'original_archives':provenance,'assets':assets,'attribution_members':attribution_members,
            'packages':{'q147':sorted(n for n in assets if n.startswith('q147_')),
                        'attribution':sorted(n for n in assets if n.startswith('oracle_'))},
            'original_large_archives':'Retained privately at original locations; not tracked in the corrected delivery.'}
    (ROOT/'PACKAGING_V2.json').write_text(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(assets,sort_keys=True))


if __name__=='__main__':
    main()
