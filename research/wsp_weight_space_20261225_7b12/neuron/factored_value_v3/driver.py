"""Frozen full-horizon circuit qualification on twelve existing belief inputs."""
import copy
import hashlib
import json
import os
import resource
import signal
import struct
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import io_tools as io
import alpha_runner
import compiler
import fast_compiler
import quantize
from circuit import Circuit

SERIAL=0


def atomic(name,value,binary=False):
    global SERIAL
    SERIAL+=1
    raw=value if binary else io.encoded(value)
    assert len(raw)<=4*1024**2
    destination=Path(name)
    temporary=destination.with_name(destination.name+'.tmp.'+str(SERIAL))
    with temporary.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,destination)
    descriptor=os.open('.',os.O_RDONLY)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)
    return io.pin(raw)


def interrupt(signum,frame):
    raise TimeoutError('frozen full-horizon circuit resource limit')


def value_record(values):
    return {str(action):dict(sha256=hashlib.sha256(quantize.fraction_binary(value)).hexdigest(),
        Q48=quantize.interval(value),display=float(value)) for action,value in values.items()}


def counter_delta(before,after):
    return {key:after.get(key,0)-before.get(key,0) for key in set(before)|set(after)
        if after.get(key,0)!=before.get(key,0)}


def verify_program(program,raw):
    assert io.pin(raw)=={k:program['parameters'][k] for k in ('bytes','sha256')}
    magic,count,scale=struct.unpack('<8sII',raw[:16])
    assert magic==b'HPTFCQ48' and scale==48 and len(raw)==16+count*16
    pairs=list(struct.iter_unpack('<qq',raw[16:]))
    assert all(-(24<<48)<=low<=high<=1<<48 and high-low in (0,1) for low,high in pairs)
    cursor=0
    for group in program['groups']:
        assert group['offset']==cursor
        size=1
        for dim in group['shape']:size*=dim
        assert size==group['scalars']
        cursor+=size
    assert cursor==count
    for group_index in program['transitions']:
        group=program['groups'][group_index]
        assert group['kind']=='transition' and group['shape']==[33,33]
        for row in range(33):
            values=pairs[group['offset']+33*row:group['offset']+33*(row+1)]
            assert all(0<=a<=b<=1<<48 for a,b in values)
            assert sum(a for a,b in values)<=1<<48<=sum(b for a,b in values)
    assert len(program['transitions'])==6
    assert 0<len(program['nodes'])<=512
    for index,node in enumerate(program['nodes']):
        assert 0<=node['tick']<=6 and 0<=F(node['fee'])<=2
        group=program['groups'][node['terminal']]
        assert group['kind']=='terminal' and group['shape']==[3,33]
        assert node['terminal_action_order']==[0,4,5]
        assert node['legal_mask']==49+sum(1<<int(a) for a in node['branches'])
        if node['tick']==6:assert not node['branches']
        for action,branches in node['branches'].items():
            assert action in ('1','2','3') and 1<=len(branches)<=3
            sums=[[0,0] for _ in range(33)]
            for branch in branches:
                assert branch['child']>index
                child=program['nodes'][branch['child']]
                assert child['tick']==node['tick']+1 and F(child['fee'])>=F(node['fee'])
                event=program['groups'][branch['emission']]
                assert event['kind']=='emission' and event['shape']==[33]
                for row,(a,b) in enumerate(pairs[event['offset']:event['offset']+33]):
                    assert 0<=a<=b<=1<<48
                    sums[row][0]+=a;sums[row][1]+=b
            assert all(a<=1<<48<=b for a,b in sums)
    return dict(all_parameter_pairs=count,all_control_nodes=len(program['nodes']),
        all_group_offsets_verified=True,transition_row_and_branch_emission_intervals_stochastic=True)


def main(protocol,inputs):
    cpu,wall=time.process_time(),time.monotonic()
    counts=defaultdict(int);records=[]
    result=dict(schema='hepta-factored-full-horizon-result-v3',completed=False,cases=[],
        protocol=io.pin(io.encoded(protocol)),new_E6_Actor_calls=0,new_training_gradients=0,
        new_worlds=0,new_holdout_reads=0,original_E6_weight_updates=0,
        counts_semantics='arithmetic dispatch counts; incomplete dispatched operations after failure remain unqualified',
        scope='full horizon in original first development world; new factorized architecture, not full177 quality')
    atomic('PROGRAM.private.json',dict(completed=False,not_started=True))
    atomic('PARAMETERS.q48le',struct.pack('<8sII',b'HPTFCQ48',0,48),binary=True)
    atomic('REFERENCE_VALUES.private.json',dict(completed=False,cases=[]))
    atomic('SUMMARY.json',result)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(500,520))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.alarm(540)
    sys.set_int_max_str_digits(100000)
    def phase(name,bounds):
        result.update(phase=name,counts=dict(counts),unfinished_phase_bounds=bounds)
        atomic('SUMMARY.json',result)
    try:
        import numpy as np
        assert np.__version__ in ('2.3.5','2.4.6'),'frozen dependency whitelist'
        result['environment']=dict(numpy=np.__version__,python=sys.version,affinity=sorted(os.sched_getaffinity(0)))
        metadata=io.load(inputs/'INPUT_METADATA.private.json')
        old_values=io.load(inputs/'V2_COMPLETED_REFERENCES.private.json',protocol['v2_completed_references'])
        assert old_values['completed'] is False and len(old_values['cases'])==2
        old_cases={(r['root'],r['belief']):r for r in old_values['cases']}
        assert set(old_cases)=={(0,0),(0,32)}
        model=io.load(inputs/'model.json.gz',metadata['model'])
        world=io.load(inputs/'world.json.gz',metadata['world'])
        namespace=dict(np=np,copy=copy,Path=Path)
        ast_pin=alpha_runner.definitions(io.read(inputs/'joint_task.py',metadata['joint_source']),
            ['validate_public','initial','legal','due_request','successor'],['SCHEMA'],namespace)
        assert ast_pin==metadata['joint_AST']
        context=SimpleNamespace(**namespace)
        prior_ns=dict(np=np)
        assert alpha_runner.definitions(io.read(inputs/'joint_deploy.py',metadata['deploy_source']),
            ['prior_mass'],[],prior_ns)==metadata['prior_AST']
        phase('original_prior_construction',dict(prior_mass_calls=[0,1],original_initial_calls=[0,1]))
        prior=tuple(F(float(x)) for x in prior_ns['prior_mass'](model['n_grid'],world['public']['prior_distance']))
        counts['original_prior_constructions']+=1
        assert sum(prior,F(0))==1
        counts['original_initial_state_calls']+=1
        assert context.initial(world['public'])==world['states'][0]
        phase('compile_full_control_program',dict(control_nodes=[0,512],primitive_scalars=[0,58015]))
        before=dict(counts);start=time.process_time()
        machine=fast_compiler.Compiler(model,world,context,F(protocol['eta']),counts)
        circuit=Circuit(machine,metadata['roots'],counts)
        expected=[(i,F(fee)) for i,fee in io.load(inputs/'AUGMENTED_KEYS.private.json')]
        assert circuit.ordered==expected and len(expected)==396
        result['compilation_CPU_seconds']=time.process_time()-start
        result['compilation_counts']=counter_delta(before,counts)
        phase('export_complete_program',dict(primitive_scalars=[0,58015]))
        program=circuit.export(atomic)
        program.update(protocol=result['protocol'],eta=protocol['eta'],model=metadata['model'],world=metadata['world'],
            source_control=metadata['joint_source'],root_nodes=[circuit.ids[(r['state'],F(r['fee']))] for r in metadata['roots']])
        result['export_verification']=verify_program(program,Path('PARAMETERS.q48le').read_bytes())
        result['program_artifact']=atomic('PROGRAM.private.json',program)
        result['parameter_artifact']=program['parameters']
        result['parameter_statistics']=program['exact_parameter_statistics']
        assert program['parameters']==protocol['v2_parameter_artifact']
        assert program['exact_parameter_stream_sha256']==protocol['v2_exact_parameter_stream_sha256']
        counts['v2_complete_parameter_binary_equalities']+=1
        result['exact_parameter_stream_sha256']=program['exact_parameter_stream_sha256']
        result['kernel_maximum_row_l1_change']={k:str(v) for k,v in machine.row_change.items()}
        for root_number,root in enumerate(metadata['roots']):
            index,fee=root['state'],F(root['fee'])
            reference_head=io.load(inputs/('HEAD_ROOT%d.private.json'%root_number),
                protocol['alpha_reference_heads'][root_number])
            assert reference_head['root_index']==index and F(reference_head['root_fee'])==fee
            result['active_root']=root_number
            phase('original_history_reconstruction',dict(history_calls=[0,1],
                forward_matvecs=[0,world['states'][index]['tick']],
                posterior_updates=[0,world['states'][index]['tick']]))
            counts['historical_mass_calls']+=1
            history=machine.historical_mass(index,prior)
            history_sha=hashlib.sha256(b''.join(quantize.fraction_binary(x) for x in history)).hexdigest()
            assert history_sha==reference_head['exact_root_belief_stream_sha256']
            depth=6-world['states'][index]['tick']
            circuit.reset_cache()
            phase('full_horizon_zero_mass_qualification',dict(factored_query_calls=[0,1]))
            zero=circuit.values(index,fee,depth,(F(0),)*33)
            assert all(x==0 for x in zero.values()) and compiler.Compiler.action(zero)==0
            counts['full_horizon_zero_mass_equalities']+=len(zero)
            beliefs=[(0,tuple(F(i==0) for i in range(33))),
                (32,tuple(F(i==32) for i in range(33))),
                (33,(F(1,33),)*33),(34,history)]
            for belief_index,mass in beliefs:
                assert time.process_time()-cpu<460,'pre-case CPU reserve exhausted'
                result['active_case']=dict(root=root_number,belief=belief_index,depth=depth)
                node_bound=protocol['all_action_tree_nodes_per_root'][root_number]
                phase('factored_full_horizon',dict(query_calls=[0,node_bound]))
                circuit.reset_cache();before=dict(counts);start=time.process_time()
                actual=circuit.values(index,fee,depth,mass)
                factor_cpu=time.process_time()-start
                factor_counts=counter_delta(before,counts)
                phase('normalized_Bayes_full_horizon',dict(query_nodes=[0,node_bound]))
                before=dict(counts);start=time.process_time()
                reference=machine.bayes_values(index,fee,depth,mass)
                bayes_cpu=time.process_time()-start
                bayes_counts=counter_delta(before,counts)
                assert actual==reference,'full-horizon factored/Bayes disagreement'
                assert compiler.Compiler.action(actual)==compiler.Compiler.action(reference)
                counts['full_horizon_exact_action_value_equalities']+=len(actual)
                if (root_number,belief_index) in old_cases:
                    old=old_cases[(root_number,belief_index)]
                    new_values=value_record(actual)
                    assert set(new_values)==set(old['values'])
                    for action,value in new_values.items():
                        assert value['sha256']==old['values'][action]['sha256']
                        assert list(value['Q48'])==old['values'][action]['Q48']
                    assert compiler.Compiler.action(actual)==old['selected_action']
                    counts['v2_completed_full_horizon_value_equalities']+=len(actual)
                phase('new_algorithm_two_step_regression',dict(query_calls=[0,node_bound]))
                circuit.reset_cache();before=dict(counts);start=time.process_time()
                truncated=circuit.values(index,fee,2,mass)
                regression=value_record(truncated)
                saved=reference_head['qualification'][belief_index]
                assert saved['belief']==belief_index and set(regression)==set(saved['values'])
                for action,value in regression.items():
                    assert value['sha256']==saved['values'][action]['sha256']
                    assert list(value['Q48'])==saved['values'][action]['Q48']
                assert compiler.Compiler.action(truncated)==saved['action']
                assert all(actual[action]>=value for action,value in truncated.items())
                assert all(actual[action]==truncated[action] for action in (0,4,5))
                regression_cpu=time.process_time()-start
                regression_counts=counter_delta(before,counts)
                counts['saved_alpha_two_step_action_value_equalities']+=len(regression)
                counts['full_horizon_vs_truncation_dominance_equalities_or_inequalities']+=len(actual)
                counts['completed_fixed_cases']+=1
                improvement=max(actual.values())-max(truncated.values())
                record=dict(root=root_number,belief=belief_index,full_depth=depth,
                    root_node=circuit.ids[(index,fee)],values=value_record(actual),
                    selected_action=compiler.Compiler.action(actual),reference_exactly_equal=True,
                    saved_two_step_exactly_equal=True,two_step_values=regression,
                    full_value_improvement_Q48=quantize.interval(improvement),
                    full_value_improvement_sha256=hashlib.sha256(quantize.fraction_binary(improvement)).hexdigest(),
                    full_value_improvement_display=float(improvement),
                    belief_Q48=[quantize.interval(x) for x in mass])
                assert len(io.encoded(record))<=8192
                records.append(record)
                result['cases'].append(dict(root=root_number,belief_index=belief_index,depth=depth,
                    legal_actions=len(actual),all_exact_equal=True,
                    full_value_improvement_display=float(improvement),
                    factored_CPU_seconds=factor_cpu,Bayes_CPU_seconds=bayes_cpu,
                    regression_CPU_seconds=regression_cpu,
                    factored_counts=factor_counts,Bayes_counts=bayes_counts,regression_counts=regression_counts))
                atomic('REFERENCE_VALUES.private.json',dict(completed=False,cases=records))
                result.update(phase='case_completed',counts=dict(counts))
                result.pop('unfinished_phase_bounds',None)
                atomic('SUMMARY.json',result)
        assert len(records)==12 and counts['completed_fixed_cases']==12
        assert counts['full_horizon_exact_action_value_equalities']==56
        assert counts['saved_alpha_two_step_action_value_equalities']==56
        assert counts['v2_completed_full_horizon_value_equalities']==10
        assert counts.get('alpha_cross_sum_vectors',0)==0
        result['reference_artifact']=atomic('REFERENCE_VALUES.private.json',dict(completed=True,cases=records))
        assert io.pin(Path('PROGRAM.private.json').read_bytes())==result['program_artifact']
        assert io.pin(Path('PARAMETERS.q48le').read_bytes())=={k:program['parameters'][k] for k in ('bytes','sha256')}
        result.update(completed=True,phase='completed',new_flattened_alpha_vectors=0)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds_before_final_results=time.process_time()-cpu,
            wall_seconds_before_final_results=time.monotonic()-wall,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            maximum_fraction_bits=machine.max_bits if 'machine' in locals() else None,
            shared_denominator_statistics=machine.linear.statistics() if 'machine' in locals() else None)
        atomic('RESULT.json',result)
        atomic('SUMMARY.json',result)
    print(json.dumps({k:result[k] for k in ('completed','counts','CPU_seconds_before_final_results')},sort_keys=True),flush=True)
    return 0 if result['completed'] else 1
