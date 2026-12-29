"""Retain the complete local experiment without re-running scientific code."""
from pathlib import Path
import hashlib
import io
import json
import os
import tarfile
import time

ROOT = Path('/home/qian-qi/work/ndu-risk-418b8fb2-20261225/natural_local_cpu600_v1')
STAGE = ROOT.parent/'natural_memory_prepare_v1'
EXPECTED = {
    'qualification_v1': 'dc119291efd85246cbfdf709e2ca30bb75b2d4341f9aed85593dfde713767ac5',
    'prepare_v1': '364f447e3163b0b9aa36856f77067af8e7b01e7fbdf7c2d217d8184ce622514b',
    'train_v1': '61db9bf962faafb793d244f785e2cd31b359fd57a2d53bc4e425d61cc1db4db4',
    'eval_v1': '3c990203bb787c470d6f6a2c8f8224ca1581d10fdccecfea022aaa746c1f72aa',
}


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def checked(path, expected=None):
    if path.is_symlink() or not path.is_file():
        raise ValueError('A retained regular file is required')
    raw = path.read_bytes()
    if expected is not None and identity(raw) != expected:
        raise ValueError('Retained file differs: '+str(path))
    return raw


def main():
    started = time.perf_counter()
    stages = {}
    for name, sha in EXPECTED.items():
        job = ROOT/'jobs'/name
        manifest_path = job/'science/FILE_MANIFEST.json'
        raw = checked(manifest_path)
        if identity(raw)['sha256'] != sha:
            raise ValueError('Original scientific manifest differs')
        manifest = json.loads(raw)
        for relative, wanted in manifest['files'].items():
            p = Path(relative)
            if p.is_absolute() or '..' in p.parts:
                raise ValueError('Canonical original scientific member required')
            checked(job/'science'/p, wanted)
        execution = json.loads(checked(job/'LOCAL_EXECUTION.json'))
        if execution['success'] is not True or execution['automatic_retry'] is not False:
            raise ValueError('A completed first execution is required')
        if name != 'qualification_v1':
            complete = json.loads(checked(job/'science/COMPLETE.json'))
            if complete['completed'] is not True or (job/'science/FAILURE.json').exists():
                raise ValueError('A partial scientific phase cannot be archived as complete')
            index = json.loads(checked(job/'originals.index.json'))
            combined = bytearray()
            for part in index['parts']:
                combined.extend(checked(job/part['name'], {k:part[k] for k in ('bytes','sha256')}))
            if identity(combined) != {'bytes':index['archive_bytes'],'sha256':index['archive_sha256']}:
                raise ValueError('Original journal identity differs')
            with tarfile.open(fileobj=io.BytesIO(combined), mode='r:') as archive:
                members = archive.getmembers()
                if len(members) != index['members']:
                    raise ValueError('Original journal member count differs')
                for item in members:
                    if not item.isfile():
                        raise ValueError('Unexpected journal member type')
                    saved = checked(job/'science'/item.name)
                    if archive.extractfile(item).read() != saved:
                        raise ValueError('Journal does not contain exact retained originals')
            del combined
        stages[name] = {'manifest_sha256':sha, 'files_before_manifest':len(manifest['files']),
                        'execution':execution}
    seal = checked(ROOT/'jobs/train_v1/science/TRAIN_SELECTION.json')
    binding = json.loads(checked(ROOT/'jobs/eval_v1/science/SELECTION_BINDING.json'))
    if (identity(seal)['sha256'] != '30bc9512734537b87e898c759e877f0d614f7983847d2ee929d0737f089869e3'
            or binding['selection_sha256'] != identity(seal)['sha256']
            or binding['before_any_development_eval_observation'] is not True):
        raise ValueError('Evaluation selection binding differs')
    sources = {}
    for folder in ('runner','invocations','jobs','inputs'):
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file():
                sources['local/'+str(p.relative_to(ROOT))] = p
    for folder in ('core','upstream'):
        for p in sorted((STAGE/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                sources['frozen/'+str(p.relative_to(STAGE))] = p
    for name in ('ENVIRONMENT_LOCK.json','inputs/complete_bank.private.zip','inputs/head8.f32le','inputs/head8.layout.json'):
        sources['frozen/'+name] = STAGE/name
    sources['archive_complete_local.py'] = Path(__file__)
    manifest = {'schema':'hepta.complete-local-natural-archive.v1','files':{},'stages':stages,
                'selection_sha256':identity(seal)['sha256'],'scientific_reexecution':False,
                'execution_identity':'local-natural-phase-cpu600-as16g-v1',
                'private_inputs_and_all_outputs_retained':True}
    for name, p in sources.items():
        manifest['files'][name] = identity(checked(p))
    out = ROOT/'archives'
    out.mkdir(mode=0o700, exist_ok=True)
    target = out/'Hepta_NDU_Natural_Local_Complete_20261225.tar.xz'
    with open(target,'xb') as stream:
        with tarfile.open(fileobj=stream,mode='w:xz',preset=6,format=tarfile.PAX_FORMAT) as archive:
            for name,p in sources.items():
                raw = checked(p,manifest['files'][name])
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.mtime=0
                archive.addfile(info,io.BytesIO(raw))
            raw=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
            info=tarfile.TarInfo('ARCHIVE_CONTENTS.json');info.size=len(raw);info.mode=0o600;info.mtime=0
            archive.addfile(info,io.BytesIO(raw))
        stream.flush();os.fsync(stream.fileno())
    readback={}
    with tarfile.open(target,mode='r:xz') as archive:
        for item in archive:
            if not item.isfile() or item.name in readback:
                raise ValueError('Invalid archive readback member')
            raw=archive.extractfile(item).read()
            readback[item.name]=identity(raw)
            if item.name!='ARCHIVE_CONTENTS.json' and readback[item.name]!=manifest['files'][item.name]:
                raise ValueError('Archive readback differs')
    if set(readback)!=set(manifest['files'])|{'ARCHIVE_CONTENTS.json'}:
        raise ValueError('Incomplete archive')
    result={'schema':'hepta.complete-local-natural-archive-receipt.v1','archive':str(target),
            **identity(target.read_bytes()),'originals':len(sources),
            'original_bytes':sum(i['bytes'] for i in manifest['files'].values()),
            'all_member_readback_passed':True,'all_original_journals_verified':True,
            'stages':stages,'wall_seconds':time.perf_counter()-started}
    with open(out/'ARCHIVE_RECEIPT.json','x') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True),flush=True)


if __name__=='__main__':
    main()
