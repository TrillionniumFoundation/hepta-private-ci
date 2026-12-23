"""Process-isolated control-flow fixtures with explicitly mocked science kernels."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

from audit_fixture_io import canonical, put
from audit_proposal_sources import (activate, admit_reader, bootstrap, load_module,
                                    own_sources, ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def archive_fixture(path, extra):
    report = dict(completed=True, completed_file_count=int(extra), completed_file_bytes=1 if extra else 0)
    bodies = {'verification.json':canonical(report)}
    if extra:
        bodies['UNACCOUNTED_SYNTHETIC.bin'] = b'x'
    listing = dict(schema='natural-phase-artifact-manifest-v1',
        files=[dict(name=name,bytes=len(raw),sha256=sha(raw)) for name,raw in sorted(bodies.items())],
        verification_sha256=sha(bodies['verification.json']),
        bytes_before_manifest=sum(map(len,bodies.values())), count_before_manifest=len(bodies),
        partial_files_require_directory_collection=True)
    bodies['ARTIFACT_MANIFEST.json'] = canonical(listing)
    class NonSeek:
        def __init__(self, stream):
            self.stream = stream
        def tell(self):
            return self.stream.tell()
        def seek(self, *_args):
            raise OSError('The original contract is a non-seekable stored ZIP')
        def write(self, raw):
            return self.stream.write(raw)
        def flush(self):
            return self.stream.flush()
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,'wb') as stream:
        with zipfile.ZipFile(NonSeek(stream),'w',compression=zipfile.ZIP_STORED) as archive:
            for name, raw in sorted(bodies.items()):
                item = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                item.create_system, item.external_attr = 3, (stat.S_IFREG|0o600)<<16
                archive.writestr(item,raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(Path(path).read_bytes())


@contextmanager
def replacements(rows):
    old = [(owner,key,getattr(owner,key)) for owner,key,_ in rows]
    try:
        for owner,key,value in rows:
            setattr(owner,key,value)
        yield
    finally:
        for owner,key,value in reversed(old):
            setattr(owner,key,value)


def run_case(root, mode, case, source_sha):
    root = Path(root).absolute()
    root.mkdir(mode=0o700, exist_ok=False)
    scope = dict(schema='natural-proposal-auditor-control-fixture-v1', synthetic=True,
        case=case, mode=mode, actual_science_or_real_bank_read=False,
        mocked_kernels=['bind_sources','verify_execution','run_schedule','BankAudit'],
        original_Bundle_full_CRC_hash_manifest_and_new_orchestrator_gate_are_real=True,
        internal_pass_not_evidence_of_any_real_source_environment_bank_or_numerical_qualification=True)
    put(root/'MOCK_CONTROL_SCOPE.json', canonical(scope))
    io = bootstrap()
    words, _identities, _paths = own_sources(source_sha)
    inherited, _ii, _ip = admit_reader()
    words.update(inherited)
    modules = activate(words)
    main = load_module('audit_proposal',ROOT/'audit_proposal.py',words['auditor/audit_proposal.py'])
    archive_sha = archive_fixture(root/'synthetic_original.zip',case == 'unaccounted')
    config_raw, build_raw = canonical(dict(mode=mode,synthetic=True)), canonical(dict(synthetic=True))
    put(root/'MOCK_CONFIG.json',config_raw)
    put(root/'MOCK_BUILD.json',build_raw)
    def binding(_bundle,_config,_build,_build_sha,_reader_sha):
        return dict(mode=mode), dict(synthetic_control_kernel_mocks=True)
    def execution(_bundle,_config,_report,_binding):
        return dict(synthetic_control_kernel_mocks=True,report_fields_checked=[])
    def schedule(_bundle,_config,_report,_bank,_qualification):
        if case == 'science_failure':
            raise ValueError('SYNTHETIC COMPLETE LONG FAILURE: '+('x'*20000))
        return dict(synthetic_control_kernel_mocks=True,
            report_fields_checked=['completed','completed_file_count','completed_file_bytes'],
            loss_qualification=dict(qualified_case_counts=dict(mock_only=0)))
    class Bank:
        def __init__(self,_root,mode):
            if mode != 'pilot':
                raise ValueError('Train-only inherited reader restriction required')
            self.admission = dict(synthetic_control_mock=True)
        def postcheck(self):
            if case == 'postcheck_failure':
                raise OSError('SYNTHETIC inaccessible bank after semantic phase')
            return dict(synthetic_control_mock=True,unchanged=True)
    patches = [(modules['audit_proposal_bindings'],'bind_sources',binding),
        (modules['audit_proposal_execution'],'verify_execution',execution),
        (modules['audit_proposal_schedule'],'run_schedule',schedule),
        (modules['audit_bank'],'BankAudit',Bank)]
    if case == 'terminal_fsync_failure':
        old_write = io.PrivateOutput.write
        def failing_write(self,name,raw,cap=4194304):
            item = old_write(self,name,raw,cap)
            if name == 'TERMINAL.private.json':
                raise OSError('SYNTHETIC post-write durability failure; original terminal retained')
            return item
        patches.append((io.PrivateOutput,'write',failing_write))
    args = argparse.Namespace(output=root/'audit',archive=root/'synthetic_original.zip',
        archive_sha256=archive_sha,config=root/'MOCK_CONFIG.json',build=root/'MOCK_BUILD.json',
        build_sha256=sha(build_raw),bank_root=root/'SYNTHETIC_BANK_DOES_NOT_EXIST',
        source_manifest_sha256=source_sha)
    with replacements(patches):
        result = main.run(args)
    put(root/'PROCESS_RESULT.json',canonical(dict(passed=result['passed'],
        finalization_complete=result.get('finalization_complete'),archive_sha256=archive_sha,
        expected_success=case=='success', mock_only=True)))
    print(json.dumps(dict(passed=result['passed'],case=case,mode=mode,mock_only=True),sort_keys=True))
    return 0 if result['passed'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True)
    parser.add_argument('--mode',choices=('qualify-only','capability-train'),required=True)
    parser.add_argument('--case',choices=('success','unaccounted','science_failure',
        'postcheck_failure','terminal_fsync_failure'),required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    args=parser.parse_args()
    return run_case(args.root,args.mode,args.case,args.source_manifest_sha256)


if __name__ == '__main__':
    raise SystemExit(main())
