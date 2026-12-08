"""Deterministically package additions, preserving every original source byte."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import zipfile


HERE=Path(__file__).resolve().parent
QUALIFICATION=HERE.parents[1]
BACKEND=QUALIFICATION/'theory/population_acceleration'


def sha(data):return hashlib.sha256(data).hexdigest()


def stable_json(value):return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()


def write_identical_or_new(path,content):
    if path.exists():
        if path.read_bytes()!=content:raise FileExistsError('Refuse to replace a frozen file: '+path.name)
    else:path.write_bytes(content)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    if a.output.resolve().is_relative_to(QUALIFICATION.resolve()):
        raise ValueError('Transport archive must remain outside the Git-backed source tree.')
    original=json.loads((HERE.parent/'SOURCE_MANIFEST.json').read_text())
    for name,expected in original['source_sha256'].items():
        if sha((QUALIFICATION/name).read_bytes())!=expected:raise ValueError('Original source changed: '+name)
    files={}
    backend_manifest=json.loads((BACKEND/'MANIFEST.json').read_text())
    for name,metadata in backend_manifest['files'].items():
        p=BACKEND/name
        if sha(p.read_bytes())!=metadata['sha256']:raise ValueError('Reviewed backend file changed: '+name)
        files[p.relative_to(QUALIFICATION).as_posix()]=p.read_bytes()
    files[(BACKEND/'MANIFEST.json').relative_to(QUALIFICATION).as_posix()]=(BACKEND/'MANIFEST.json').read_bytes()
    stage_names=['EXPLORATORY_PROTOCOL_DRAFT.json','TRAINING_PROTOCOL.json','README.md',
        'run_compiled_population.py','backend_checks.py','verify_stage2.py','VALIDATION.json',
        'INDEPENDENT_REVIEW.json','INDEPENDENT_REVIEW.md','build_overlay.py']
    for p in [*(HERE/name for name in stage_names),*sorted((HERE/'reference_records').rglob('*'))]:
        if p.is_file():files[p.relative_to(QUALIFICATION).as_posix()]=p.read_bytes()
    for name,data in files.items():
        if len(data)>512000:raise ValueError('Semantic file exceeds the repository blob policy: '+name)
        if name.endswith('.py'):ast.parse(data)
    protocol=json.loads((HERE/'TRAINING_PROTOCOL.json').read_text())
    manifest={'schema':'hcsn-audio-population-compiled-composite-v1',
        'status':'Frozen after three stage-one outcomes and before any stage-two real-data fit.',
        'protocol_id':protocol['id'],'protocol_sha256':sha((HERE/'TRAINING_PROTOCOL.json').read_bytes()),
        'legacy_source_manifest_sha256':sha((HERE.parent/'SOURCE_MANIFEST.json').read_bytes()),
        'legacy_source_sha256':original['source_sha256'],
        'extra_source_sha256':{name:sha(data) for name,data in sorted(files.items())},
        'reviewed_backend_manifest_sha256':sha((BACKEND/'MANIFEST.json').read_bytes()),
        'native_binary_packaged':False,
        'execution_identity':'The legacy roles plus every additional role, fresh compiler/native-library identity and declared private-module substitution map identify the scientific computation. Outer wrapper and transport identities bind this complete overlay separately; no cyclic wrapper hash is embedded here.',
        'no_original_member_overwrite':True,'no_real_data_fit_during_packaging':True}
    manifest_path=HERE/'SOURCE_MANIFEST.json';content=stable_json(manifest)
    write_identical_or_new(manifest_path,content)
    files[manifest_path.relative_to(QUALIFICATION).as_posix()]=content
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zipped:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            zipped.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    blob=output.getvalue();a.output.parent.mkdir(parents=True,exist_ok=True)
    write_identical_or_new(a.output,blob)
    receipt={'scope':'Deterministic additional-source overlay; no fitting, native binary or original input/source replacement.',
        'archive_name':a.output.name,'bytes':len(blob),'sha256':sha(blob),
        'source_manifest_sha256':sha(content),'protocol_sha256':manifest['protocol_sha256'],
        'entrypoint':'audio_population/stage2_compiled/run_compiled_population.py',
        'files':{name:{'bytes':len(data),'sha256':sha(data)} for name,data in sorted(files.items())}}
    write_identical_or_new(HERE/'OVERLAY_RECEIPT.json',stable_json(receipt))
    print(json.dumps({'bytes':len(blob),'sha256':sha(blob),'source_manifest_sha256':sha(content),
        'protocol_sha256':manifest['protocol_sha256'],'files':len(files)},indent=2))


if __name__=='__main__':main()
