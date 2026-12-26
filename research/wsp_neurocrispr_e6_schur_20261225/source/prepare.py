"""Pin code and existing inputs; never run a model, solver or random generator."""
import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parent
ARCHIVE=ROOT.parents[2]/'restored_library/confirmation256/root/runs/confirmation_local_v1/work'


def pin(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def save(name,value):
    data=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    return pin(data)


def main():
    if not ARCHIVE.is_dir():
        raise FileNotFoundError('frozen archive root unavailable')
    for path in ROOT.glob('*.py'):ast.parse(path.read_text(),filename=path.name)
    draft=json.loads((ROOT/'PROTOCOL_DRAFT.json').read_bytes())
    prior=json.loads((ARCHIVE/'CONFIRMATION256_PROTOCOL.json').read_bytes())
    manifest_raw=(ARCHIVE/'ALL_GRAPHS_BEFORE_ACTOR.json').read_bytes()
    if pin(manifest_raw)['sha256']!=draft['graphs_manifest_sha256']:
        raise ValueError('graph manifest mismatch')
    manifest=json.loads(manifest_raw);selected=[]
    for split in ('iid','ood'):
        rows=[x for x in manifest['cases'] if x['split']==split]
        if len(rows)!=128:raise ValueError('original cohort shape')
        for index,case in enumerate(rows[:16]):
            raw=(ARCHIVE/case['world']['file']).read_bytes()
            if pin(raw)!={k:case['world'][k] for k in ('bytes','sha256')}:
                raise ValueError('selected graph mismatch')
            selected.append({'role':'calibration' if index<8 else 'audit','case':case})
    # Source and input byte hashing is not scientific model/PMF evaluation.
    original_sources={k:v for k,v in prior['code_and_original_sources'].items() if k.startswith('materials/')}
    for name,identity in original_sources.items():
        if pin((ARCHIVE/name).read_bytes())!=identity:raise ValueError('source mismatch: '+name)
    packed=(ARCHIVE/'models/e6.json.gz').read_bytes();raw=gzip.decompress(packed)
    if pin(packed)['sha256']!=draft['checkpoint_gzip_sha256'] or pin(raw)['sha256']!=draft['checkpoint_raw_sha256']:
        raise ValueError('model identity mismatch')
    protocol=dict(draft,state='frozen_before_model_or_linear_algebra_execution',
                  runtime={'python':sys.version,'numpy':'2.3.5','threadpoolctl':'3.6.0'},
                  numerical_checks={'sequential_joint_max_abs_difference':1e-7,'aggregate_rational_max_bits':524288},
                  source_archive_dependency={'library_file_id':'libfile_fde3_f-803a2263a8c88191af4d555850903b89_8da960a3c0b48191a74898256d846263',
                                             'identity_check':'complete per-member hashes in SOURCE_FREEZE.json'},
                  full_Actor_qualification_per_case='root, middle and last stored state for each non-original arm; original actor at all states',
                  comparison_margin='One-ULP outward F64 score-difference and margin bounds, compared as exact dyadics')
    save('PROTOCOL.json',protocol)
    names=('study.py','run_once.py','prepare.py','MATHEMATICS.zh.md','PROTOCOL.json','PROTOCOL_DRAFT.json')
    sources={name:pin((ROOT/name).read_bytes()) for name in names}
    freeze={'schema':'hepta-e6-schur-source-freeze-v1','sources':sources,'archive_root':str(ARCHIVE.resolve()),
            'original_sources':original_sources,'model_gzip':pin(packed),'model_raw':pin(raw),
            'graph_manifest':pin(manifest_raw),'selected_cases':selected,'science_started':False}
    fp=save('SOURCE_FREEZE.json',freeze)
    archive=ROOT/'Hepta_E6_Schur_Source_Freeze_20261225_7b12.private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name in (*names,'SOURCE_FREEZE.json'):z.write(ROOT/name,name)
    print(json.dumps({'source_freeze':fp,'archive':str(archive),'archive_pin':pin(archive.read_bytes()),
                      'selected_calibration_worlds':16,'selected_audit_worlds':16,'new_science_calls':0},sort_keys=True))


if __name__=='__main__':main()
