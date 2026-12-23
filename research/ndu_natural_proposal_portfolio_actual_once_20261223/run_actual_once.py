"""Single fixed five-checkpoint postprocessor plus its separately executed original-output gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parent
OWN={'once_inputs.py','actual_input_binding.py','actual_process.py','actual_artifact.py',
     'run_actual_once.py','PROSPECTIVE_CONTROL.json','README_ZH.md'}
BOOTSTRAP="""import hashlib,json,os,runpy,stat,sys
from pathlib import Path
root,plan_path,expected,role,*arguments=sys.argv[1:]
assert sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0
raw=Path(plan_path).read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
plan=json.loads(raw);root=Path(root)
assert root.resolve()==root and len(plan['files'])==81 and role in ('driver','gate')
seen=set()
def failed(error): raise error
for parent,children,names in os.walk(root,followlinks=False,onerror=failed):
    parent=Path(parent);assert stat.S_ISDIR(parent.lstat().st_mode)
    assert all(stat.S_ISDIR((parent/d).lstat().st_mode) for d in children)
    for name in names:
        path=parent/name;relative=path.relative_to(root).as_posix()
        assert relative in plan['files'] and path.resolve()==path
        info=path.lstat();assert stat.S_ISREG(info.st_mode) and info.st_nlink==1
        word=path.read_bytes()
        assert {'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}==plan['files'][relative]
        seen.add(relative)
assert seen==set(plan['files'])
target=root/plan['candidate_directory']/('a16_driver.py' if role=='driver' else 'a16_gate.py')
sys.path.insert(0,str(target.parent))
sys.argv=[str(target),*arguments]
runpy.run_path(str(target),run_name='__main__')
"""

def own_sources(expected):
    if sys.flags.isolated!=1 or not sys.dont_write_bytecode or sys.flags.optimize!=0:
        raise ValueError('Use -I -B, never -O')
    raw=(ROOT/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('External exact actual-control source pin')
    manifest=json.loads(raw)
    if manifest['schema']!='a16-actual-once-control-source-v1' or set(manifest['files'])!=OWN:
        raise ValueError('Complete actual-control source namespace')
    words={'SOURCE_MANIFEST.json':raw}
    for name,row in manifest['files'].items():
        path=ROOT/name
        if path.resolve()!=path or not path.is_file() or path.is_symlink():
            raise ValueError('Canonical actual-control source')
        word=path.read_bytes()
        if {'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}!=row:
            raise ValueError('Every actual-control source word pinned')
        words[name]=word
    return words

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ('research-root','inputs','input-preparation-receipt','qualification-root','qualification-native-record','output'):
        parser.add_argument('--'+flag,type=Path,required=True)
    parser.add_argument('--control-manifest-sha256',required=True)
    args=parser.parse_args()
    own=own_sources(args.control_manifest_sha256)
    sys.path.insert(0,str(ROOT))
    import once_inputs as io
    import actual_input_binding as inputs
    import actual_process as process
    import actual_artifact as artifact
    for module in (io,inputs,process,artifact):
        io.need(Path(module.__file__).resolve()==ROOT/(module.__name__+'.py'),'Pinned control module origin')
    os.umask(0o077)
    research=args.research_root.absolute();output=args.output.absolute()
    raw,observed=io.read(args.inputs,65536)
    io.need(observed['sha256']==inputs.INPUT_SHA,'Exact actual specification before mkdir')
    spec=io.parse(raw)
    originals=[research,ROOT,Path(spec['audit_root']),args.inputs,args.input_preparation_receipt,
               args.qualification_root,args.qualification_native_record,Path(spec['archive']['path'])]
    originals += [Path(spec[n]['path']) for n in inputs.EXTERNAL]
    io.need(research.resolve()==research and research.is_dir() and output.resolve()==output
            and not output.exists() and not output.is_symlink(),'Canonical sources and new private output')
    io.need(all(not output.is_relative_to(p.absolute()) and not p.absolute().is_relative_to(output)
                for p in originals),'No output/original overlap before mkdir')
    output.mkdir(mode=0o700,parents=True)
    started=time.monotonic_ns()
    errors=[];words={};before={};staged={};stage_ids={};binding=None
    driver={};gate={};snapshot=None;audit=None

    def failure(error,stage):
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        row=dict(stage=stage,type=type(error).__name__,traceback_retained=False)
        errors.append(row)
        try:
            io.put(output,f'CONTROL_FAILURE_{len(errors):02d}.original.txt',full)
            row['traceback_retained']=True
        except BaseException:
            sys.stderr.buffer.write(full);traceback.print_exc()
    try:
        protocol=io.parse(own['PROSPECTIVE_CONTROL.json'])
        io.need(protocol['candidate_manifest_sha256']==io.NEW_SHA
                and protocol['input_specification_sha256']==inputs.INPUT_SHA
                and protocol['driver_timeout_seconds']==protocol['gate_timeout_seconds']==300
                and protocol['driver_runs_max']==protocol['gate_runs_max']==1
                and protocol['automatic_retry'] is False,'Fixed actual once profile')
        for name,word in own.items():
            io.put(output,'controller_source/'+name,word)
        io.put(output,'ACTUAL_REQUEST.private.json',io.canonical(dict(
            schema='a16-actual-five-graph-once-request-v1',
            source_manifest_sha256=io.NEW_SHA,input_specification_sha256=inputs.INPUT_SHA,
            control_manifest_sha256=args.control_manifest_sha256,
            expected_stages=list(inputs.STAGES),driver_runs_max=1,gate_runs_max=1,
            automatic_retry=False,original_neural_training_or_bank_replay_requested=False,
            new_fixed_model_postprocessing_requested=True,select_a_new_checkpoint=False)))
        binding=inputs.bind_inputs(args.inputs,args.input_preparation_receipt,
                                  args.qualification_root,args.qualification_native_record)
        io.put(output,'INPUT_SPECIFICATION.original.json',binding['spec_raw'])
        io.put(output,'INPUT_PREPARATION_RECEIPT.original.json',binding['preparation_raw'])
        io.put(output,'PRIOR_QUALIFICATION_BINDING.json',io.canonical(binding['qualification']))
        for key,path in (('QUALIFICATION_TERMINAL',args.qualification_root/'CONTROL_TERMINAL.json'),
                         ('QUALIFICATION_NATIVE_STATUS',args.qualification_native_record)):
            io.put(output,'prerequisite/'+key+'.original.json',io.read(path,4096)[0])
        io.put(output,'ORIGINAL_INPUT_IDENTITIES_BEFORE.json',io.canonical(binding['before']))
        words,before=io.source_plan(research)
        io.put(output,'ORIGINAL_SOURCE_IDENTITIES_BEFORE.json',io.canonical(before))
        stage=output/'stage'/'research'
        for name,word in words.items():
            io.put(stage,name,word)
            staged[name],stage_ids[name]=io.read(stage/name)
        plan=io.canonical(dict(schema='a16-actual-complete-source-stage-v1',
            candidate_directory=io.CANDIDATE,candidate_manifest_sha256=io.NEW_SHA,
            files={name:io.identity(word) for name,word in words.items()}))
        io.put(output,'STAGED_SOURCE_PLAN.json',plan)
        io.put(output,'STAGED_SOURCE_IDENTITIES_BEFORE.json',io.canonical(stage_ids))
        io.put(output,'POSTPROCESS_BOOTSTRAP.py',BOOTSTRAP.encode())
        common=[sys.executable,'-I','-B',str(output/'POSTPROCESS_BOOTSTRAP.py'),
                str(stage),str(output/'STAGED_SOURCE_PLAN.json'),io.identity(plan)['sha256']]
        driver_command=common+['driver','--inputs',str(args.inputs.absolute()),
            '--inputs-sha256',inputs.INPUT_SHA,'--source-manifest-sha256',io.NEW_SHA,
            '--output',str(output/'driver_output')]
        io.put(output,'PRELAUNCH_CLOCK.json',io.canonical(dict(
            elapsed_nanoseconds=time.monotonic_ns()-started,children_not_yet_launched=True,
            excludes_first_outer_source_and_spec_prechecks_before_output_creation=True)))
        (output/'driver_process').mkdir(mode=0o700)
        process.run_child(driver_command,output/'driver_process',io,driver,failure,'driver')
        snapshot=artifact.driver_snapshot(output/'driver_output')
        io.put(output,'DRIVER_OUTPUT_BEFORE_GATE.json',io.canonical(snapshot['inventory']))
        gate_command=common+['gate','--output',str(output/'driver_output'),
            '--source-manifest-sha256',io.NEW_SHA,'--inputs-sha256',inputs.INPUT_SHA,
            '--terminal-sha256',snapshot['terminal_sha256'],
            '--original-process-exit-code',str(driver['actual_exit_code'])]
        (output/'gate_process').mkdir(mode=0o700)
        process.run_child(gate_command,output/'gate_process',io,gate,failure,'gate')
        audit=artifact.verify_completed(output/'driver_output',snapshot,
            output/'driver_process'/'CHILD_STDOUT.original.bin',
            output/'gate_process'/'CHILD_STDOUT.original.bin',driver,gate)
        io.put(output,'ACTUAL_COMPLETE_ORIGINALS_CHECK.json',io.canonical(audit))
    except BaseException as error:
        failure(error,'source-input-admission-driver-or-independent-gate')

    quiescent=all(not state.get('launch_attempted',False)
                  or state.get('leader_and_group_absent') is True for state in (driver,gate))
    input_postcheck=None
    if quiescent:
        if binding is not None:
            try:
                input_postcheck=inputs.recheck_inputs(binding,output)
            except BaseException as error:
                failure(error,'all-original-input-postchecks')
        if words:
            try:
                io.recheck(research,words,before,output)
            except BaseException as error:
                failure(error,'all-original-source-postchecks')
        stage_after={}
        for name,word in staged.items():
            try:
                current,row=io.read(output/'stage'/'research'/name)
                stage_after[name]=row
                if current!=word:
                    io.put(output,'changed_stage_sources/'+name,current)
                io.need(current==word and row==stage_ids[name],'Every staged source word unchanged')
            except BaseException as error:
                failure(error,'staged-source:'+name)
        try:
            io.put(output,'STAGED_SOURCE_IDENTITIES_AFTER.json',io.canonical(stage_after))
            if staged:
                io.need(artifact.inventory(output/'stage'/'research')['files']
                        =={n:io.identity(w) for n,w in staged.items()},'Whole staged source namespace unchanged')
            for name,word in own.items():
                io.need(io.read(ROOT/name)[0]==word,'Every actual controller source word unchanged')
            io.put(output,'CONTROLLER_SOURCE_POSTCHECK.json',io.canonical(dict(
                passed=True,files={n:io.identity(w) for n,w in own.items()})))
        except BaseException as error:
            failure(error,'controller-source-or-stage-namespace-postcheck')
    else:
        failure(RuntimeError('HOLD: actual child leader/group may still exist; no complete archive'),
                'unresolved-child-retain-raw-prefix')
    complete=not errors and audit is not None and input_postcheck is not None and quiescent
    content=dict(schema='a16-actual-five-graph-once-control-content-v1',passed=False,
        verification_passed=complete,finalization_pending=True,hold_runtime=not quiescent,
        source_manifest_sha256=io.NEW_SHA,input_specification_sha256=inputs.INPUT_SHA,
        control_manifest_sha256=args.control_manifest_sha256,driver=driver,gate=gate,
        independent_process_gate=audit,input_postcheck=input_postcheck,failures=errors,
        driver_launches=int(driver.get('launched',False)),gate_launches=int(gate.get('launched',False)),
        automatic_retry=False,original_neural_training_or_bank_reexecuted=False,
        new_fixed_model_postprocessing_requested=True,checkpoint_selection_changed=False,
        prior_qualification=None if binding is None else binding['qualification'],
        source_files=len(words),staged_source_files=len(staged),
        source_and_original_word_postchecks_skipped_for_live_group=not quiescent,
        elapsed_nanoseconds_before_archive=time.monotonic_ns()-started,
        original_science_ZIP_and_full_original_a16_audit_pack_retained_separately=True,
        native_outer_stdout_stderr_and_status_must_be_retained_separately=True)
    try:
        io.put(output,'CONTROL_CONTENT.private.json',io.canonical(content))
        if not quiescent:
            terminal=dict(schema='a16-actual-five-graph-once-hold-v1',passed=False,
                finalization_complete=False,hold_runtime=True,driver=driver,gate=gate,
                failures=errors,complete_archive_not_attempted=True,raw_prefix_preserved=True)
            io.put(output,'HOLD_RUNTIME.private.json',io.canonical(terminal))
        else:
            archive_started=time.monotonic_ns()
            archive=artifact.archive_all(output)
            terminal=dict(schema='a16-actual-five-graph-once-control-terminal-v1',
                passed=complete,finalization_complete=True,archive=archive,
                source_manifest_sha256=io.NEW_SHA,input_specification_sha256=inputs.INPUT_SHA,
                control_manifest_sha256=args.control_manifest_sha256,
                archive_phase_nanoseconds=time.monotonic_ns()-archive_started,
                outer_elapsed_nanoseconds_through_archive=time.monotonic_ns()-started,
                driver_real_exit_code=driver.get('actual_exit_code'),gate_real_exit_code=gate.get('actual_exit_code'),
                completed_graphs=0 if audit is None else audit['graphs'],
                completed_solver_requests=0 if audit is None else audit['solver_requests'],
                process_absence_established=True,hold_runtime=False,actual_native_outer_exit0_required=True,
                no_failure_override='FINALIZATION_FAILURE.private.json',
                original_neural_training_or_bank_reexecuted=False,actor_table_deployed=False)
            io.put(output,'CONTROL_TERMINAL.json',io.canonical(terminal))
    except BaseException as error:
        failure(error,'complete-actual-outer-finalization')
        terminal=dict(passed=False,finalization_complete=False,hold_runtime=not quiescent,
                      failures=errors,all_existing_raw_or_partial_originals_retained=True)
        try:
            io.put(output,'FINALIZATION_FAILURE.private.json',io.canonical(terminal))
        except BaseException:
            traceback.print_exc()
    print(json.dumps(terminal,sort_keys=True))
    return 0 if terminal['passed'] and terminal['finalization_complete'] else 1

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        sys.stderr.write(''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
        raise SystemExit(1)
