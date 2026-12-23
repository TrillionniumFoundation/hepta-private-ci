"""Prospective once control: source stage only until separately authorized to run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
OWN = {'once_inputs.py','once_evidence.py','run_qualification_once.py',
       'PROSPECTIVE_CONTROL.json','CAPACITY_REVIEW_ZH.md'}
BOOTSTRAP = """import hashlib,json,os,runpy,stat,sys
from pathlib import Path
root,plan_path,expected,output=map(str,sys.argv[1:])
assert sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0
raw=Path(plan_path).read_bytes()
assert hashlib.sha256(raw).hexdigest()==expected
plan=json.loads(raw);root=Path(root)
assert root.resolve()==root and len(plan['files'])==81
seen=set()
def failed(error): raise error
for parent,children,names in os.walk(root,followlinks=False,onerror=failed):
    parent=Path(parent)
    assert stat.S_ISDIR(parent.lstat().st_mode)
    assert all(stat.S_ISDIR((parent/d).lstat().st_mode) for d in children)
    for name in names:
        path=parent/name;relative=path.relative_to(root).as_posix()
        assert relative in plan['files'] and path.resolve()==path
        info=path.lstat();assert stat.S_ISREG(info.st_mode) and info.st_nlink==1
        word=path.read_bytes()
        assert {'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}==plan['files'][relative]
        seen.add(relative)
assert seen==set(plan['files'])
target=root/plan['candidate_directory']/'qualify_a16_adapter.py'
sys.path.insert(0,str(target.parent))
sys.argv=[str(target),'--source-manifest-sha256',plan['candidate_manifest_sha256'],'--output',output]
runpy.run_path(str(target),run_name='__main__')
"""


def own_sources(expected):
    if sys.flags.isolated!=1 or not sys.dont_write_bytecode or sys.flags.optimize!=0:
        raise ValueError('Use -I -B, never -O')
    raw=(ROOT/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('External complete once-control source identity')
    manifest=json.loads(raw)
    if manifest['schema']!='a16-once-control-source-v1' or set(manifest['files'])!=OWN:
        raise ValueError('Exact control source namespace')
    words={'SOURCE_MANIFEST.json':raw}
    for name,row in manifest['files'].items():
        path=ROOT/name
        if path.resolve()!=path or not path.is_file() or path.is_symlink():
            raise ValueError('Canonical control source')
        word=path.read_bytes()
        if {'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}!=row:
            raise ValueError('Every control source word pinned')
        words[name]=word
    return words



def process_group_alive(pid, pending, stage):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except BaseException as error:
        pending.append((error, stage))
        return None


def settle_child(p, state, pending):
    """At most one kill and one cleanup wait, sharing one ten-second budget."""
    try:
        leader = p.poll()
    except BaseException as error:
        pending.append((error, 'child-initial-poll'))
        leader = None
    group = process_group_alive(p.pid, pending, 'child-initial-group-probe')
    state['group_alive_before_cleanup'] = group
    if leader is None or group is not False:
        state['cleanup_attempted'] = True
        cleanup_started = time.monotonic_ns()
        deadline = cleanup_started + 10_000_000_000
        state['termination_attempts'] = 1
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException as error:
            pending.append((error, 'single-child-group-kill'))
        state['cleanup_wait_attempted'] = True
        try:
            p.wait(timeout=max(0.0, (deadline-time.monotonic_ns())/1e9))
        except subprocess.TimeoutExpired as error:
            state['cleanup_wait_timed_out'] = True
            pending.append((error, 'single-cleanup-wait-timeout'))
        except BaseException as error:
            pending.append((error, 'single-cleanup-wait-error'))
        group = process_group_alive(p.pid, pending, 'child-post-cleanup-group-probe')
        while group is True and time.monotonic_ns() < deadline:
            try:
                time.sleep(min(0.02, max(0.0, (deadline-time.monotonic_ns())/1e9)))
            except BaseException as error:
                pending.append((error, 'cleanup-group-probe-delay'))
                break
            group = process_group_alive(p.pid, pending, 'child-cleanup-group-probe')
        state['cleanup_elapsed_nanoseconds'] = time.monotonic_ns()-cleanup_started
    try:
        leader = p.poll()
    except BaseException as error:
        pending.append((error, 'child-final-poll'))
        leader = None
    state['actual_exit_code'] = leader
    state['group_alive_after_cleanup'] = group
    state['leader_and_group_absent'] = leader is not None and group is False


def run_child(command, output, io, state, report):
    pending = []
    p = None
    section_started = time.monotonic_ns()
    launched = None
    state.update(schema='a16-qualification-original-child-process-v3', argv=command,
        pid=None, launched=False, launch_attempted=False, actual_exit_code=None,
        timed_out=False, cleanup_attempted=False, cleanup_wait_attempted=False,
        cleanup_wait_timed_out=False, termination_attempts=0,
        cleanup_elapsed_nanoseconds=0, group_alive_after_cleanup=None,
        leader_and_group_absent=True, automatic_retry=False,
        full_stdio_files=dict(stdout='CHILD_STDOUT.original.bin',stderr='CHILD_STDERR.original.bin'),
        actual_neural_or_natural_data_requested=False)
    io.put(output, 'LAUNCH_INTENT.original.json', io.canonical(dict(
        schema='a16-once-child-launch-intent-v1', argv=command,
        candidate_manifest_sha256=io.NEW_SHA, child_timeout_seconds=300,
        cleanup_total_budget_seconds=10, child_launches_max=1, automatic_retry=False)))
    try:
        with (output/'CHILD_STDOUT.original.bin').open('xb') as stdout, \
                (output/'CHILD_STDERR.original.bin').open('xb') as stderr:
            try:
                state['launch_attempted'] = True
                state['leader_and_group_absent'] = False
                launched = time.monotonic_ns()
                p = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                    cwd=output,start_new_session=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
                state.update(pid=p.pid, launched=True, initial_wait_attempted=True)
                try:
                    p.wait(timeout=max(0.0,300-(time.monotonic_ns()-launched)/1e9))
                except subprocess.TimeoutExpired as error:
                    state['timed_out'] = True
                    pending.append((error, 'child-initial-timeout'))
                except BaseException as error:
                    pending.append((error, 'child-initial-wait-error'))
            except BaseException as error:
                pending.append((error, 'child-launch-error'))
            finally:
                if p is not None:
                    try:
                        settle_child(p, state, pending)
                    except BaseException as error:
                        state['leader_and_group_absent'] = False
                        pending.append((error, 'child-settlement-unconfirmed'))
                for stream, name in ((stdout,'stdout'),(stderr,'stderr')):
                    try:
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException as error:
                        pending.append((error, 'child-original-'+name+'-fsync'))
    except BaseException as error:
        pending.append((error, 'child-stdio-open-or-close-error'))
    state['elapsed_nanoseconds'] = time.monotonic_ns()-section_started
    state['child_budget_started_before_Popen'] = launched is not None
    state['launch_to_settlement_nanoseconds'] = None if launched is None else time.monotonic_ns()-launched
    for error, stage in pending:
        report(error, stage)
    io.put(output,'CHILD_PROCESS_RECEIPT.json',io.canonical(state))
    io.need(state['leader_and_group_absent'], 'HOLD: child leader/group absence not established')
    io.need(state['actual_exit_code']==0 and not state['timed_out']
            and not state['cleanup_wait_timed_out'] and not pending,
            'Exactly one real completed qualifier; no process-control exception')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--control-manifest-sha256',required=True)
    args=parser.parse_args()
    own=own_sources(args.control_manifest_sha256)
    sys.path.insert(0,str(ROOT))
    import once_inputs as io
    import once_evidence as evidence
    io.need(Path(io.__file__).resolve()==ROOT/'once_inputs.py'
            and Path(evidence.__file__).resolve()==ROOT/'once_evidence.py','Pinned control import origins')
    os.umask(0o077)
    research=args.research_root.absolute()
    output=args.output.absolute()
    io.need(research.resolve()==research and research.is_dir()
            and output.resolve()==output and not output.exists() and not output.is_symlink(),
            'Canonical original research and new output before mkdir')
    io.need(not output.is_relative_to(research) and not research.is_relative_to(output)
            and not output.is_relative_to(ROOT) and not ROOT.is_relative_to(output),'No source/output overlap')
    output.mkdir(mode=0o700,parents=True)
    started=time.monotonic_ns()
    errors=[];words={};before={};staged={};stage_ids={};child={}
    protocol=io.parse(own['PROSPECTIVE_CONTROL.json'])
    io.need(protocol['candidate_manifest_sha256']==io.NEW_SHA
            and protocol['child_timeout_seconds']==300 and protocol['cleanup_wait_seconds']==10
            and protocol['automatic_retry'] is False,'Fixed single-child control profile')

    def failure(error,stage):
        raw=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        record=dict(stage=stage,type=type(error).__name__,traceback_retained=False)
        errors.append(record)
        try:
            io.put(output,f'CONTROL_FAILURE_{len(errors):02d}.original.txt',raw)
            record['traceback_retained']=True
        except BaseException:
            sys.stderr.buffer.write(raw);traceback.print_exc()
    try:
        for name,word in own.items():
            io.put(output,'controller_source/'+name,word)
        io.put(output,'CONTROL_REQUEST.json',io.canonical(dict(
            schema='a16-qualification-once-request-v3',
            research_root=str(research),candidate_manifest_sha256=io.NEW_SHA,
            control_manifest_sha256=args.control_manifest_sha256,
            candidate_science_execution=False,automatic_retry=False,
            exact_old_unpublished_run_reconstructed=False,
            qualifier_runs_requested=1,actual_model_or_natural_data_requested=False)))
        words,before=io.source_plan(research)
        io.put(output,'ORIGINAL_SOURCE_IDENTITIES_BEFORE.json',io.canonical(before))
        stage=output/'stage'/'research'
        for name,word in words.items():
            io.put(stage,name,word)
            staged[name],stage_ids[name]=io.read(stage/name)
        plan=io.canonical(dict(schema='a16-complete-source-stage-v3',
            candidate_directory=io.CANDIDATE,candidate_manifest_sha256=io.NEW_SHA,
            files={name:io.identity(word) for name,word in words.items()}))
        io.put(output,'STAGED_SOURCE_PLAN.json',plan)
        io.put(output,'STAGED_SOURCE_IDENTITIES_BEFORE.json',io.canonical(stage_ids))
        io.put(output,'QUALIFICATION_BOOTSTRAP.py',BOOTSTRAP.encode())
        command=[sys.executable,'-I','-B',str(output/'QUALIFICATION_BOOTSTRAP.py'),
            str(stage),str(output/'STAGED_SOURCE_PLAN.json'),io.identity(plan)['sha256'],str(output/'child_output')]
        io.put(output,'SOURCE_STAGING_CLOCK.json',io.canonical(dict(
            elapsed_nanoseconds=time.monotonic_ns()-started,
            child_launch_not_yet_attempted=True,includes_control_and_source_reads_and_writes=True)))
        run_child(command,output,io,child,failure)
    except BaseException as error:
        failure(error,'source-stage-or-single-qualification-child')

    quiescent=(not child.get('launch_attempted',False)
               or child.get('leader_and_group_absent') is True)
    if quiescent:
        if words:
            try:
                io.recheck(research,words,before,output)
            except BaseException as error:
                failure(error,'all-original-source-postchecks')
        stage_after={}
        for name,word in staged.items():
            try:
                raw,row=io.read(output/'stage'/'research'/name)
                stage_after[name]=row
                if raw!=word:
                    io.put(output,'changed_stage_sources/'+name,raw)
                io.need(raw==word and row==stage_ids[name],'Every actual child source unchanged')
            except BaseException as error:
                failure(error,'staged-source:'+name)
        try:
            io.put(output,'STAGED_SOURCE_IDENTITIES_AFTER.json',io.canonical(stage_after))
            if staged:
                observed=evidence.inventory(output/'stage'/'research')
                io.need(observed['files']=={n:io.identity(w) for n,w in staged.items()},
                        'Entire staged source namespace unchanged')
            for name,word in own.items():
                io.need(io.read(ROOT/name)[0]==word,'All control source words unchanged')
            io.put(output,'CONTROLLER_SOURCE_POSTCHECK.json',io.canonical(dict(
                passed=True,files={name:io.identity(word) for name,word in own.items()})))
        except BaseException as error:
            failure(error,'control-source-or-stage-namespace-postcheck')
    else:
        failure(RuntimeError('HOLD: process leader/group may still exist; no complete archive or stable postcheck'),
                'unresolved-child-group-retain-raw-prefix')
    audit=None
    if child and not errors and quiescent:
        try:
            audit=evidence.verify_child(output/'child_output',words,child['actual_exit_code'],child['timed_out'])
            io.put(output,'CHILD_COMPLETE_ORIGINALS_CHECK.json',io.canonical(audit))
        except BaseException as error:
            failure(error,'complete-child-originals-gate')
    content=dict(schema='a16-qualification-once-control-content-v3',passed=False,
        verification_passed=not errors and audit is not None,finalization_pending=True,
        candidate_manifest_sha256=io.NEW_SHA,control_manifest_sha256=args.control_manifest_sha256,
        child=child or None,failures=errors,automatic_retry=False,actual_science_replayed=False,
        actual_models_or_natural_data_opened=False,qualifier_child_count=int(child.get('launched',False)),
        elapsed_nanoseconds_before_archive=time.monotonic_ns()-started,
        process_absence_established=quiescent,hold_runtime=not quiescent,
        original_source_files=len(words),actual_staged_source_files=len(staged),
        complete81_source_stage=len(words)==len(staged)==81,
        child300s_budget_excludes_source_stage_and_archive=True,
        native_outer_stdout_stderr_and_status_must_be_retained_separately=True)
    try:
        io.put(output,'CONTROL_CONTENT.private.json',io.canonical(content))
        if not quiescent:
            terminal=dict(schema='a16-qualification-once-control-hold-v3',
                passed=False,finalization_complete=False,hold_runtime=True,
                child=child,failures=errors,complete_archive_not_attempted=True,
                raw_originals_and_live_process_status_must_be_preserved=True)
            io.put(output,'HOLD_RUNTIME.private.json',io.canonical(terminal))
        else:
            archive_started=time.monotonic_ns()
            archive=evidence.archive_all(output)
            terminal=dict(schema='a16-qualification-once-control-terminal-v3',
                passed=not errors and audit is not None,finalization_complete=True,
                archive=archive,archive_phase_nanoseconds=time.monotonic_ns()-archive_started,
                outer_elapsed_nanoseconds_through_archive=time.monotonic_ns()-started,
                process_absence_established=True,hold_runtime=False,
                actual_native_outer_exit0_required=True,
                no_failure_override='FINALIZATION_FAILURE.private.json',
                child_real_exit_code=child.get('actual_exit_code'),
                original_source_qualification_cases=0 if audit is None else audit['cases'],
                candidate_manifest_sha256=io.NEW_SHA,control_manifest_sha256=args.control_manifest_sha256,
                outer_originals_only_not_a_new_actual_a16_pass=True)
            io.put(output,'CONTROL_TERMINAL.json',io.canonical(terminal))
    except BaseException as error:
        failure(error,'complete-outer-artifact-finalization')
        terminal=dict(passed=False,finalization_complete=False,failures=errors,
            hold_runtime=not quiescent,raw_complete_or_partial_originals_not_deleted=True)
        try:
            io.put(output,'FINALIZATION_FAILURE.private.json',io.canonical(terminal))
        except BaseException:
            traceback.print_exc()
    print(json.dumps(terminal,sort_keys=True))
    return 0 if terminal['passed'] and terminal['finalization_complete'] else 1


if __name__=='__main__':
    raise SystemExit(main())
