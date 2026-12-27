"""Publish only the explicit scalar/source allowlist; retain all private evidence.

This packaging entry performs no numerical/scientific work. Review paths are
explicit arguments so an unrelated task's private raw data cannot be included.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def info(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def write_json(path,value):
    with path.open('x') as f:json.dump(value,f,sort_keys=True,indent=2);f.write('\n')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--review-directory',required=True)
    parser.add_argument('--review-report',required=True)
    parser.add_argument('--publication-directory',required=True)
    args=parser.parse_args()
    review=Path(args.review_directory).resolve()
    report=Path(args.review_report).resolve()
    out=Path(args.publication_directory).resolve();out.mkdir()
    if not report.is_file() or not report.is_relative_to(review):raise ValueError('explicit retained reviewer report')
    # Do not execute or change review/admission flags. This package records them.
    public=['METHOD_FOR_REVIEW_ZH.md','PROTOCOL_FOR_REVIEW.json','READY_FOR_INDEPENDENT_REVIEW.json',
        'COMMON_INPUT_V1_V2_BYTE_EQUALITY.json','QUALIFIED_SOURCE_DELTAS.json','RETAINED_INPUT_MANIFEST.json',
        'common_inputs_v2/STORAGE_ALLOWANCE.json','common_inputs_v2/EXACT_BOX_R4_REDUNDANCY.json',
        'dependencies/ACTUAL_ENVIRONMENT.json','dependencies/DOWNLOAD_INTENT.json',
        'dependencies/DOWNLOAD_RESULT.json','dependencies/CLOUD_PREFLIGHT_0522_UTC.original.json',
        'library_inputs/MATERIALIZE_VERIFIED.json','library_inputs/ALL_RETAINED_MEMBERS_VERIFIED.json']
    public.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/'source').glob('*.py')))
    public.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/'qualification').glob('*.py')))
    for stem,folder in [('NUMERIC','numeric'),('PROCESS','process'),('DEPENDENCY','dependency'),('STORAGE_MARGIN','storage_margin')]:
        public.extend([f'qualification/{stem}_PROTOCOL_FROZEN.json',f'qualification/{folder}_execution_v1/RESULT.json'])
    public.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/'preparation_scripts').glob('*.py')))
    public_files=[]
    pub=out/'public';pub.mkdir()
    for name in sorted(set(public)):
        src=ROOT/name;raw=src.read_bytes();raw.decode('utf-8')
        if any(x in name for x in ('.safetensors','.f64le','.f32le','ROW_JOIN.private')):raise ValueError('nonpublic path')
        dst=pub/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
        public_files.append({'path':name,**info(src)})
    # The reviewer chooses which detailed files are safe for public separately.
    raw=report.read_bytes();raw.decode('utf-8')
    (pub/'INDEPENDENT_REVIEW.json').write_bytes(raw)
    public_files.append({'path':'INDEPENDENT_REVIEW.json',**info(report)})
    private=[]
    root_files=[p for p in ROOT.iterdir() if p.is_file()]
    allowed_dirs=['source','inputs','common_inputs','common_inputs_v2','qualification',
                  'preparation_revisions','preparation_scripts','historical_environment','library_inputs']
    paths=root_files+[p for d in allowed_dirs for p in (ROOT/d).rglob('*') if p.is_file()]
    paths.extend(p for p in (ROOT/'dependencies').iterdir() if p.is_file())
    for p in sorted(set(paths)):
        name=str(p.relative_to(ROOT))
        if '__pycache__' in p.parts or p.suffix=='.pyc' or name=='library_inputs/MATERIALIZE_TRANSFER.private.json':continue
        private.append((f'preparation/{name}',p))
    for p in sorted(review.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
            private.append((f'independent_review/{p.relative_to(review)}',p))
    # Small private evidence retains source/inputs, not approximately 893 MB dependencies.
    manifest={'scope':'matched B49 executable preparation and functional qualification; no scientific execution',
        'excluded':['installed dependency vendor binaries','downloaded wheel binaries','signed materialize transfer token','__pycache__'],
        'dependency_identity_manifest':'preparation/dependencies/INSTALLED_DEPENDENCY_CLOSURE.json',
        'files':[{'path':name,**info(p)} for name,p in private]}
    write_json(out/'PRIVATE_PACKAGE_MANIFEST.json',manifest)
    write_json(pub/'PUBLICATION_MANIFEST.json',{'allowlist':public_files,'actual_checkpoints_or_features_public':False,
        'scientific_execution_in_this_package':False})
    archive=out/'Hepta_B49_Matched_Executable_Preparation_20261221_4f65.private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,p in private:z.write(p,name)
        z.write(out/'PRIVATE_PACKAGE_MANIFEST.json','PRIVATE_PACKAGE_MANIFEST.json')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('archive CRC')
        for item in manifest['files']:
            raw=z.read(item['path'])
            if {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}!={k:item[k] for k in ('bytes','sha256')}:raise ValueError('archive member identity')
    result={'archive':{'path':str(archive),**info(archive)},'private_members':len(private),
        'public_members':len(public_files)+1,'review':{'path':str(report),**info(report)},'new_scientific_calls':0}
    write_json(out/'PACKAGE_READBACK.json',result)
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
