"""One frozen first-world alpha compilation; no training or new entropy."""
import ast
import copy
import gzip
import hashlib
import inspect
import json
import os
import resource
import signal
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import io_tools as c
import compiler
import risk_graph
import quantize


def atomic(name, value, binary=False):
    path = Path(name)
    raw = value if binary else c.encoded(value)
    if name.endswith('.gz'):
        raw = gzip.compress(raw,compresslevel=6,mtime=0)
    assert len(raw) <= 4*1024**2,'artifact size budget'
    temporary = path.with_name(path.name+'.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)
    directory = os.open('.',os.O_RDONLY)
    try:os.fsync(directory)
    finally:os.close(directory)
    return c.pin(raw)


def definitions(raw, names, constants, namespace):
    wanted = set(names)|set(constants)
    nodes = [node for node in ast.parse(raw).body if
        isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names or
        isinstance(node,ast.Assign) and len(node.targets)==1 and
        isinstance(node.targets[0],ast.Name) and node.targets[0].id in constants]
    found = {node.name if isinstance(node,(ast.FunctionDef,ast.ClassDef)) else node.targets[0].id for node in nodes}
    assert found == wanted
    tree = ast.Module(body=nodes,type_ignores=[])
    options = dict(include_attributes=False)
    if 'show_empty' in inspect.signature(ast.dump).parameters:options['show_empty'] = True
    identity = c.pin(ast.dump(tree,**options).encode())
    exec(compile(tree,'pinned-original-definitions','exec'),namespace)
    return identity


def interrupt(signum, frame):
    raise TimeoutError('frozen alpha compilation resource limit')


def main(protocol, inputs):
    cpu,wall = time.process_time(),time.monotonic()
    counts = defaultdict(int)
    result = dict(schema='hepta-alpha33-two-step-result-v2',completed=False,roots=[],
        protocol=c.pin(c.encoded(protocol)),new_Actor_calls=0,new_training_gradients=0,
        new_worlds=0,new_holdout_reads=0,original_E6_weight_updates=0,
        scope='new max-affine architecture; exact normalized checkpoint-word reference; not old159 repair')
    result['counts_semantics'] = 'completed point counters at the last persisted checkpoint; unfinished-root work is not represented as zero'
    for index in range(3):
        atomic('HEAD_ROOT'+str(index)+'.private.json',dict(completed=False,not_started=True))
        for part in range(3):
            atomic('ROOT'+str(index)+'_PART'+str(part)+'.q48le',quantize.HEADER.pack(quantize.MAGIC,0,33,2),binary=True)
    atomic('SUMMARY.json',result)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(240,260))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.alarm(300)
    sys.set_int_max_str_digits(100000)
    try:
        import numpy as np
        assert np.__version__ in ('2.3.5','2.4.6'),'frozen dependency whitelist'
        metadata = c.load(inputs/'INPUT_METADATA.private.json')
        model = c.load(inputs/'model.json.gz',metadata['model'])
        world = c.load(inputs/'world.json.gz',metadata['world'])
        namespace = dict(np=np,copy=copy,Path=Path)
        ast_pin = definitions(c.read(inputs/'joint_task.py',metadata['joint_source']),
            ['validate_public','initial','legal','due_request','successor'],['SCHEMA'],namespace)
        assert ast_pin == metadata['joint_AST']
        context = SimpleNamespace(**namespace)
        prior_ns = dict(np=np)
        assert definitions(c.read(inputs/'joint_deploy.py',metadata['deploy_source']),
            ['prior_mass'],[],prior_ns) == metadata['prior_AST']
        prior = tuple(F(float(x)) for x in prior_ns['prior_mass'](model['n_grid'],world['public']['prior_distance']))
        counts['original_prior_constructions'] += 1
        assert sum(prior,F(0)) == 1 and world['root'] == 0
        assert context.initial(world['public']) == world['states'][0]
        result['environment'] = dict(numpy=np.__version__,python=sys.version,affinity=sorted(os.sched_getaffinity(0)))
        result['input_metadata'] = c.pin(c.read(inputs/'INPUT_METADATA.private.json'))
        for number,root in enumerate(metadata['roots']):
            if time.process_time()-cpu > 220:raise TimeoutError('pre-root CPU reserve')
            result.update(active_root=number,phase='compile',counts=dict(counts),
                unfinished_root_bounds=dict(compiled_nodes=[0,4096],vectors=[0,16384],verified_beliefs=[0,35]))
            atomic('SUMMARY.json',result)
            start = time.process_time()
            machine = compiler.Compiler(model,world,context,F(protocol['eta']),counts)
            index,fee = root['state'],F(root['fee'])
            groups = machine.compile(index,fee,2)
            compile_cpu = time.process_time()-start
            result['phase'] = 'independent_Bayes_qualification';atomic('SUMMARY.json',result)
            root_mass = machine.historical_mass(index,prior)
            beliefs = [tuple(F(i==j) for j in range(33)) for i in range(33)]
            beliefs += [tuple(F(1,33) for _ in range(33)),root_mass]
            records = []
            for label,mass in enumerate(beliefs):
                direct = machine.action_values(groups,mass)
                reference = machine.bayes_values(index,fee,2,mass)
                assert direct == reference,'alpha/Bayes action-value disagreement'
                assert machine.action(direct) == machine.action(reference)
                scale,shift,baseline = risk_graph.terms(fee,F(protocol['eta']))
                probability = machine.dot(mass,machine.deadline[world['states'][index]['tick']])
                assert direct[0] == baseline-F(1,100)
                assert (direct[4]-direct[0])/scale == -(2*probability-1)-shift
                assert (direct[5]-direct[0])/scale == +(2*probability-1)-shift
                future = mass
                for tick in range(world['states'][index]['tick'],6):future = machine.advance(future,tick)
                assert sum(x for x,sign in zip(future,machine.positive) if sign) == probability
                counts['exact_action_value_equalities'] += len(direct)
                counts['terminal_normalization_equalities'] += 3
                counts['deadline_forward_backward_equalities'] += 1
                counts['verified_beliefs'] += 1
                last_best = max(direct.values())
                record = dict(belief=label,action=machine.action(direct),
                    values={str(a):dict(sha256=hashlib.sha256(quantize.fraction_binary(v)).hexdigest(),
                        display=float(v),Q48=quantize.interval(v)) for a,v in direct.items()})
                counts['exact_reference_value_Q48_enclosure_checks'] += len(direct)
                assert len(c.encoded(record))<=2048
                records.append(record)
            qualification_cpu = time.process_time()-start-compile_cpu
            head = quantize.export(machine,number,atomic)
            export_verification = quantize.verify_export(head,lambda name,pin:c.read(Path(name),pin))
            belief_stream = b''.join(quantize.fraction_binary(x) for x in root_mass)
            belief_bounds = [quantize.interval(x) for x in root_mass]
            counts['exact_belief_Q48_enclosure_checks'] += 33
            head.update(root_index=index,root_fee=str(fee),depth=2,
                root_belief_Q48=belief_bounds,exact_root_belief_stream_sha256=hashlib.sha256(belief_stream).hexdigest(),
                qualification=records)
            assert len(c.encoded(head))<=3*1024**2,'fixed metadata envelope'
            filename = 'HEAD_ROOT'+str(number)+'.private.json'
            artifact = atomic(filename,head)
            total_vectors = sum(sum(map(len,g.values())) for g in machine.cache.values())
            entry = dict(label=root['label'],physical_state=index,depth=2,
                node_count=len(machine.cache),vectors=total_vectors,coefficient_scalars=33*total_vectors,
                root_vectors_by_action={str(a):len(v) for a,v in groups.items()},
                maximum_fraction_bits=machine.max_bits,coefficient_absolute_bound=24,
                kernel_maximum_row_l1_change={k:str(v) for k,v in machine.row_change.items()},
                verified_beliefs=len(beliefs),all_exact_values_and_actions_equal=True,
                actual_history_reference_action=records[-1]['action'],
                actual_history_reference_value_display=float(last_best),
                artifact=dict(file=filename,**artifact),compile_CPU_seconds=compile_cpu,
                coefficient_parts=head['parts'],exact_coefficient_stream_sha256=head['exact_coefficient_stream_sha256'],
                exact_fraction_statistics=head['exact_fraction_statistics'],
                export_verification=export_verification,
                qualification_CPU_seconds=qualification_cpu,total_root_CPU_seconds=time.process_time()-start)
            result['roots'].append(entry)
            result.update(phase='root_completed',counts=dict(counts))
            result.pop('unfinished_root_bounds',None)
            atomic('SUMMARY.json',result)
        assert len(result['roots']) == 3 and counts['verified_beliefs'] == 105
        result.update(completed=True,phase='completed',new_compiled_coefficient_scalars=counts['compiled_vectors']*33,
            new_Q48_endpoint_words=counts['compiled_vectors']*66)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds_before_final_results=time.process_time()-cpu,
            wall_seconds_before_final_results=time.monotonic()-wall,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        atomic('RESULT.json',result)
        atomic('SUMMARY.json',result)
    print(json.dumps({k:result[k] for k in ('completed','counts','CPU_seconds_before_final_results')},sort_keys=True),flush=True)
    return 0 if result['completed'] else 1
