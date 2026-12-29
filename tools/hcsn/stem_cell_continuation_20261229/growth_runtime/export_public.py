"""Explicit, verified public allowlist export; never recursively copy raw owner state."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

from provider import digest

HERE=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main(root):
    target=HERE/'public'
    target.mkdir(exist_ok=False)
    files={}
    def copy(source,name):
        source=Path(source)
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts or any(x in relative.parts for x in ('owner','private','target','cargo-home')):
            raise ValueError('forbidden public path')
        destination=target/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        if destination.exists():
            assert sha(source)==sha(destination)
            return
        shutil.copyfile(source,destination)
        files[name]=dict(path=name,bytes=destination.stat().st_size,sha256=sha(destination))
    source_names=['provider.py','runtime.py','native_loader.py','hia_worker.py','export_heads.py','prepare.py',
        'phase.py','verify.py','migration_checks.py','make_kernel_fixtures_v2.py','export_runtime_fixtures.py',
        'gpu_growth_qualify.py','prepare_gpu.py','desktop_monotonic.py','prepare_desktop.py','verify_desktop.py',
        'export_public.py','Cargo.toml','Cargo.lock','harness/Cargo.toml','harness/main.rs','harness/driver.rs','harness/support.rs',
        'crates/hepta-types/Cargo.toml','crates/hepta-neuron/Cargo.toml','crates/hepta-infer-core/Cargo.toml']
    for name in source_names:copy(HERE/name,'source/'+name)
    for name in ('REPORT_ZH.md','REPRODUCE.md'):copy(HERE/name,name)
    copy(HERE/'make_kernel_fixtures.py','development/make_kernel_fixtures_v1.py')
    for name in ('HIA_KERNEL_FIXTURES.json','HIA_KERNEL_FIXTURES_V2.json','HIA_KERNEL_FIXTURES_V2_CHECK.json'):
        copy(HERE/'evidence'/name,('development/' if name=='HIA_KERNEL_FIXTURES.json' else 'evidence/')+name)
    names=['BINDINGS.json','PROTOCOL.json','RAW_CASES.json','PHASE_0.json','PHASE_1.json','RESULT.json',
        'UNINTERRUPTED_REFERENCE.json','CPU_REFERENCES.json','MIGRATION_CHECKS.json','ALL_594_HIA_KERNEL_FIXTURES.json',
        'GPU_RESULT.json','GPU_JOB_START.json','GPU_JOB_FINAL.json','GPU_TRANSFER.json','GPU_INPUT_BUNDLE_V2.zip',
        'DESKTOP_V2_JOB_START.json','DESKTOP_V2_JOB_FINAL.json','DESKTOP_V2_TRANSFER.json',
        'DESKTOP_INDEPENDENT_REVIEW.json','DESKTOP_EXECUTED_PUBLIC.zip','DESKTOP_INPUT_BUNDLE_V2.zip',
        'DESKTOP_JOB_START.json','DESKTOP_V1_JOB_FINAL.json','DESKTOP_V1_TRANSFER.json']
    for name in names:copy(root/name,'run/'+name)
    for name in ('DESKTOP_INPUT_BUNDLE.zip','GPU_INPUT_BUNDLE.zip'):
        copy(root/name,'development/'+name)
    bindings=json.loads((root/'BINDINGS.json').read_text())
    for model in bindings['models']:
        for name in (model['weights_path'],model['heads_path'],f"models/stage-{model['stage']}-source-manifest.json"):
            copy(root/name,'run/'+name)
    phases=[json.loads((root/f'PHASE_{i}.json').read_text()) for i in (0,1)]
    migration=json.loads((root/'MIGRATION_CHECKS.json').read_text())
    successful=[r for p in phases for r in p['receipts']]+migration['migrated']+migration['retained_old_requests']
    for receipt in successful:
        response=receipt['response']
        cp=response['checkpoint']
        checkpoint=response['anchor']['checkpoint_digest']+'.json'
        state=cp['state_file_sha256']+'.json'
        copy(root/'store/checkpoints'/checkpoint,'evidence/checkpoints/'+checkpoint)
        copy(root/'store/states'/state,'evidence/states/'+state)
        token=digest(receipt['job'])
        copy(root/'store/work'/token/'hia/native_calls.json','evidence/native/'+token+'.json')
    for receipt in migration['negatives']:
        if 'job' in receipt:
            token=digest(receipt['job'])
            source=root/'store/work'/token/'hia/native_calls.json'
            if source.exists():copy(source,'evidence/negative-native/'+token+'.json')
        elif 'request' in receipt:
            copy(Path(receipt['request']['log_dir'])/'native_calls.json','evidence/negative-native/'+receipt['kind']+'.json')
    for name in ('reference-native','migration-reference-native'):
        copy(root/name/'native_calls.json','evidence/'+name+'.json')
    for name in ['RESULT.json','EVENTS.json','EFFECTS.json','BUDGET_GRANTS.json','gui_ready.json','gui_receipt.json',
                 'observe_request_1.json','observe_ack_1.json','state_0.json','state_1.json','state_2.json','gui_result.png',
                 'APP_STDOUT.txt','APP_STDERR.txt','STDOUT.txt','STDERR.txt','native_execution/native_calls.json',
                 'SOURCE_MANIFEST.json','PROTOCOL.json']:
        copy(root/'desktop_executed'/name,'desktop/'+name)
    source_bindings={}
    for name in ('hepta-types','hepta-infer-core','hepta-neuron'):
        manifest=(HERE/'crates'/name/'Cargo.toml').read_text()
        entry=Path(re.search(r'path="([^"]+lib.rs)"',manifest).group(1))
        # Source roots are the three selected real crate src trees, never an owner/private tree.
        for path in entry.parent.rglob('*.rs'):
            source_bindings[name+'/'+str(path.relative_to(entry.parent))]=dict(path=str(path),sha256=sha(path))
    (target/'RUST_SOURCE_BINDINGS.json').write_text(json.dumps(source_bindings,indent=2)+'\n')
    files['RUST_SOURCE_BINDINGS.json']=dict(path='RUST_SOURCE_BINDINGS.json',bytes=(target/'RUST_SOURCE_BINDINGS.json').stat().st_size,sha256=sha(target/'RUST_SOURCE_BINDINGS.json'))
    binary=Path(json.loads((root/'PROTOCOL.json').read_text())['binary'])
    build=dict(schema='hepta.hcsn.growth-runtime.build-receipt.v1',binary=str(binary),binary_sha256=sha(binary),
        command=['cargo','build','--locked','--offline','-p','hcsn-growth-runtime-probe'],
        real_source_adapters=True,stub_dependencies=False,direct_cargo_test_used=False,
        first_resolution_failure='Without Cargo.lock, offline serde =1.0.229 was rejected as yanked. Existing real dependency lock retained; final locked build succeeded.',
        pinned_source_commit='4d328bcbf01400e869a8cb0206411a577e471ec0',
        rust_source_bindings_sha256=sha(target/'RUST_SOURCE_BINDINGS.json'))
    (target/'BUILD_RECEIPT.json').write_text(json.dumps(build,indent=2)+'\n')
    files['BUILD_RECEIPT.json']=dict(path='BUILD_RECEIPT.json',bytes=(target/'BUILD_RECEIPT.json').stat().st_size,sha256=sha(target/'BUILD_RECEIPT.json'))
    manifest=dict(schema='hepta.hcsn.growth-runtime.public-files.v1',copy_mode='explicit allowlist; never recursive owner/private packaging',
        files=sorted(files.values(),key=lambda x:x['path']),total_bytes=sum(f['bytes'] for f in files.values()),
        contains_private_key_material=False,must_exclude=['all private/owner directories','all keys, seeds and credentials','all cargo-home/target caches','raw store/'],
        negative_development_evidence='The initial nearest-even renewal fixture and the first failed GUI launch are retained and not qualified.')
    (target/'PUBLIC_FILES.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=HERE/'hcsn_growth_runtime_20261229_qualified_public.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for item in manifest['files']:
            path=target/item['path']
            assert path.stat().st_size==item['bytes'] and sha(path)==item['sha256']
            z.write(path,item['path'])
        z.write(target/'PUBLIC_FILES.json','PUBLIC_FILES.json')
    receipt=dict(public_root=str(target),allowlisted_files=len(files),total_bytes=manifest['total_bytes'],
        archive=str(archive),archive_bytes=archive.stat().st_size,archive_sha256=sha(archive),
        public_manifest_sha256=sha(target/'PUBLIC_FILES.json'))
    (HERE/'EXPORT_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
