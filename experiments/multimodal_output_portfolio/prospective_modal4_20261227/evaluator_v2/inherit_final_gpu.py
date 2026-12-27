"""Copy one explicitly identified final GPU closure, without importing it."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Existing different original: '+str(path))
    else:
        with path.open('xb') as out:out.write(raw)
    if path.read_bytes()!=raw:raise OSError('Complete source readback')
    return pin(raw)


def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode('utf8')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,required=True)
    ap.add_argument('--metadata',type=Path,required=True);ap.add_argument('--source-manifest',required=True)
    args=ap.parse_args();origin=args.source;destination=ROOT/'dependencies/gpu'
    raw=(origin/'SOURCE_MANIFEST.json').read_bytes()
    if pin(raw)['sha256']!=args.source_manifest:raise ValueError('Explicit final reviewed GPU manifest')
    rows=json.loads(raw)['files'];files={}
    if type(rows) is not list or not 1<=len(rows)<=64:raise ValueError('Finite exact original GPU manifest')
    for row in rows:
        name=row['name']
        if name in files or Path(name).is_absolute() or any(p in ('','.','..') for p in name.split('/')):
            raise ValueError('Exact original relative name')
        data=(origin/name).read_bytes();expected={k:row[k] for k in ('bytes','sha256')}
        if pin(data)!=expected:raise ValueError('Original source bytes: '+name)
        files[name]=put(destination/name,data)
    files['SOURCE_MANIFEST.json']=put(destination/'SOURCE_MANIFEST.json',raw)
    metadata={}
    for name in ('ENCODER_LOCK.template.json','NORMAL_ENV_RUN.template.json',
                 'ENVIRONMENT_ACTUAL_SCHEMA.json','ACTUAL_ADMISSION_BINDING.template.json'):
        data=(args.metadata/name).read_bytes();rel='metadata/'+name
        files[rel]=put(destination/rel,data)
        metadata[rel]={'original':str(args.metadata/name),**pin(data)}
    template=json.loads((destination/'metadata/ENCODER_LOCK.template.json').read_bytes())
    if (template['source_manifest_sha256']!=args.source_manifest or template['locked'] is not False
            or template['preparation_plan_identity'] is not None
            or template['seven_video_inputs_included'] is not False
            or template['environment_lock'] is not None):
        raise ValueError('Unfilled actual environment gate remains closed and acyclic')
    port={'schema':'ndu.modal4.n7.gpu-admission-port.v2','frozen':True,
        'module':'admit_encoder','function':'admit_encoder','entry_member':'admit_encoder.py',
        'source_manifest_sha256':args.source_manifest,'import_paths':['.'],'files':files,
        'encoder_lock_template_member':'metadata/ENCODER_LOCK.template.json',
        'environment_normal_template_member':'metadata/NORMAL_ENV_RUN.template.json',
        'environment_evidence_contract_member':'metadata/ENVIRONMENT_ACTUAL_SCHEMA.json',
        'actual_admission_template_member':'metadata/ACTUAL_ADMISSION_BINDING.template.json',
        'source_only_dependency_freeze':True,'actual_environment_or_encoder_passed_claim':False}
    port_pin=put(ROOT/'GPU_ADMISSION_PORT.json',encoded(port))
    provenance={'schema':'ndu.modal4.n7.gpu-original-inheritance.v2',
        'source_root':str(origin),'source_manifest':pin(raw),'source_members':len(rows),
        'metadata_originals':metadata,'destination':'dependencies/gpu','copied_members':files,
        'port':port_pin,'all_complete_original_bytes_checked':True,
        'candidate_imports_or_functions':0,'new_cloud_runs':0,'new_target_or_media_reads':0,
        'actual_source_choice_is_explicit_command_not_automatic_version_fallback':True}
    put(ROOT/'GPU_INHERITANCE.json',encoded(provenance))
    print(json.dumps({'copied':len(files),'source_manifest_sha256':args.source_manifest,
        'port':port_pin,'candidate_imports':0,'science_runs':0}))


if __name__=='__main__':main()
