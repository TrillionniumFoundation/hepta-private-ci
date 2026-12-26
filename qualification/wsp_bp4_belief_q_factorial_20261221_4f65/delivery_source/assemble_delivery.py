"""Package saved factorial results and inputs; never import scientific sources."""
from pathlib import Path
import hashlib, json, os, shutil, time, zipfile

ROOT = Path('/workspace/scratch/4f65de059a71')
OUT = Path('/tmp/hepta-wsp4f65-bp4-factorial-delivery-20261221')
PREP = ROOT / 'owner_inputs/bp4_belief_q_factorial_preparation'
PUBLIC = OUT / 'public'
PREFIX = 'qualification/wsp_bp4_belief_q_factorial_20261221_4f65'
ARCHIVE = OUT / 'Hepta_BP4_Belief_Q_Factorial_20261221_4f65.private.zip'

def digest(b):
    return hashlib.sha256(b).hexdigest()

def json_bytes(x):
    return (json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()

def pin(p, b=None):
    if b is None:
        b = p.read_bytes()
    return {'path': str(p), 'bytes': len(b), 'sha256': digest(b)}

def main():
    started, cpu0 = time.monotonic(), time.process_time()
    if ARCHIVE.exists() or (OUT / 'PACKAGE_RECEIPT.json').exists():
        raise RuntimeError('delivery already exists; inspect instead of replay')
    protocol = json.loads((PREP / 'PROTOCOL_FROZEN.json').read_text())
    originals = {}
    def add(p):
        p = p.resolve()
        if p.is_symlink() or not p.is_file():
            raise ValueError(str(p))
        if p.is_relative_to(ROOT):
            name = 'workspace/' + p.relative_to(ROOT).as_posix()
        elif p.is_relative_to(OUT):
            name = 'delivery/' + p.relative_to(OUT).as_posix()
        else:
            raise ValueError('unexpected original location: ' + str(p))
        originals[name] = p
    for base in (PREP, ROOT/'pocket4_audit/bp4_factorial_protocol_review',
                 ROOT/'neuron_audit/calibration_representation_math_review',
                 ROOT/'bp4_factorial_deliverables'):
        for p in sorted(base.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                add(p)
    for p in sorted(OUT.iterdir()):
        if p.is_file() and p.suffix in ('.md', '.png', '.svg', '.json'):
            add(p)
    checked_inputs = []
    for item in protocol['all_input_pins']:
        p = Path(item['path']); b = p.read_bytes()
        assert len(b) == item['bytes'] and digest(b) == item['sha256'], str(p)
        checked_inputs.append(pin(p, b)); add(p)
    for item in protocol['source_pins'].values():
        p = Path(item['path']); b = p.read_bytes()
        assert len(b) == item['bytes'] and digest(b) == item['sha256'], str(p)
        add(p)
    manifest = []
    for name, p in sorted(originals.items()):
        item = pin(p); item['member'] = name; manifest.append(item)
    meta = {'schema': 'wsp.bp4-factorial.complete-original-package.v1',
            'scientific_key': protocol['scientific_key'], 'original_count': len(manifest),
            'original_bytes': sum(x['bytes'] for x in manifest),
            'all_declared_inputs_checked': len(checked_inputs),
            'installed_dependencies': 'Pinned in protocol; installed binaries and OS not bundled.',
            'new_Actor_DP_solver_training_native_calls': 0, 'originals': manifest}
    manifest_bytes = json_bytes(meta)
    (OUT/'PACKAGE_MANIFEST.json').write_bytes(manifest_bytes)
    with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for item in manifest:
            p = Path(item['path']); b = p.read_bytes()
            assert len(b) == item['bytes'] and digest(b) == item['sha256'], str(p)
            z.writestr(item['member'], b)
        z.writestr('PACKAGE_MANIFEST.json', manifest_bytes)
        z.writestr('PACKAGE_SCOPE.txt', 'All saved factorial raw outputs, frozen inputs, production sources, qualifications, independent reviews and report figures are included. No scientific stage was rerun. Installed dependency binaries/OS are excluded; their original identity manifests remain.\n')
    with zipfile.ZipFile(ARCHIVE) as z:
        assert len(z.namelist()) == len(manifest) + 2
        for item in manifest:
            b = z.read(item['member'])
            assert len(b) == item['bytes'] and digest(b) == item['sha256']
        assert z.read('PACKAGE_MANIFEST.json') == manifest_bytes

    def public_copy(src, dest):
        target = PUBLIC/dest; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
    for p in sorted((PREP/'source').glob('*.py')):
        public_copy(p, Path('source')/p.name)
    names = ['METHOD_FOR_REVIEW_ZH.md','CALIBRATION_ERROR_AND_SHARED_REPRESENTATION_ZH.md',
             'THEORY_CLARIFICATIONS_ZH.md','POST_FACTORIAL_REPRESENTATION_PLAN_ZH.md',
             'PROTOCOL_FROZEN.json','PARENT_ADAPTATION.diff','ENTRY_COUNT_TYPE_DELTA.diff',
             'REUSED_SOURCE_ORIGINS.json','PARENT_SOURCE_PROVENANCE.json']
    for name in names:
        public_copy(PREP/name, name)
    for relative in ['qualification_helpers_v1/RESULT.json','qualification_entry_delta_v2/RESULT.json',
                     'execution_v1/worker/STRATIFIED_FACTORIAL_SUMMARY.json']:
        public_copy(PREP/relative, relative)
    review = ROOT/'pocket4_audit/bp4_factorial_protocol_review'
    for relative in ['REPORT_ZH.md','initial_review_v1/INDEPENDENT_REVIEW.json',
                     'delta_v2/INDEPENDENT_REVIEW.json','final_flag/INDEPENDENT_REVIEW.json',
                     'postexecution_v1/INDEPENDENT_EXECUTION_REVIEW.json']:
        public_copy(review/relative, Path('independent_review')/relative)
    public_copy(ROOT/'neuron_audit/calibration_representation_math_review/INDEPENDENT_MATH_REVIEW_ZH.md',
                'independent_review/INDEPENDENT_MATH_REVIEW_ZH.md')
    for name in ['Hepta_BP4_Belief_Q_Factorial_20261221_4f65_ZH.md',
                 'Hepta_BP4_Belief_Q_Factorial_20261221_4f65.svg',
                 'FIGURE_DATA.json','REPORT_AND_FIGURE_RECEIPT.json']:
        public_copy(OUT/name, name)
    for name in ['make_report.py','assemble_delivery.py']:
        public_copy(ROOT/'bp4_factorial_deliverables'/name, Path('delivery_source')/name)
    apin = pin(ARCHIVE)
    receipt = {'schema':'wsp.bp4-factorial.package-receipt.v1','archive':apin,
               'member_count':len(manifest)+2,'all_member_hashes_readback_verified':True,
               'manifest':pin(OUT/'PACKAGE_MANIFEST.json'), 'input_pins_checked':len(checked_inputs),
               'output_images_visually_reviewed_by_root':True,
               'scientific_reexecution':False,'Actor_DP_solver_training_native_calls':0,
               'CPU_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-started}
    (OUT/'PACKAGE_RECEIPT.json').write_bytes(json_bytes(receipt))
    public_copy(OUT/'PACKAGE_RECEIPT.json','PACKAGE_RECEIPT.json')
    files=[]
    for p in sorted(PUBLIC.rglob('*')):
        if p.is_file():
            b=p.read_bytes(); x=pin(p,b); x['repo_path']=PREFIX+'/'+p.relative_to(PUBLIC).as_posix()
            x['git_blob_sha1']=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(); files.append(x)
    (OUT/'EXPECTED_GIT_BLOBS.json').write_bytes(json_bytes(files))
    print(json.dumps({'package':receipt,'public_files':len(files),'public_bytes':sum(x['bytes'] for x in files)},ensure_ascii=False))

if __name__ == '__main__':
    main()
