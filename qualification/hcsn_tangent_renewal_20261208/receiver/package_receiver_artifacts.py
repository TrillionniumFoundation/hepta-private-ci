"""Create public semantic scientific artifacts without oversized git blobs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

LIMIT=512000


def sha(data):return hashlib.sha256(data).hexdigest()
def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n')


def stored(root,path,data):
    if len(data)>LIMIT:raise ValueError('semantic unit exceeds policy: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    return {'stored_file':str(path.relative_to(root)), 'stored_bytes':len(data),'stored_sha256':sha(data)}


def plain(root,source,destination,path,original=None):
    data=source.read_bytes()
    record={'path':path,'encoding':'plain',**stored(root,destination,data),
        'materialized_bytes':len(data),'materialized_sha256':sha(data)}
    if original is not None:
        record['original_byte_identity']=False;record['original_sha256']=sha(original)
    return record


def named_npz(root,source,destination,path):
    raw=source.read_bytes();arrays=[]
    with zipfile.ZipFile(source) as archive:
        items=sorted(archive.infolist(),key=lambda item:item.header_offset)
        if not items or items[0].header_offset!=0:raise ValueError('unexpected NPZ prefix')
        for index,item in enumerate(items):
            if Path(item.filename).name!=item.filename or not item.filename.endswith('.npy'):
                raise ValueError('expected a named NumPy array member')
            stop=items[index+1].header_offset if index+1<len(items) else archive.start_dir
            data=raw[item.header_offset:stop]
            arrays.append({'array_name':item.filename[:-4],'member_name':item.filename,
                'original_offset':item.header_offset,'uncompressed_bytes':item.file_size,
                'compression_method':item.compress_type,'crc32':f'{item.CRC:08x}',
                **stored(root,destination/(item.filename+'.ziprecord'),data)})
        directory=stored(root,destination/'central_directory.bin',raw[archive.start_dir:])
        layout={'encoding':'complete named-array ZIP local records plus original central directory',
            'original_name':source.name,'original_bytes':len(raw),'original_sha256':sha(raw),
            'array_records':arrays,'central_directory_offset':archive.start_dir,'central_directory':directory}
    layout_path=destination/'ARRAY_RECORDS.json';write_json(layout_path,layout)
    rebuilt=b''.join((root/item['stored_file']).read_bytes() for item in arrays)
    rebuilt+=(root/directory['stored_file']).read_bytes()
    if rebuilt!=raw:raise ValueError('named-member reconstruction differs from original bytes')
    return {'path':path,'encoding':'npz-named-array-records',
        **stored(root,layout_path,layout_path.read_bytes()),
        'materialized_bytes':len(raw),'materialized_sha256':sha(raw)}


def archive_receipt(path):
    data=path.read_bytes()
    return {'name':path.name,'bytes':len(data),'sha256':sha(data),
        'container_retained_in_git':False,'exact_container_reassembly_claimed':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for argument in ('receiver','paired_input','probe_input','paired_results','statistical_results',
                     'probe_results','paired_archive','probe_archive','paired_results_archive','statistical_results_archive'):
        parser.add_argument('--'+argument.replace('_','-'),type=Path,required=True)
    args=parser.parse_args();root=args.receiver.resolve();collections={};projections=[]
    input_files=[]
    for source in sorted(args.paired_input.rglob('*')):
        if not source.is_file() or '__pycache__' in source.parts or source.name=='law.npz':continue
        relative=str(source.relative_to(args.paired_input))
        input_files.append(plain(root,source,root/'input_bundle'/relative,relative))
    law=args.paired_input/'law.npz';compressed=root/'input_bundle/law.npz.xz'
    law_record={'path':'law.npz','encoding':'byteplane16-xz',
        'stored_file':str(compressed.relative_to(root)),'stored_bytes':compressed.stat().st_size,
        'stored_sha256':sha(compressed.read_bytes()),'materialized_bytes':law.stat().st_size,
        'materialized_sha256':sha(law.read_bytes())}
    input_files.append(law_record)
    collections['paired_input']={'original_archive':archive_receipt(args.paired_archive),'files':input_files}
    probe_files=[]
    for source in sorted(args.probe_input.iterdir()):
        if not source.is_file() or source.name=='law.npz':continue
        shared={'receiver_original.py':'input_bundle/source/receiver.py','receiver_jvp.py':'input_bundle/receiver_jvp.py'}
        destination=root/shared[source.name] if source.name in shared else root/'probe_inputs'/source.name
        probe_files.append(plain(root,source,destination,source.name))
    probe_files.append(dict(law_record))
    collections['probe_input']={'original_archive':archive_receipt(args.probe_archive),'files':probe_files}
    for name,source_root,archive in (
        ('paired_results',args.paired_results,args.paired_results_archive),
        ('statistical_results',args.statistical_results,args.statistical_results_archive)):
        destination_root=root/('results' if name=='paired_results' else name)
        records=[];projected={}
        for source in sorted(source_root.rglob('*')):
            if not source.is_file():continue
            relative=str(source.relative_to(source_root));destination=destination_root/relative
            original=source.read_bytes()
            if relative=='RUN_MANIFEST.json':
                value=json.loads(original)
                original_root=Path(os.path.commonpath([*value['inputs'],*value['sources']]))
                value['inputs']={str(Path(path).relative_to(original_root)):identity for path,identity in value['inputs'].items()}
                value['sources']={str(Path(path).relative_to(original_root)):identity for path,identity in value['sources'].items()}
                for pool in value.get('threadpools',[]):pool.pop('filepath',None)
                write_json(destination,value)
                record=plain(root,destination,destination,relative,original=original)
                projected[relative]={'original_sha256':sha(original),'public_sha256':record['materialized_sha256'],
                    'transformation':'Absolute input/source keys replaced by package-relative paths; BLAS installation filepath removed. Scientific hashes/settings retained.'}
            elif len(original)>LIMIT:
                if source.suffix!='.npz':raise ValueError('large artifact needs a semantic encoding: '+relative)
                record=named_npz(root,source,destination.with_suffix(destination.suffix+'.members'),relative)
                if destination.exists():destination.unlink()
            else:
                record=plain(root,source,destination,relative)
            records.append(record)
        if projected:
            projection={'reason':'Public release omits operational machine paths.',
                'original_operational_receipt_retained_outside_git':True,
                'original_receipt_byte_identity_claimed':False,'files':projected}
            path=destination_root/'PUBLIC_PROJECTION.json';write_json(path,projection)
            records.append(plain(root,path,path,path.name));projections.append(str(path.relative_to(root)))
        extras=('RECOUNT.json','PUBLIC_RECOUNT.json') if name=='paired_results' else ('STATISTICAL_RECOUNT.json',)
        for extra in extras:
            if (destination_root/extra).exists():records.append(plain(root,destination_root/extra,destination_root/extra,extra))
        collections[name]={'original_archive':archive_receipt(archive),'files':records,
            'all_scientific_arrays_and_checkpoints_original_bytes':True,
            'operational_receipt_projection_present':bool(projected)}
    probe_records=[];projected={}
    for source in sorted(args.probe_results.glob('*.json')):
        original=source.read_bytes();value=json.loads(original)
        def scrub(item):
            if isinstance(item,list):return [scrub(x) for x in item]
            if isinstance(item,dict):return {key:Path(val).name if key in ('law_file','receiver_source') else scrub(val) for key,val in item.items()}
            return item
        destination=root/'local_probe'/source.name;write_json(destination,scrub(value))
        record=plain(root,destination,destination,source.name,original=original)
        probe_records.append(record)
        projected[source.name]={'original_sha256':sha(original),'public_sha256':record['materialized_sha256'],
            'transformation':'law_file and receiver_source reduced to their scientific filenames; numeric results and source hashes unchanged.'}
    path=root/'local_probe/PUBLIC_PROJECTION.json'
    write_json(path,{'original_operational_receipt_retained_outside_git':True,'original_receipt_byte_identity_claimed':False,'files':projected})
    probe_records.append(plain(root,path,path,path.name));projections.append(str(path.relative_to(root)))
    collections['probe_observations']={'files':probe_records,'operational_receipt_projection_present':True}
    for name in ('cloud_probe.zip','paired_cloud.tar.xz','paired_results_bundle.zip','statistical_results_bundle.zip'):
        target=root/name
        if target.exists():target.unlink()
    manifest={'format':'hepta-semantic-artifacts-v1','maximum_git_file_bytes':LIMIT,
        'reconstruction_script_sha256':sha((root/'reconstruct_receiver_artifacts.py').read_bytes()),
        'large_npz_storage':'Complete named-array ZIP records and central directory; exact original NPZ SHA256 on reconstruction.',
        'archive_byte_identity':'Original transport archive identities retained as provenance only. Repacking archives is not claimed byte-identical.',
        'public_receipt_projections':projections,'collections':collections}
    write_json(root/'SEMANTIC_ARTIFACTS.json',manifest)
    oversized=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.stat().st_size>LIMIT]
    if oversized:raise ValueError('remaining oversized files: '+str(oversized))
    print(json.dumps({'collections':list(collections),'semantic_files':sum(len(c['files']) for c in collections.values()),
        'oversized_files':oversized,'public_receipt_projections':projections},indent=2))


if __name__=='__main__':main()
