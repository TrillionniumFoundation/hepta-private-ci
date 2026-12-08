"""Build a small verified overlay for the unchanged four-input mother archive."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
QUALIFICATION=HERE.parents[1]
MOTHER_SHA256='4919cf9a4cd96fc36b5726a93cc9355bfeef7466e91a47a66d24991120bc2b60'


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--receipt',type=Path,required=True)
    a=parser.parse_args()
    if a.output.exists() or a.receipt.exists():raise FileExistsError('New overlay and receipt destinations required.')
    if a.output.resolve().is_relative_to(QUALIFICATION.resolve()) or a.receipt.resolve().is_relative_to(QUALIFICATION.resolve()):
        raise ValueError('Transport archives/receipts must be outside the scientific source tree.')
    # The exact original archive remains the transport root; arrays are never decoded here.
    if sha(a.base.read_bytes())!=MOTHER_SHA256:raise ValueError('Original mother archive identity differs.')
    delivery=json.loads((HERE/'OVERLAY_MANIFEST.json').read_text())
    protocol=json.loads((HERE/'PROTOCOL.json').read_text());source=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    members={}
    for name,identity in delivery['files'].items():
        raw=(HERE/name).read_bytes()
        if sha(raw)!=identity['sha256'] or len(raw)!=identity['bytes']:raise ValueError('Diagnostic member changed: '+name)
        members[(HERE/name).relative_to(QUALIFICATION).as_posix()]=raw
    members[(HERE/'OVERLAY_MANIFEST.json').relative_to(QUALIFICATION).as_posix()]=(HERE/'OVERLAY_MANIFEST.json').read_bytes()
    for name,identity in source['backend_source_sha256'].items():
        raw=(QUALIFICATION/name).read_bytes()
        if sha(raw)!=identity:raise ValueError('Original helper backend changed: '+name)
        members[name]=raw
    with ZipFile(a.base) as base:
        if set(base.namelist())&set(members):raise ValueError('Overlay would overwrite a mother archive member.')
        for name,identity in source['legacy_source_sha256'].items():
            if sha(base.read(name))!=identity:raise ValueError('Frozen mother source mismatch: '+name)
        for name,identity in protocol['input_sha256'].items():
            if sha(base.read('inputs/'+name))!=identity:raise ValueError('Original cal/dev input bytes differ: '+name)
        base_names=base.namelist()
    for name,identity in source['extra_source_sha256'].items():
        if sha(members[name])!=identity:raise ValueError('New execution-source role mismatch: '+name)
    if any(len(value)>512000 for value in members.values()):raise ValueError('A tracked semantic member exceeds blob policy.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.receipt.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(a.output,'w',compression=ZIP_DEFLATED,compresslevel=9) as archive:
        for name,raw in sorted(members.items()):
            info=ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=ZIP_DEFLATED;info.external_attr=0o100644<<16
            archive.writestr(info,raw,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(a.output) as archive:
        if set(archive.namelist())!=set(members):raise ValueError('Overlay member inventory differs.')
        for name,raw in members.items():
            if archive.read(name)!=raw:raise ValueError('Overlay member bytes differ: '+name)
    receipt={'base_archive_sha256':MOTHER_SHA256,'base_member_count':len(base_names),
        'overlay_sha256':sha(a.output.read_bytes()),'overlay_bytes':a.output.stat().st_size,
        'overlay_member_sha256':{name:sha(raw) for name,raw in sorted(members.items())},
        'protocol_sha256':sha((HERE/'PROTOCOL.json').read_bytes()),
        'source_manifest_sha256':sha((HERE/'SOURCE_MANIFEST.json').read_bytes()),
        'overlay_manifest_sha256':sha((HERE/'OVERLAY_MANIFEST.json').read_bytes()),
        'entrypoint':'audio_population/head_ridge_diagnostic/run_head_ridge.py',
        'command_arguments':'--seed <271|577|911> --data <combined-root>/inputs --output <new-output> --build <new-native-outside-combined-root>',
        'assembly':'Extract the original mother and this disjoint overlay into a fresh root, preserve all relative member names, and invoke the pinned entrypoint in a fresh interpreter. No source replacement.',
        'array_decodes':0,'actual_compile_calls':0,'model_calls':0,'real_calibration_solves':0,
        'authorization':'Prepared only. Root review, publication and explicit scientific greenlight are still required.'}
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'overlay_sha256':receipt['overlay_sha256'],'overlay_bytes':receipt['overlay_bytes'],
        'receipt_sha256':sha(a.receipt.read_bytes()),'members':len(members)}))


if __name__=='__main__':main()
