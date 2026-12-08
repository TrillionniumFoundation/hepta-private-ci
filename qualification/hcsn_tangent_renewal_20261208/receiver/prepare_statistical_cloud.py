"""Freeze a small statistical-program package using the existing pinned inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--paired-manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=Path(__file__).resolve().parent
    names=['statistical_receiver_wsp.py','STATISTICAL_WSP_PROTOCOL.md','run_statistical_cloud.py']
    files={name:(root/name).read_bytes() for name in names}
    original=json.loads(args.paired_manifest.read_text())['files']
    selected=['source/receiver.py','law.npz']+[f'parents/parent_{seed}.npz' for seed in (271,577,911)]
    selected += [f'data/{domain}_{part}.npz' for domain in ('old','new') for part in ('cal','dev')]
    manifest={'design_frozen_date':'2026-12-08','study':'Single exploratory label-free statistical hidden-weight program',
        'separate_from_paired_study':True,'historical_test_access_permitted':False,
        'program_files':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()},
        'input_files':{name:original[name] for name in selected},
        'entry':'python run_statistical_cloud.py --paired-root PATH_TO_EXTRACTED_PAIRED_PACKAGE',
        'execution_order':'Only after the paired experiment process has completed; no concurrent algorithm timing.'}
    files['EXPLORATORY_PACKAGE.json']=(json.dumps(manifest,indent=2)+'\n').encode()
    (root/'EXPLORATORY_PACKAGE.json').write_bytes(files['EXPLORATORY_PACKAGE.json'])
    with zipfile.ZipFile(args.output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,8,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16;archive.writestr(info,data)
    print(json.dumps({'archive':str(args.output),'bytes':args.output.stat().st_size,
        'sha256':hashlib.sha256(args.output.read_bytes()).hexdigest(),
        'protocol_sha256':manifest['program_files']['STATISTICAL_WSP_PROTOCOL.md'],
        'program_sha256':manifest['program_files']['statistical_receiver_wsp.py']},indent=2))


if __name__=='__main__':main()
