"""Focused output-path admission tests; no bank/media/scientific reader runs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

from audit_proposal_sources import (ROOT, IO_PATH, IO_SHA, bootstrap, own_sources,
                                    admit_reader, original, load_module, postcheck, need)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(root):
    result={}
    def onerror(error):
        raise error
    for base,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
        for name in sorted(dirs+files):
            path=Path(base)/name;info=path.lstat()
            key=path.relative_to(root).as_posix()
            result[key]=dict(mode=info.st_mode,bytes=info.st_size,mtime_ns=info.st_mtime_ns,
                sha256=sha(path.read_bytes()) if path.is_file() else None)
    return result


def run(args):
    root=Path(args.output).absolute()
    need(root.resolve()==root and not root.exists(),'Fresh canonical private focused-qualification directory')
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    io=bootstrap()
    words,before,paths=own_sources(args.source_manifest_sha256)
    inherited,ib,ip=admit_reader();words.update(inherited);before.update(ib);paths.update(ip)
    raw,identity=original(IO_PATH,262144);need(identity['sha256']==IO_SHA,'Fixed output helper')
    words['preservation/law_driver_io.py']=raw;before['preservation/law_driver_io.py']=identity
    paths['preservation/law_driver_io.py']=IO_PATH
    helper=load_module('audit_fixture_io',ROOT/'audit_fixture_io.py',words['auditor/audit_fixture_io.py'])
    main=load_module('audit_proposal',ROOT/'audit_proposal.py',words['auditor/audit_proposal.py'])
    def save(name,value):
        return helper.put(root/name,helper.canonical(value))
    for name,raw in words.items():
        helper.put(root/'source'/name,raw)
    save('SOURCE_IDENTITIES_BEFORE.json',before)
    bank=root/'synthetic_bank';bank.mkdir(mode=0o700)
    helper.put(bank/'BANK_SENTINEL.bin',b'SYNTHETIC BANK, NOT THE ORIGINAL 295-FILE BANK')
    helper.put(bank/'nested'/'INPUT_SENTINEL.bin',b'SYNTHETIC IMMUTABLE INPUT')
    originals=[]
    for name in ('archive','config','build'):
        path=root/('dummy_'+name+'.bin');helper.put(path,b'SYNTHETIC NO SEMANTIC READ');originals.append(path)
    alias=root/'parent_alias';alias.symlink_to(bank,target_is_directory=True)
    leaf=root/'dangling_leaf';leaf.symlink_to(root/'nonexistent_target')
    existing=root/'existing_directory';existing.mkdir(mode=0o700)
    helper.put(existing/'KEEP.bin',b'UNCHANGED')
    existing_file=root/'existing_file';helper.put(existing_file,b'UNCHANGED')
    candidates=(('inside_bank',bank/'new_audit',False),('equal_bank',bank,False),
        ('parent_symlink',alias/'new_audit',False),('dangling_leaf_symlink',leaf,False),
        ('existing_directory',existing,False),('existing_regular_file',existing_file,False),
        ('fresh_outside',root/'fresh_outside',True))
    original_constructor=io.PrivateOutput
    rows=[]
    class AdmissionReached(Exception):
        pass
    try:
        for label,destination,allowed in candidates:
            calls=[];bank_before=snapshot(bank)
            def sentinel(path,inputs):
                calls.append(str(path))
                original_constructor(path,inputs)
                raise AdmissionReached('Output admitted; stopped before REQUEST, sources, bank or science reads')
            io.PrivateOutput=sentinel
            arguments=argparse.Namespace(output=destination,bank_root=bank,
                archive=originals[0],config=originals[1],build=originals[2],
                archive_sha256='0'*64,build_sha256='0'*64,source_manifest_sha256=args.source_manifest_sha256)
            observed=None
            try:
                main.run(arguments)
            except (ValueError,AdmissionReached) as error:
                observed=type(error).__name__
                helper.put(root/'exceptions'/(label+'.original.txt'),
                    ''.join(traceback.TracebackException.from_exception(error,capture_locals=False).format()).encode())
            finally:
                io.PrivateOutput=original_constructor
            bank_after=snapshot(bank)
            need(bank_before==bank_after,'Every synthetic bank name, byte and mtime unchanged')
            need(observed==('AdmissionReached' if allowed else 'ValueError')
                 and len(calls)==int(allowed),'Forbidden path rejected before even entering output constructor')
            if allowed:
                need(destination.is_dir() and list(destination.iterdir())==[],
                     'Admitted outside path reaches real create-only constructor, stops before writes')
            elif label in ('inside_bank','parent_symlink'):
                need(not destination.exists(),'Forbidden nested output was never created')
            row=dict(name=label,passed=True,allowed=allowed,exception=observed,
                real_output_constructor_calls=len(calls),original_bank_namespace_and_bytes_unchanged=True,
                source_or_REQUEST_writes_attempted=False,bank_before=bank_before,bank_after=bank_after)
            save('cases/'+label+'.json',row);rows.append(row)
    finally:
        io.PrivateOutput=original_constructor
    save('SOURCE_IDENTITIES_AFTER.json',postcheck(paths,before))
    files={};directories=[]
    def walk_error(error):
        raise error
    for base,dirs,names in os.walk(root,followlinks=False,onerror=walk_error):
        for name in sorted(dirs+names):
            path=Path(base)/name;relative=path.relative_to(root).as_posix()
            if path.is_symlink():
                raw=os.readlink(os.fsencode(path))
                files[relative]=dict(kind='symlink',bytes=len(raw),sha256=sha(raw),target=raw.decode())
            elif path.is_dir():
                directories.append(relative)
            else:
                raw=path.read_bytes()
                files[relative]=dict(kind='regular',bytes=len(raw),sha256=sha(raw))
    index=save('OUTPUT_INDEX.private.json',dict(files=files,directories=sorted(directories),
        includes_original_symlink_words=True,excludes_this_index_and_later_qualification=True))
    result=dict(schema='natural-proposal-auditor-output-admission-qualification-v1',passed=len(rows)==7,
        focused_checks=7,source_manifest_sha256=args.source_manifest_sha256,checks=rows,
        runtime_modules_executed_only_until_output_constructor=True,
        real_bank_or_media_or_scientific_results_read=False,ML_imported=False,
        full_40_check_execution_repeated=False,
        prior_full_40_source_manifest_sha256='f81045a6891db4c139dbc80d5f5d5171252158d2fac6af94cf3303699ccff06d',
        all_source_identity_postchecks_passed=True,source_snapshot_files=len(words),
        full_prefix_index=index,successful_original_process_exit_required=True,
        platform='POSIX symlink and create-only path semantics only')
    save('QUALIFICATION.json',result)
    print(json.dumps({k:result[k] for k in ('schema','passed','focused_checks','source_manifest_sha256')},sort_keys=True))
    return 0 if result['passed'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    return run(parser.parse_args())


if __name__=='__main__':
    raise SystemExit(main())
