"""Root read-only verification of actual CPU source preparation and metadata."""
import json
from pathlib import Path
import sys
import time
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORK = HERE.parent
INPUT = WORK/'runtime_hia_desktop_cpu_encoder_v1'
SOURCE = INPUT/'source'
SHA = '9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825'
sys.path.insert(0, str(SOURCE))
from cpu_environment import source_gate
from cpu_normal import admit_environment_actual, normal
from gpu_io import descriptor, parse, canonical


def file(path):
    return {'path':str(path),**descriptor(path.read_bytes())}


def main():
    began = time.monotonic()
    source_gate(SOURCE,SHA)
    envroot = INPUT/'actual_environment_v1'
    actual = parse((envroot/'ENVIRONMENT_ACTUAL.local.json').read_bytes())
    proof = admit_environment_actual(actual,SOURCE,SHA)
    if proof != parse((envroot/'ENVIRONMENT_ADMISSION.local.json').read_bytes()):
        raise ValueError('Independent actual environment proof equals saved admission')
    prep = INPUT/'actual_preparation_v1'
    controls = {k:file(prep/n) for k,n in {
        'request':'NORMAL_REQUEST.json','start':'NORMAL_START.tool.json',
        'status':'NORMAL_STATUS.tool.json','logs':'NORMAL_LOGS.tool.json'}.items()}
    request = parse((prep/'NORMAL_REQUEST.json').read_bytes())
    admitted = normal(controls,expected_job='1a2b7ab4f1d-d253-3dea6',
                      expected_key=request['idempotency_key'],expected_request=request)
    receipt = parse((prep/'SOURCE_PREPARATION_RECEIPT.json.original').read_bytes())
    if parse(admitted['streams']['stdout']) != receipt or admitted['streams']['stderr'] != b'':
        raise ValueError('Whole source normal stdout is the exact original receipt')
    archive = prep/'SOURCE_PREPARATION.original.zip'
    if descriptor(archive.read_bytes()) != receipt['archive']:
        raise ValueError('Whole original preparation ZIP')
    members = {}
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos)!=34 or len({i.filename for i in infos})!=34:
            raise ValueError('All distinct preparation archive members')
        for item in infos:
            if item.is_dir() or item.filename.startswith('/') or '..' in Path(item.filename).parts:
                raise ValueError('Only expected regular relative archive files')
            raw = z.read(item)
            if len(raw)!=item.file_size:
                raise ValueError('All member bytes through EOF and CRC')
            members[item.filename]=descriptor(raw)
            if item.filename.startswith('source/') and raw!=(SOURCE/item.filename[7:]).read_bytes():
                raise ValueError('Whole source archive matches the reviewed dependency')
        index = parse(z.read('STATIC_FILE_MANIFEST.json'))
        for row in index['files']:
            if members[row['name']] != {k:row[k] for k in ('bytes','sha256')}:
                raise ValueError('Every declared static original member')
    result = {'schema':'ndu.cpu28.root-saved-metadata-review.v1','passed':True,
        'source_manifest_sha256':SHA,'source_members':30,'archive_members':members,
        'source_normal':{'job_id':admitted['job_id'],'originals':admitted['originals']},
        'environment_normal':{'job_id':actual['job_id'],'originals':proof['normal_originals']},
        'environment_originals':proof['originals'],'assets':len(proof['assets']),
        'packages':len(proof['environment']['packages']),
        'transformers_sources':len(proof['environment']['transformers_sources']),
        'source_archive_SHA_CRC_EOF':True,'independent_environment_admission':True,
        'new_model_forwards_target_media_or_normal_starts':0,
        'not_CPU28_scientific_success':True,'elapsed_seconds':time.monotonic()-began}
    output = HERE/'ROOT_SAVED_METADATA_REVIEW.json'
    with output.open('xb') as f:
        f.write(canonical(result))
    print(json.dumps({'passed':True,'review':file(output),'new_scientific_calls':0},sort_keys=True))


if __name__ == '__main__':
    main()
