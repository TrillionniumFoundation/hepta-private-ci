"""First-run stdlib qualification for the new complete proposal artifact reader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import traceback

from audit_proposal_sources import (IO_PATH, IO_SHA, ROOT, activate, admit_reader,
    bootstrap, load_module, need, original, own_sources, postcheck)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def full_trace(error):
    return ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
        max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()


class Runner:
    def __init__(self,root,writer,canonical):
        self.root,self.writer,self.canonical=Path(root),writer,canonical
        self.rows=[]
    def save_raw(self,name,raw):
        return self.writer(self.root/name,raw)
    def save(self,name,value):
        return self.save_raw(name,self.canonical(value))
    def check(self,name,function):
        started=time.monotonic()
        try:
            value=function()
        except BaseException as error:
            item=self.save_raw('exceptions/%02d_%s.txt'%(len(self.rows),name),full_trace(error))
            self.rows.append(dict(name=name,passed=False,expected_rejection=False,exception=item,
                                 seconds=time.monotonic()-started))
            raise
        item=self.save('checks/%02d_%s.json'%(len(self.rows),name),value)
        self.rows.append(dict(name=name,passed=True,expected_rejection=False,evidence=item,
                             seconds=time.monotonic()-started))
        return value
    def reject(self,name,function):
        started=time.monotonic()
        try:
            function()
        except ValueError as error:
            item=self.save_raw('exceptions/%02d_%s.txt'%(len(self.rows),name),full_trace(error))
            self.rows.append(dict(name=name,passed=True,expected_rejection=True,exception=item,
                                 seconds=time.monotonic()-started))
            return
        raise AssertionError('Expected exact ValueError rejection: '+name)


def inventory(root):
    files={}
    def walk_error(error):
        raise error
    for base,directories,names in os.walk(root,followlinks=False,onerror=walk_error):
        for name in directories:
            need(stat.S_ISDIR((Path(base)/name).lstat().st_mode),'No symlink/special fixture directory')
        for name in names:
            path=Path(base)/name
            need(stat.S_ISREG(path.lstat().st_mode) and path.stat().st_nlink==1,
                 'Whole single-link original fixture namespace')
            raw=path.read_bytes()
            files[path.relative_to(root).as_posix()]=dict(bytes=len(raw),sha256=sha(raw))
    return dict(files=files,file_count=len(files),total_bytes=sum(x['bytes'] for x in files.values()))


def control_checks(r,gate,source_sha):
    cases=(('qualify_success','qualify-only','success'),('train_success','capability-train','success'),
        ('extra_original','qualify-only','unaccounted'),('long_failure','qualify-only','science_failure'),
        ('postcheck_failure','capability-train','postcheck_failure'),
        ('terminal_fsync_failure','qualify-only','terminal_fsync_failure'))
    positives=[]
    for label,mode,case in cases:
        def run():
            target=r.root/'controls'/label
            target.parent.mkdir(mode=0o700,exist_ok=True)
            command=[sys.executable,'-B',str(ROOT/'control_fixture.py'),'--root',str(target),
                '--mode',mode,'--case',case,'--source-manifest-sha256',source_sha]
            started=time.monotonic()
            completed=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
            r.save_raw('processes/'+label+'.stdout.original.bin',completed.stdout)
            r.save_raw('processes/'+label+'.stderr.original.bin',completed.stderr)
            r.save('processes/'+label+'.status.original.json',dict(returncode=completed.returncode,
                wall_seconds=time.monotonic()-started,command=command,original_process_observed=True))
            need(completed.returncode==(0 if case=='success' else 1),'Actual child process exit status')
            value=json.loads((target/'PROCESS_RESULT.json').read_bytes())
            need(value['passed'] is (case=='success'),'Original mock process result')
            if case=='success':
                checked=gate.verify(target/'audit',source_sha,value['archive_sha256'],completed.returncode)
                positives.append((target,value['archive_sha256']))
            else:
                try:
                    gate.verify(target/'audit',source_sha,value['archive_sha256'],0)
                except ValueError:
                    checked=dict(rejected=True,counterfactual_zero_exit_supplied_for_negative_gate_test=True)
                else:
                    raise ValueError('Failure prefix cannot pass even with adversarial supplied exit zero')
                if case=='science_failure':
                    traces=list((target/'audit').glob('FAILURE_*TRACEBACK.txt'))
                    need(any(b'x'*20000 in p.read_bytes() for p in traces),'Complete untruncated long exception retained')
                if case=='terminal_fsync_failure':
                    need(json.loads((target/'audit'/'TERMINAL.private.json').read_bytes())['passed'] is True
                         and json.loads((target/'audit'/'FINALIZATION_FAILURE.private.json').read_bytes())['passed'] is False,
                         'Original false-success prefix retained and explicitly overridden')
            return dict(case=case,mode=mode,original_exit=completed.returncode,gate=checked,
                        source_environment_bank_and_science_kernels_explicitly_mocked=True)
        r.check('complete_control_'+label,run)
    target,archive_sha=positives[0]
    r.reject('complete_gate_requires_actual_zero_process_exit',
             lambda:gate.verify(target/'audit',source_sha,archive_sha,1))
    altered=r.root/'control_gate_extra'
    shutil.copytree(target/'audit',altered)
    r.writer(altered/'EXTRA_UNTRACKED.json',b'{}\n')
    r.reject('complete_gate_rejects_untracked_output_prefix',
             lambda:gate.verify(altered,source_sha,archive_sha,0))


def run(args):
    started=time.monotonic()
    need(__debug__,'Use ordinary Python; optimization is not part of this qualification')
    bootstrap()
    root=Path(args.output).absolute()
    need(root.resolve()==root and root.parent.is_dir(),'Fresh canonical private output under existing parent')
    root.mkdir(mode=0o700,exist_ok=False)
    words,before,paths=own_sources(args.source_manifest_sha256)
    inherited,ib,ip=admit_reader();words.update(inherited);before.update(ib);paths.update(ip)
    raw,identity=original(IO_PATH,262144)
    need(identity['sha256']==IO_SHA,'Original private-output helper identity')
    words['preservation/law_driver_io.py']=raw
    before['preservation/law_driver_io.py']=identity;paths['preservation/law_driver_io.py']=IO_PATH
    modules=activate(words)
    helpers={}
    for name in ('audit_fixture_io','control_fixture','training_fixture','qualification_fixture',
                 'source_fixture','qualify_components','qualify_schedule','audit_proposal_gate'):
        helpers[name]=load_module(name,ROOT/(name+'.py'),words['auditor/'+name+'.py'])
    r=Runner(root,helpers['audit_fixture_io'].put,helpers['audit_fixture_io'].canonical)
    for name,raw in words.items():
        r.save_raw('source/'+name,raw)
    r.save('SOURCE_IDENTITIES_BEFORE.json',before)
    r.save('REQUEST.private.json',dict(source_manifest_sha256=args.source_manifest_sha256,
        core_snapshot_source_only_path=str(Path(args.core_source_root).absolute()),
        real_bank_or_scientific_results_read=False,scientific_or_ML_code_executed=False,
        original_fixture_outputs_create_only=True))
    failure=None
    try:
        component=helpers['qualify_components']
        component.training_checks(r,modules,helpers['training_fixture'])
        component.qualification_checks(r,modules,helpers['qualification_fixture'])
        component.source_checks(r,modules,helpers['source_fixture'],args.source_manifest_sha256,args.core_source_root)
        component.decision_checks(r,modules)
        component.actual_and_sites(r,modules)
        r.check('new_schedule_1_3_5_batches_with_explicit_kernel_mocks',
            lambda:helpers['qualify_schedule'].qualify(root/'schedule_originals',modules['audit_proposal_schedule']))
        control_checks(r,helpers['audit_proposal_gate'],args.source_manifest_sha256)
        need(len(r.rows)==40 and all(row['passed'] for row in r.rows),'All forty prospective synthetic checks')
    except BaseException as error:
        failure=r.save_raw('UNEXPECTED_FAILURE.original.txt',full_trace(error))
        sys.stderr.write(full_trace(error).decode())
    try:
        r.save('SOURCE_IDENTITIES_AFTER.json',postcheck(paths,before))
    except BaseException as error:
        failure=r.save_raw('SOURCE_POSTCHECK_FAILURE.original.txt',full_trace(error))
        sys.stderr.write(full_trace(error).decode())
    scope=dict(synthetic_only=True,real_bank_media_embedding_checkpoint_or_outcome_read=False,
        ML_library_imported=False,real_loss_gradient_or_training_qualification_claimed=False,
        fixed_component_fixture_sources_admitted=True,
        full_numerical_array_schema_and_stored_arithmetic_exercised=True,
        scope_of_mocked_full_control='New orchestrator/schedule/retention only; numeric/bank/environment kernels mock',
        inherited_full_complete_pass_relabelled=False,platform='POSIX filesystem semantics; no cross-platform execution claim')
    content=dict(schema='natural-proposal-auditor-synthetic-qualification-v1',passed=False,
        finalization_pending=True,source_manifest_sha256=args.source_manifest_sha256,
        source_files=len(words),prospective_checks=40,completed_checks=len(r.rows),checks=r.rows,
        failure=failure,scope=scope,wall_seconds=time.monotonic()-started)
    r.save('QUALIFICATION_CONTENT.private.json',content)
    listing=inventory(root)
    listed=r.save('OUTPUT_INDEX.private.json',listing)
    result=dict(content,passed=failure is None and len(r.rows)==40,finalization_pending=False,
        full_prefix_index=listed,all_original_files_before_terminal_indexed=True,
        successful_original_process_exit_required=True)
    r.save('QUALIFICATION.json',result)
    print(json.dumps({k:result[k] for k in ('schema','passed','completed_checks','source_manifest_sha256')},sort_keys=True))
    return 0 if result['passed'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--core-source-root',required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    return run(parser.parse_args())


if __name__=='__main__':
    raise SystemExit(main())
