"""Relocate the qualified V1 runtime without substituting newer production code."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

EXPECTED_PUBLIC_MANIFEST='fc762adaf6cd816e7bc6fb8b134874c3ae5f734c10e98114d1a5a036e54c673f'
CRATES=('hepta-types','hepta-infer-core','hepta-neuron')
sys.dont_write_bytecode=True


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())
def write(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def check(args):
    public=args.qualification_root
    if sha(public/'PUBLIC_FILES.json')!=EXPECTED_PUBLIC_MANIFEST:
        raise ValueError('This entry requires the exact qualified public V1 manifest')
    declared={item['path']:item for item in read(public/'PUBLIC_FILES.json')['files']}
    needed=['RUST_SOURCE_BINDINGS.json','run/BINDINGS.json','run/PROTOCOL.json','run/RAW_CASES.json']
    needed += [n for n in declared if n.startswith('source/') or n.startswith('run/models/')]
    for name in needed:
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('invalid public file name')
        item=declared[name];path=public/relative
        if path.stat().st_size!=item['bytes'] or sha(path)!=item['sha256']:raise ValueError('qualified public content mismatch: '+name)
    source_bindings=read(public/'RUST_SOURCE_BINDINGS.json')
    paths={}
    for name,item in source_bindings.items():
        crate,relative=name.split('/',1)
        if crate not in CRATES or '..' in Path(relative).parts:raise ValueError('invalid Rust binding')
        path=args.repo_root/'codex-rs'/crate/'src'/relative
        if not path.is_file() or path.is_symlink() or sha(path)!=item['sha256']:
            raise ValueError('RUST_SOURCE_BINDINGS mismatch; newer/unbound source refused: '+name)
        paths[name]=path
    for crate in CRATES:
        declared_files={n.split('/',1)[1] for n in source_bindings if n.startswith(crate+'/')}
        actual_files={p.relative_to(args.repo_root/'codex-rs'/crate/'src').as_posix() for p in (args.repo_root/'codex-rs'/crate/'src').rglob('*.rs')}
        if declared_files!=actual_files:raise ValueError('unbound added/missing Rust source: '+crate)
    bindings=read(public/'run/BINDINGS.json')
    for name,digest in bindings['frozen_source_sha256'].items():
        path=args.original_stem_root/name
        if not path.is_file() or path.is_symlink() or sha(path)!=digest:raise ValueError('frozen stem source mismatch: '+name)
    for name,digest in bindings['native_sha256'].items():
        path=args.hcsn_native/name
        if not path.is_file() or path.is_symlink() or sha(path)!=digest:raise ValueError('qualified HIA V1 artifact mismatch: '+name)
    return declared,paths,bindings,dict(schema='hepta.hcsn.growth-runtime.portable-binding.v1',
        passed=True,qualified_public_manifest_sha256=EXPECTED_PUBLIC_MANIFEST,
        rust_bindings_sha256=sha(public/'RUST_SOURCE_BINDINGS.json'),rust_files=len(paths),
        rust_source_bytes=sum(p.stat().st_size for p in paths.values()),
        repo_root=str(args.repo_root),original_stem_root=str(args.original_stem_root),hcsn_native=str(args.hcsn_native),
        frozen_source_files=len(bindings['frozen_source_sha256']),native_sha256=bindings['native_sha256'],
        new_production_source_substitution=False,private_owner_state_read=False)


def main(args):
    declared,rust,bindings,binding_review=check(args)
    if args.check_only:
        print(json.dumps(binding_review,indent=2));return 0
    root=args.output_root;root.mkdir(parents=True,exist_ok=False)
    source=root/'source';source.mkdir();adapter=root/'adapter';adapter.mkdir()
    frozen_import=root/'frozen_import';frozen=frozen_import/'tools/hcsn/stem_cell_20261229';frozen.mkdir(parents=True)
    native=root/'native';native.mkdir();run=root/'run';run.mkdir()
    for name in bindings['frozen_source_sha256']:shutil.copyfile(args.original_stem_root/name,frozen/name)
    for name in bindings['native_sha256']:shutil.copyfile(args.hcsn_native/name,native/name)
    for name in declared:
        if name.startswith('source/'):
            relative=Path(name).relative_to('source')
            target=(source if relative.suffix=='.py' else adapter)/relative
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(args.qualification_root/name,target)
        elif name.startswith('run/models/'):
            target=run/Path(name).relative_to('run');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(args.qualification_root/name,target)
    for name,path in rust.items():
        crate,relative=name.split('/',1);target=adapter/'crates'/crate/'src'/relative
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    # These adapters only relocate [lib]. The actual crate .rs bytes are unchanged.
    for crate in CRATES:
        path=adapter/'crates'/crate/'Cargo.toml';text=path.read_text()
        text,count=re.subn(r'path="[^"]+/src/lib.rs"','path="src/lib.rs"',text)
        if count!=1:raise ValueError('unexpected qualified lib adapter: '+crate)
        path.write_text(text)
    binding_review['copied_rust_files_reverified']=all(sha(adapter/'crates'/name.split('/',1)[0]/'src'/name.split('/',1)[1])==read(args.qualification_root/'RUST_SOURCE_BINDINGS.json')[name]['sha256'] for name in rust)
    write(root/'BINDING_REVIEW.json',binding_review)
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1'}
    cargo=Path(args.cargo).resolve()
    env['PATH']=str(cargo.parent)+os.pathsep+env.get('PATH','')
    if args.cargo_home:env['CARGO_HOME']=str(args.cargo_home)
    target=root/'target'
    env['CARGO_TARGET_DIR']=str(target)
    commands=[]
    def execute(argv,label,cwd=None):
        started=time.monotonic_ns()
        with (root/(label+'.stdout')).open('w') as stdout,(root/(label+'.stderr')).open('w') as stderr:
            process=subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=stdout,stderr=stderr)
        item=dict(label=label,argv=[str(x) for x in argv],cwd=str(cwd) if cwd else None,
            returncode=process.returncode,elapsed_ns=time.monotonic_ns()-started,
            stdout_sha256=sha(root/(label+'.stdout')),stderr_sha256=sha(root/(label+'.stderr')))
        commands.append(item);write(root/'COMMANDS.json',commands)
        print(json.dumps(dict(completed=label,returncode=process.returncode)),flush=True)
        if process.returncode:raise RuntimeError('replay command failed: '+label+'; see retained stdout/stderr')
    execute([cargo,'build','--locked','--offline','-p','hcsn-growth-runtime-probe'],'build',adapter)
    binary=target/'debug/hcsn-growth-runtime-probe'
    bindings['frozen_repository']=str(frozen_import)
    bindings['native_artifact']=str(native)
    bindings['worker_path']=str(source/'hia_worker.py')
    write(run/'BINDINGS.json',bindings)
    shutil.copyfile(args.qualification_root/'run/RAW_CASES.json',run/'RAW_CASES.json')
    protocol=read(args.qualification_root/'run/PROTOCOL.json')
    protocol.update(bindings_sha256=sha(run/'BINDINGS.json'),raw_cases_sha256=sha(run/'RAW_CASES.json'),
        binary=str(binary),binary_sha256=sha(binary),source_sha256={p.name:sha(p) for p in source.glob('*.py')},
        replay_parent_protocol_sha256=sha(args.qualification_root/'run/PROTOCOL.json'),
        replay_binding_review_sha256=sha(root/'BINDING_REVIEW.json'),
        replay_scope='relocated exact qualified V1 source/model/native artifacts; paths and binary identity rebound explicitly')
    write(run/'PROTOCOL.json',protocol)
    execute([sys.executable,'-B',source/'phase.py',run,'0'],'phase_0')
    execute([sys.executable,'-B',source/'phase.py',run,'1',sha(run/'PHASE_0.json')],'phase_1')
    execute([sys.executable,'-B',source/'verify.py',run],'verify')
    execute([sys.executable,'-B',source/'migration_checks.py',run],'migration')
    result=read(run/'RESULT.json');migration=read(run/'MIGRATION_CHECKS.json')
    receipt=dict(schema='hepta.hcsn.growth-runtime.portable-replay.v1',passed=True,
        original_public_manifest_sha256=EXPECTED_PUBLIC_MANIFEST,rust_binding_review_sha256=sha(root/'BINDING_REVIEW.json'),
        result_sha256=sha(run/'RESULT.json'),migration_checks_sha256=sha(run/'MIGRATION_CHECKS.json'),
        binary_sha256=sha(binary),runtime_protocol_sha256=sha(run/'PROTOCOL.json'),commands_sha256=sha(root/'COMMANDS.json'),
        optimizer_steps=0,backward_calls=0,direct_cargo_test_used=False,stub_dependencies=False,
        actual_main_events=sum(read(run/f'PHASE_{i}.json')['events_consumed'] for i in (0,1)),
        migrated_events=len(migration['migrated']),retained_old_requests=len(migration['retained_old_requests']),
        negative_cases=len(migration['negatives']),result=result)
    write(root/'REPLAY_RESULT.json',receipt)
    print(json.dumps({k:v for k,v in receipt.items() if k!='result'},indent=2))
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root',type=Path,required=True,help='Root with exact bound codex-rs/{three crates}/src; current main is not substituted')
    parser.add_argument('--original-stem-root',type=Path,required=True,help='Directory containing the exact 17 frozen Python stem modules')
    parser.add_argument('--hcsn-native',type=Path,required=True,help='Directory containing the exact qualified V1 ELF, Core JSON and build JSON')
    parser.add_argument('--qualification-root',type=Path,required=True,help='Original qualified public V1 directory, verified by its immutable manifest')
    parser.add_argument('--output-root',type=Path,required=True,help='New empty/nonexistent output directory for relocated build and actual replay')
    parser.add_argument('--cargo',default=shutil.which('cargo') or 'cargo')
    parser.add_argument('--cargo-home',type=Path,help='Existing real Cargo registry cache; --locked --offline is mandatory')
    parser.add_argument('--check-only',action='store_true',help='Validate all explicit dependencies without creating output or building')
    args=parser.parse_args()
    for key in ('repo_root','original_stem_root','hcsn_native','qualification_root','output_root'):
        setattr(args,key,getattr(args,key).resolve())
    try:raise SystemExit(main(args))
    except Exception as error:
        print(json.dumps(dict(passed=False,error_type=type(error).__name__,error=str(error))),file=sys.stderr)
        raise SystemExit(1)
