"""Finite, durable maze-only validation of pinned author weights and fixed ablations."""
import argparse,hashlib,importlib.util,json,os,platform,resource,signal,sys,time
from datetime import datetime,timezone
from pathlib import Path

for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[key]='1'
os.environ['PYTHONDONTWRITEBYTECODE']='1'
import numpy as np
import maze_core as core

ROOT=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,value):
    raw=(json.dumps(value,indent=2,allow_nan=False)+'\n').encode();temporary=path.with_suffix(path.suffix+'.partial')
    with temporary.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(temporary,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module);return module

def main(output):
    output.mkdir(parents=True,exist_ok=False,mode=0o700);started=time.perf_counter();cpu=time.process_time()
    state={'schema':'heptatrader.wsp.looped_maze.result.v1','started_at_utc':datetime.now(timezone.utc).isoformat(),
           'science_complete':False,'started_solver_calls':0,'completed_solver_calls':0,'completed_block_loops':0,
           'optimizer_updates':0,'new_LLM_calls':0,'private_Pocket4_inputs_read':0,'production_mutations':0,
           'records':[],'inflight':None}
    author_outputs={};qualification_outputs={};code=1
    try:
        available=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(available)})
        resource.setrlimit(resource.RLIMIT_CPU,(500,510))
        resource.setrlimit(resource.RLIMIT_AS,(8<<30,8<<30))
        def deadline(*_):raise TimeoutError('FROZEN_RESOURCE_BOUND')
        signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline);signal.alarm(520)
        freeze=json.loads((ROOT/'IMPLEMENTATION_FREEZE.json').read_text())
        for name,digest in freeze['source_sha256'].items():
            if sha((ROOT/name).read_bytes())!=digest:raise ValueError('FROZEN_SOURCE_CHANGED:'+name)
        protocol_raw=(ROOT/'protocol.json').read_bytes()
        if sha(protocol_raw)!=freeze['protocol_sha256']:raise ValueError('PROTOCOL_CHANGED')
        protocol=json.loads(protocol_raw)
        identities=json.loads((ROOT/'AUTHOR_SOURCE_IDENTITIES.json').read_text())
        for item in identities:
            raw=(ROOT/'original'/item['path']).read_bytes()
            if sha(raw)!=item['sha256']:raise ValueError('AUTHOR_SHA_CHANGED:'+item['path'])
            if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=item['Git_blob_sha1']:
                raise ValueError('AUTHOR_GIT_BLOB_CHANGED:'+item['path'])
        state['versions']={'python':platform.python_version(),'numpy':np.__version__,'platform':platform.platform(),
            'affinity':sorted(os.sched_getaffinity(0)),'thread_env':{k:os.environ[k] for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']}}
        state['source_sha256']=freeze['source_sha256'];state['protocol_sha256']=freeze['protocol_sha256']
        save(output/'ENVIRONMENT_BOUND_BEFORE_INFERENCE.json',{'at_utc':datetime.now(timezone.utc).isoformat(),
            'versions':state['versions'],'source_sha256':state['source_sha256'],'protocol_sha256':freeze['protocol_sha256'],
            'started_solver_calls':0,'environment_is_runtime_bound_not_preselected_version':True})
        author=load_module('author_maze_grid',ROOT/'original/weights/run_grid.py')
        generic=author.run
        if Path(generic.__file__).resolve()!=ROOT/'original/weights/run.py':raise ValueError('AUTHOR_IMPORT_BINDING')
        W=author.load();state['structural_qualification']=core.qualify_structure(W)
        cases,stress=core.fixtures();oracles=[core.independent_bfs(x['rows']) for x in cases]
        if len(cases)!=12 or len(stress)!=2 or not all(x['reachable'] for x in oracles):raise ValueError('FROZEN_INPUT_SHAPE')
        input_record={'primary':cases,'stress':stress,'oracles':oracles,'model_outputs_used_for_selection':False}
        save(output/'INPUTS_AND_INDEPENDENT_ORACLES.json',input_record)
        state['input_identity_sha256']=sha((output/'INPUTS_AND_INDEPENDENT_ORACLES.json').read_bytes())
        save(output/'RESULT.json',state)

        def perform(phase,variant,index,rows,operation,identity,oracle):
            if time.perf_counter()-started>480:raise TimeoutError('FROZEN_NEXT_CASE_DEADLINE')
            state['inflight']={'phase':phase,'variant':variant,'case_index':index}
            state['started_solver_calls']+=1;save(output/'RESULT.json',state)
            wall=time.perf_counter();used=time.process_time();answer,details=operation()
            check=core.independent_check(rows,answer,oracle)
            author_check=None
            if answer is not None:author_check=[bool(x) for x in generic.maze_check(''.join(rows),''.join(answer),len(rows))]
            row={'phase':phase,'variant':variant,'case_index':index,'side':len(rows),'oracle_distance':oracle['distance'],
                 'weight_array_identity':identity,'independent':check,'author_checker':author_check,
                 'output_sha256':sha('\n'.join(answer).encode()) if answer is not None else None,
                 'details':details,'CPU_seconds':time.process_time()-used,'wall_seconds':time.perf_counter()-wall}
            state['records'].append(row);state['completed_solver_calls']+=1
            state['completed_block_loops']+=details['loops'];state['inflight']=None
            save(output/f'case_{state["completed_solver_calls"]:03d}.json',row);save(output/'RESULT.json',state)
            return answer,details

        original_identity=core.array_identity(W)
        for i,case in enumerate(cases):
            def operation(rows=case['rows']):
                answer,loops=author.solve(W,rows);return answer,{'loops':int(loops),'dtype':'float64','unmodified_author_source':True}
            answer,details=perform('qualification','author_grid',i,case['rows'],operation,original_identity,oracles[i])
            if not core.independent_check(case['rows'],answer,oracles[i])['canonical']:raise ValueError('AUTHOR_GRID_ORACLE_QUALIFICATION')
            author_outputs[i]=(answer,details['loops'])
        net=generic.load('maze')
        for i in [0,1,9,11]:
            rows=cases[i]['rows']
            def operation(rows=rows):
                tokens=generic.prompt('maze',net['cfg']['io'],'\n'.join(rows));answer=generic.answer('maze',net['cfg']['io'],generic.generate(net,tokens)).split('\n')
                return answer,{'loops':2*len(rows)**2,'dtype':'float64','unmodified_author_source':True,'attention':'global'}
            answer,_=perform('qualification','author_global',i,rows,operation,original_identity,oracles[i])
            if answer!=author_outputs[i][0]:raise ValueError('AUTHOR_GLOBAL_GRID_QUALIFICATION')
        for arm in protocol['arms']:
            selected=core.edited_weights(W,arm);identity=core.array_identity(selected)
            for i,case in enumerate(cases):
                answer,details=perform('primary',arm['name'],i,case['rows'],
                    lambda rows=case['rows'],i=i:core.solve(selected,rows,arm,i),identity,oracles[i])
                if not details['all_intermediate_dtypes_correct']:raise ValueError('PRECISION_DTYPE_QUALIFICATION')
                if arm['name']=='float64_base':
                    if (answer,details['loops'])!=author_outputs[i]:raise ValueError('INSTRUMENTED_AUTHOR_QUALIFICATION')
                    qualification_outputs[i]=answer
                if arm['name']=='buffer_reset_repaired' and answer!=qualification_outputs[i]:raise ValueError('WEIGHT_RESTORATION_OUTPUT_QUALIFICATION')
        for i,case in enumerate(stress):
            oracle=core.independent_bfs(case['rows'])
            for arm in protocol['arms'][:2]:
                selected=core.edited_weights(W,arm)
                _,details=perform('stress',arm['name'],i,case['rows'],
                    lambda rows=case['rows'],i=i:core.solve(selected,rows,arm,100+i,loop_cap=64),core.array_identity(selected),oracle)
                if not details['all_intermediate_dtypes_correct']:raise ValueError('STRESS_DTYPE_QUALIFICATION')
        if state['completed_solver_calls']!=140:raise ValueError('PLANNED_SOLVE_COUNT_MISMATCH')
        state['science_complete']=True;code=0
    except BaseException as error:
        state['failure']={'type':type(error).__name__,'message':str(error)[:1200]}
    finally:
        signal.alarm(0);state.update(finished_at_utc=datetime.now(timezone.utc).isoformat(),exit_code=code,
            CPU_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-started,
            maximum_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        grouped={}
        for row in state['records']:
            key=row['phase']+':'+row['variant'];group=grouped.setdefault(key,{'count':0,'valid':0,'shortest':0,'canonical':0,
                'numerical_failures':0,'block_loops':0,'CPU_seconds':0.,'wall_seconds':0.,'max_buffer_residual':0.,'max_boolean_deviation':0.})
            group['count']+=1
            for metric in ['valid','shortest','canonical']:group[metric]+=int(row['independent'][metric])
            group['numerical_failures']+=int(bool(row['details'].get('numerical_failure')))
            group['block_loops']+=row['details']['loops'];group['CPU_seconds']+=row['CPU_seconds'];group['wall_seconds']+=row['wall_seconds']
            for metric in ['max_buffer_residual','max_boolean_deviation']:group[metric]=max(group[metric],row['details'].get(metric,0.))
        state['aggregate']=grouped;save(output/'RESULT.json',state)
        print(json.dumps({k:state[k] for k in ['science_complete','started_solver_calls','completed_solver_calls','completed_block_loops','exit_code','CPU_seconds','wall_seconds']}
              |{'failure':state.get('failure'),'aggregate':grouped},sort_keys=True),flush=True)
    return code

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();raise SystemExit(main(args.output))
