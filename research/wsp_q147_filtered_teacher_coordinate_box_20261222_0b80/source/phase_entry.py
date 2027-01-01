"""Two precreated, gated continuation processes; a closed phase never admits another phase's data."""
from pathlib import Path
import importlib
import json
import os
import sys
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from bounded_io import need, unique, Reader,Writer,ClosedScope
from event_common import (load_contract,numerical_environment,set_child_wait_limits,
    activate_child,receive_gate,preload_standard,loaded_python_paths,alarm_after,
    elapsed_budget,raw_file,finalize)


def main():
    need(len(sys.argv)==3 and sys.argv[1] in ('solve','qualify'),'only two continuation roles; preparation cannot be dispatched')
    phase,digest=sys.argv[1:]
    cpu={'solve':(60,61),'qualify':(85,86)}[phase]
    set_child_wait_limits(*cpu)
    numerical_environment()
    protocol,source_reads=load_contract(ROOT,'REAL_PROTOCOL_FROZEN.json',digest,'FROZEN_REVIEWED_ONCE')
    gate=receive_gate(phase,digest)
    if gate is None:
        print(json.dumps(dict(phase=phase,not_released=True,scientific_calls=0)),flush=True)
        return 78
    expected_gate={'solve':{'matrix'},'qualify':{'matrix','proposal'}}[phase]
    need(set(gate)=={'phase','protocol_sha256','release'}|expected_gate,'exact phase release schema')
    need(gate['matrix']==protocol['sealed_prepare_reuse']['matrix_seal'],
        'only the exact prior completed matrix, without reconstructing it')
    if 'proposal' in gate:need(gate['proposal']['path']==str(ROOT/'real_once/solve/SOLVER_PROPOSAL.json'),
        'only the new isolated sole proposal')
    activate_child();cpu0,wall0=time.process_time(),time.monotonic()
    seconds={'solve':90,'qualify':110}[phase]
    alarm_after(seconds)
    budget=elapsed_budget(cpu0,wall0,cpu[0]-2,seconds-2)
    output=ROOT/'real_once'/phase
    preload_standard()
    index=mandatory=original_profile=expected_solver=None
    if phase=='solve':
        import numpy as np
        import numpy.linalg
        import scipy.optimize
        import scipy.sparse
        import scipy.optimize._highspy._highs_options
        import scipy.optimize._highspy._core
        import solver_profile
        from solve_matrix import run
    elif phase=='qualify':
        import numpy as np
        import numpy.linalg
        from qualify_teacher import run
        import numeric_profile
        import exact_budget
        import cached_program
        need(not any(n=='scipy' or n.startswith('scipy.') for n in sys.modules),
            'original producer process has no SciPy module')
    if phase!='solve':
        index=unique(raw_file(ROOT/'SELECTED_INPUTS_DRAFT.json',cap=1<<20,
            expected=protocol['selected_inputs']))
    if phase=='solve':
        mandatory=unique(raw_file(ROOT/'SCIPY_STATIC_SOURCE_PINS.json',cap=1<<20,
            expected=protocol['static_solver_source_pins']))['files']
        expected_solver=unique(raw_file(ROOT/'QUALIFIED_SOLVER_PROFILE.json',cap=2<<20,
            expected=protocol['qualified_solver_profile']))
    if phase=='qualify':
        original_profile=unique(raw_file(ROOT/'ORIGINAL_NUMERIC_PROFILE.json',cap=1<<20,
            expected=protocol['original_numeric_profile']))
    reads=loaded_python_paths()|{str(ROOT/name) for name in protocol['source_files']}|{'/proc/self/maps'}
    reads.add(str(ROOT/'REAL_PROTOCOL_FROZEN.json'))
    if phase!='solve':
        reads.update(r['path'] for r in index['metadata_inputs'].values())
        reads.update(r['path'] for r in protocol['extra_metadata'].values())
    for name in ('matrix','proposal'):
        if name in gate:reads.add(gate[name]['path'])
    libraries=() if original_profile is None else original_profile['loaded_libraries']
    scope=ClosedScope(reads,dlopen=libraries)
    if original_profile is not None:
        scope.reads.update(libraries)
        scope.reads.update(protocol['original_numeric_paths'])
    sys.addaudithook(scope.audit)
    writer=Writer(output,scope,budget,total_cap={'solve':16,'qualify':32}[phase]<<20)
    reader=Reader(scope,budget,file_cap=128<<20,bytes_cap=192<<20,reads_cap=4096)
    ledger=dict(phase='released_before_science',input_index_identity=protocol['selected_inputs'])
    result=None
    try:
        writer.json('START.json',dict(event=protocol['event'],phase=phase,protocol_sha256=digest,
            gate=gate,cpu_limits=cpu,AS_bytes=832<<20,waiting_AS_bytes=64<<20,
            wall_alarm=seconds,whole_active_budget_includes_profiles=True))
        writer.sync_directory()
        if phase=='solve':
            profile_cpu=time.process_time();profile_wall=time.monotonic()
            before=solver_profile.capture(scope,budget,mandatory,expected_solver)
            profile_cost=dict(CPU=time.process_time()-profile_cpu,wall=time.monotonic()-profile_wall)
            writer.json('SOLVER_PROFILE_BEFORE.json',before)
            result=run(gate['matrix'],reader,writer,budget,ledger)
            profile_cpu=time.process_time();profile_wall=time.monotonic()
            after=solver_profile.capture(scope,budget,mandatory,expected_solver)
            profile_cost['CPU']+=time.process_time()-profile_cpu
            profile_cost['wall']+=time.monotonic()-profile_wall
            profile_cost['bytes']=before['read_bytes']+after['read_bytes']
            profile_cost['captures']=2;result['numerical_profile_cost_in_same_stage_budget']=profile_cost
            writer.json('SOLVER_PROFILE_AFTER.json',after)
        else:
            profile_cpu=time.process_time();profile_wall=time.monotonic()
            before=numeric_profile.profile(np,original_profile)
            profile_cost=dict(CPU=time.process_time()-profile_cpu,wall=time.monotonic()-profile_wall)
            writer.json('ORIGINAL_PROFILE_BEFORE.json',before)
            from exact_budget import ExactBudget
            work=ExactBudget(operations=40000000,cpu_seconds=80,wall_seconds=105)
            source=raw_file(ROOT/'joint_deploy.original.py',cap=1<<20,
                expected=protocol['source_files']['joint_deploy.original.py'])
            need(type(source) is bytes,'original CachedProgram consumes the pinned source bytes')
            result=run(index,protocol['extra_metadata'],gate['matrix'],gate['proposal'],
                reader,writer,work,source,ledger)
            profile_cpu=time.process_time();profile_wall=time.monotonic()
            after=numeric_profile.profile(np,original_profile)
            profile_cost['CPU']+=time.process_time()-profile_cpu
            profile_cost['wall']+=time.monotonic()-profile_wall
            profile_cost['bytes']=sum(r['bytes'] for r in numeric_profile.READS)
            profile_cost['captures']=2;result['numerical_profile_cost_in_same_stage_budget']=profile_cost
            need(not any(n=='scipy' or n.startswith('scipy.') for n in sys.modules),
                'actual producer remains free of SciPy through all head calls')
            writer.json('ORIGINAL_PROFILE_AFTER.json',after)
            writer.json('ORIGINAL_NUMERICAL_READS.json',numeric_profile.READS)
        budget()
    except Exception as exc:
        result=dict(complete=False,error_type=type(exc).__name__,error=str(exc)[:4096],
            observed_read_log=reader.log,produced_decompressed_bytes_including_rejection=reader.expanded_bytes,
            automatic_retry=False)
    program=ledger.pop('program',None)
    if program is not None:
        ledger['actual_calls_started']=program.calls_started
        ledger['actual_calls_completed']=program.calls_completed
    # Reserve a bounded termination interval; original hard CPU/wall limits remain active.
    writer.budget=elapsed_budget(cpu0,wall0,cpu[0],seconds)
    finalize(writer,scope,ledger,result,event=protocol['event'],phase=phase,
        protocol_sha256=digest,cpu0=cpu0,wall0=wall0,source_reads=source_reads)
    return 0 if result['complete'] else 1


if __name__=='__main__':raise SystemExit(main())
