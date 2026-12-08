"""Build a deterministic cloud input package from already sealed source roles.

The output archive is a transport artifact kept outside the repository. The
repository retains semantic source/data roles, not an over-limit archive.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    here=Path(__file__).resolve().parent;root=here.parent
    if a.output.exists():raise FileExistsError('Refuse to overwrite a frozen transport package.')
    if a.output.resolve().is_relative_to(root.resolve()):
        raise ValueError('Keep the archive outside the Git-backed scientific tree.')
    manifest=json.loads((here/'SOURCE_MANIFEST.json').read_text())
    protocol=json.loads((here/'TRAINING_PROTOCOL.json').read_text())
    files={name:root/name for name in manifest['source_sha256']}
    for name,path in files.items():
        if digest(path)!=manifest['source_sha256'][name]:raise ValueError('Source hash mismatch: '+name)
    files['audio_population/SOURCE_MANIFEST.json']=here/'SOURCE_MANIFEST.json'
    for name,expected in protocol['input_sha256'].items():
        path=a.data/name
        if digest(path)!=expected:raise ValueError('Input hash mismatch: '+name)
        files['inputs/'+name]=path
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.output,'w') as archive:
        for name in sorted(files):
            info=zipfile.ZipInfo(name,date_time=(2026,12,8,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            archive.writestr(info,files[name].read_bytes(),compresslevel=9)
    with zipfile.ZipFile(a.output) as archive:
        for name,path in files.items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=digest(path):raise AssertionError('Transport member changed.')
    receipt={'archive_sha256':digest(a.output),'archive_bytes':a.output.stat().st_size,
             'member_sha256':{name:digest(path) for name,path in files.items()},
             'entrypoint':'python -B audio_population/run_audio_comparison.py --data inputs --output run_SEED --seed SEED',
             'allowed_seeds':protocol['seeds'],'independent_sequential_runs':True,
             'max_official_seconds_per_seed':600,
             'estimated_artifact_bytes_per_seed_upper_bound':2097152,
             'transport_only_archive_not_a_git_blob':True}
    a.output.with_suffix(a.output.suffix+'.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:value for key,value in receipt.items() if key!='member_sha256'},indent=2))


if __name__=='__main__':main()
