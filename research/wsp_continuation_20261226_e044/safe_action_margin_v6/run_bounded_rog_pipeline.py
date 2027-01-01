"""Fixed v6 stdlib host coordinator; Git/readiness authority is required.

Every science child is exclusive, sequential and bounded. Failure stops the
run without retry, new seeds or method changes. The 27 science files remain
the separately pinned preregistered archive.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path,PurePosixPath
import resource
import signal
import subprocess
import time
import traceback
from types import SimpleNamespace
import zipfile

HERE=Path(__file__).resolve().parent
MAX_STAGES=95
TOTAL_WALL_SECONDS=7200
CHILD_WALL_SECONDS=65


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def save(path,value):
    raw=canonical(value)
    with path.open('xb') as stream:stream.write(raw)
    os.chmod(path,0o600)
    return pin(raw)
def child_setup():
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))
    signal.setitimer(signal.ITIMER_REAL,60.0)


class Pipeline:
    def __init__(self,args):
        self.args=args;self.started=time.monotonic();self.cpu=time.process_time()
        initial_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        self.initial_child_cpu=initial_usage.ru_utime+initial_usage.ru_stime
        self.root=args.run_root.resolve();self.root.mkdir(parents=True,exist_ok=False)
        self.blobs=self.root/'objects';self.blobs.mkdir();self.stages=self.root/'stages';self.stages.mkdir()
        self.prepared=args.prepared.resolve();self.protocol_raw=(self.prepared/'PROTOCOL.json').read_bytes()
        self.protocol=json.loads(self.protocol_raw);self.protocol_id=pin(self.protocol_raw)
        self.authority=json.loads(args.authority.read_bytes())
        assert self.authority['route']=='authorized_bounded_rog_fallback'
        assert self.authority['protocol']==self.protocol_id
        assert Path(args.interpreter).is_absolute() and Path(args.interpreter).is_file()
        # Keep a virtualenv launcher's path: resolving before execution can
        # silently select a different dependency set.
        self.interpreter=str(Path(args.interpreter).absolute())
        self.interpreter_realpath=str(Path(args.interpreter).resolve())
        self.host_hashes={name:pin((HERE/name).read_bytes()) for name in
            ('run_bounded_rog_pipeline.py','prepare_packet.py','prepare_protocol.py')}
        assert self.authority['host_sources']==self.host_hashes,'host source identity differs from execution authority'
        self.index={};self.completed=[];self.number=0
        spec=importlib.util.spec_from_file_location('v6_host_packet',HERE/'prepare_packet.py')
        self.packet=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.packet)
        self.raw_labels=[f+'_'+a for f in self.protocol['raw_families'] for a in self.protocol['anchors']]
        assert len(self.raw_labels)==20 and self.protocol['test_blocks']==32
        assert self.protocol['train_validation_blocks']==2 and self.protocol['test_worlds_per_block']==32
        self.environment=os.environ.copy()
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
            self.environment[key]='1'
        self.environment['PYTHONDONTWRITEBYTECODE']='1'
        self.put('MODEL.private.json.gz',(self.prepared/'MODEL.private.json.gz').read_bytes(),self.protocol['model'])
        save(self.root/'AUTHORITY.json',self.authority)
        save(self.root/'HOST_START.json',{'schema':'hepta-v6-bounded-rog-host-start',
            'protocol':self.protocol_id,'authority':self.authority,'interpreter_requested':args.interpreter,
            'interpreter_executed':self.interpreter,'interpreter_realpath':self.interpreter_realpath,
            'host_sources':self.host_hashes,
            'fixed_max_scientific_stages':MAX_STAGES,'total_wall_deadline_seconds':TOTAL_WALL_SECONDS,
            'child_limits':{'CPU':[45,46],'AS_bytes':1<<30,'FSIZE_bytes':4<<20,'wall_seconds':60},
            'provider':'authorized_bounded_rog_fallback','cloud_scientific_execution':False,
            'no_package_install':True,'no_retry_or_resume':True})

    def put(self,name,raw,expected=None,replace=False):
        path=PurePosixPath(name)
        assert not path.is_absolute() and '..' not in path.parts and str(path)==name
        identity=pin(raw)
        if expected is not None:assert identity==expected
        if name in self.index and self.index[name]['identity']!=identity:assert replace and name.startswith('staged/')
        target=self.blobs/identity['sha256']
        if target.exists():assert pin(target.read_bytes())==identity
        else:
            with target.open('xb') as stream:stream.write(raw)
            os.chmod(target,0o600)
        self.index[name]={'logical_name':name,'path':str(target),'identity':identity}
        return identity

    def raw(self,name):
        entry=self.index[name];raw=Path(entry['path']).read_bytes();assert pin(raw)==entry['identity'];return raw
    def load(self,name):return json.loads(self.raw(name))
    def identity(self,name):return self.index[name]['identity']

    def preflight(self):
        command=("import json,os,sys,numpy,scipy,scipy.linalg,threadpoolctl,zlib,resource;"
            "p=threadpoolctl.threadpool_info();assert all(x['num_threads']==1 for x in p);"
            "print(json.dumps({'python':sys.version,'executable':sys.executable,'numpy':numpy.__version__,"
            "'scipy':scipy.__version__,'zlib':zlib.ZLIB_RUNTIME_VERSION,'threadpools':p,"
            "'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),"
            "'CPU_limit':resource.getrlimit(resource.RLIMIT_CPU),'AS_limit':resource.getrlimit(resource.RLIMIT_AS)}))")
        folder=self.root/'dependency_preflight';folder.mkdir()
        with (folder/'stdout.log').open('xb') as stdout,(folder/'stderr.log').open('xb') as stderr:
            completed=subprocess.run([self.interpreter,'-c',command],cwd=folder,env=self.environment,
                stdout=stdout,stderr=stderr,timeout=CHILD_WALL_SECONDS,preexec_fn=child_setup,check=False)
        assert completed.returncode==0,'read-only dependency preflight failed; no science dispatched'
        result=json.loads((folder/'stdout.log').read_bytes())
        assert len(result['affinity'])==1 and result['CPU_limit']==[45,46] and result['AS_limit']==[1<<30,1<<30]
        save(self.root/'DEPENDENCY_PREFLIGHT.json',{'completed':True,'scope':'imports/version/limits only, no model/world/fit',
            'record':result,'stdout':pin((folder/'stdout.log').read_bytes()),'stderr':pin((folder/'stderr.log').read_bytes())})
        print(json.dumps({'event':'dependency_preflight_complete','python':result['python'],
                          'executable':result['executable'],'numpy':result['numpy'],'scipy':result['scipy']}),flush=True)

    def stage(self,phase,names,arguments,suffix=''):
        assert self.number<MAX_STAGES
        assert time.monotonic()-self.started+CHILD_WALL_SECONDS<TOTAL_WALL_SECONDS
        stage_id=f'e044-v6-{self.number:02d}-'+(suffix or phase.replace('_','-'))
        self.number+=1;folder=self.stages/stage_id;folder.mkdir()
        records=[self.index[name] for name in sorted(set(names))]
        assert any(r['logical_name']=='MODEL.private.json.gz' for r in records)
        manifest_path=folder/'LOGICAL_INPUTS.json';argument_path=folder/'ARGUMENTS.json'
        save(manifest_path,records);save(argument_path,arguments)
        packet_path=folder/'packet'
        self.packet.prepare(SimpleNamespace(prepared=self.prepared,destination=packet_path,
            authority=self.root/'AUTHORITY.json',logical_inputs=manifest_path,arguments=argument_path,
            phase=phase,stage_id=stage_id,remote_directory=str(packet_path)))
        packet_receipt=json.loads((packet_path/'PACKET_RECEIPT.json').read_bytes())
        assert packet_receipt['input_bytes']<=8<<20
        run=folder/'execution';run.mkdir();environment=dict(self.environment)
        environment['HEPTA_PRIVATE_INPUT_ROOT']=str(packet_path/'inputs')
        start=time.monotonic();usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
        attempt={'stage_id':stage_id,'phase':phase,'protocol':self.protocol_id,
            'request':packet_receipt['request'],'packet_receipt':pin((packet_path/'PACKET_RECEIPT.json').read_bytes()),
            'interpreter':self.interpreter,'provider':'authorized_bounded_rog_fallback','completed':False,
            'parent_nice':os.getpriority(os.PRIO_PROCESS,0),
            'child_nice_after_setup':max(15,os.getpriority(os.PRIO_PROCESS,0)),
            'child_affinity_after_setup':[min(os.sched_getaffinity(0))]}
        save(folder/'HOST_ATTEMPT.json',attempt)
        print(json.dumps({'event':'stage_start','stage_id':stage_id,'phase':phase}),flush=True)
        try:
            with (folder/'stdout.log').open('xb') as stdout,(folder/'stderr.log').open('xb') as stderr:
                process=subprocess.run([self.interpreter,str(packet_path/'source_entry.py')],cwd=run,env=environment,
                    stdout=stdout,stderr=stderr,timeout=CHILD_WALL_SECONDS,preexec_fn=child_setup,check=False)
            assert process.returncode==0,f'stage exited {process.returncode}; stopped without retry'
            receipt_path=run/'results'/'STAGE_COMPLETE.json';output_path=run/'results'/'STAGE_OUTPUTS.zip'
            complete=json.loads(receipt_path.read_bytes());output=output_path.read_bytes()
            assert complete['completed'] is True and complete['phase']==phase and complete['stage_id']==stage_id
            assert complete['protocol']==self.protocol_id and complete['request']==packet_receipt['request']
            assert complete['source_identity']==self.protocol['sources']['stage_entry.py']
            assert complete['outputs']==pin(output) and len(output)<=4<<20
            expected_inputs={r['logical_name']:r['identity'] for r in records};expected_inputs['PROTOCOL.json']=self.protocol_id
            assert complete['input_snapshot']==expected_inputs
            with zipfile.ZipFile(output_path) as archive:
                members=archive.namelist();assert len(members)==len(set(members))
                assert set(members)==set(complete['output_members'])
                for name in members:
                    raw=archive.read(name);assert len(raw)<=4<<20
                    self.put(name,raw,complete['output_members'][name],replace=phase=='finalize')
            usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
            item={**attempt,'completed':True,'wall_seconds':time.monotonic()-start,
                'child_total_CPU_seconds':usage_after.ru_utime+usage_after.ru_stime-usage_before.ru_utime-usage_before.ru_stime,
                'science_reported_CPU_seconds':complete['CPU_seconds'],
                'complete_receipt':pin(receipt_path.read_bytes()),'outputs':pin(output),
                'stdout':pin((folder/'stdout.log').read_bytes()),'stderr':pin((folder/'stderr.log').read_bytes()),
                'output_members':complete['output_members']}
            save(folder/'HOST_COMPLETE.json',item);self.completed.append(item)
            save(folder/'ARTIFACT_INDEX_AFTER.json',self.index)
            print(json.dumps({'event':'stage_complete','stage_id':stage_id,'CPU_seconds':item['child_total_CPU_seconds'],
                              'wall_seconds':item['wall_seconds'],'members':len(complete['output_members'])}),flush=True)
            return complete
        except BaseException as exc:
            failed_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            failure={**attempt,'completed':False,'exception_type':type(exc).__name__,'exception':str(exc),
                'wall_seconds':time.monotonic()-start,'original_failed_stage_preserved':True,'retry_performed':False,
                'child_total_CPU_seconds':failed_usage.ru_utime+failed_usage.ru_stime-usage_before.ru_utime-usage_before.ru_stime,
                'partial_files':{str(p.relative_to(folder)):pin(p.read_bytes()) for p in folder.rglob('*') if p.is_file() and p.stat().st_size<=4<<20}}
            save(folder/'HOST_FAILURE.json',failure)
            raise

    def family_inputs(self):
        names=['MODEL.private.json.gz','COMPILED.json']
        for label in self.raw_labels:
            name='FIT_'+label+'.json';names.append(name);row=self.load(name)
            assert row['label']==label
            if row['candidate'] is not None:names += [row['candidate']['file'],row['candidate']['recipe']['file']]
        return names

    def selected_learner_inputs(self):
        seal=self.load('CANDIDATES_SEALED.json');names=[]
        for chosen in seal['selected'].values():
            if chosen not in (None,'e6'):
                entry=seal['candidate_entries'][chosen];names += [entry['file'],entry['recipe']['file']]
        return names

    def full_inputs(self,staged=False):
        mat=self.load('FULL_MATERIALIZATION.json')
        names=['MODEL.private.json.gz','CANDIDATES_SEALED.json','FULL_MATERIALIZATION.json','FULL_BASE.private.json.gz']
        names += [row['file'] for row in mat['full_checkpoints'].values() if row is not None]
        if staged:names += [row['file'] for row in mat['staging'].values() if row is not None]
        return names

    def outcome_inputs(self):
        names=['MODEL.private.json.gz','CANDIDATES_SEALED.json','FULL_MATERIALIZATION.json','TEST_RANDOMNESS_AFTER_SEAL.json']
        for block in range(self.protocol['test_blocks']):
            receipt=f'TEST_BLOCK_{block:02d}.json';names += [receipt,self.load(receipt)['PMFs']['file']]
        return names

    def run(self):
        self.preflight()
        self.stage('compile',['MODEL.private.json.gz'],{})
        compiled=self.identity('COMPILED.json')
        for family in self.protocol['raw_families']:
            for anchor in self.protocol['anchors']:
                self.stage('fit',['MODEL.private.json.gz','COMPILED.json','MARGIN_PROBLEMS.private.npz'],
                    {'compiled':compiled,'family':family,'anchor':anchor},'fit-'+family.replace('_','-')+'-'+anchor)
        for block in range(2):
            self.stage('validate_train_block',self.family_inputs()+['TRAIN_PUBLICS.json'],
                {'compiled':compiled,'block':block},f'train-{block:02d}')
        block_ids=[self.identity(f'TRAIN_VALIDATION_BLOCK_{i:02d}.json') for i in range(2)]
        train_artifacts=[]
        for i in range(2):
            name=f'TRAIN_VALIDATION_BLOCK_{i:02d}.json';train_artifacts += [name,self.load(name)['PMF_records']['file']]
        self.stage('merge_train',self.family_inputs()+train_artifacts,{'compiled':compiled,'blocks':block_ids})
        self.stage('select',self.family_inputs()+['TRAIN_VALIDATION.json'],
            {'compiled':compiled,'training_validation':self.identity('TRAIN_VALIDATION.json')})
        seal=self.identity('CANDIDATES_SEALED.json')
        # No full original checkpoint bytes are read before this actual seal.
        self.put('ORIGINAL_CHECKPOINT.private.json.gz',self.args.original_checkpoint.read_bytes(),self.protocol['checkpoint'])
        self.stage('materialize',['MODEL.private.json.gz','CANDIDATES_SEALED.json',
            'MATERIALIZATION_FIXTURE.private.json','ORIGINAL_CHECKPOINT.private.json.gz']+self.selected_learner_inputs(),{'seal':seal})
        materialization=self.identity('FULL_MATERIALIZATION.json')
        self.stage('entropy',self.full_inputs(staged=True),{'seal':seal,'materialization':materialization})
        if 'NO_DIFFERENCE_TERMINAL.json' in self.index:
            assert 'TEST_RANDOMNESS_AFTER_SEAL.json' not in self.index
            result=self.load('NO_DIFFERENCE_TERMINAL.json');assert result['test_worlds_generated']==0
            return 'exact_no_difference',self.identity('NO_DIFFERENCE_TERMINAL.json')
        entropy=self.identity('TEST_RANDOMNESS_AFTER_SEAL.json')
        for block in range(32):
            self.stage('test_block',self.full_inputs()+['EVALUATION_LAW.private.json','TEST_RANDOMNESS_AFTER_SEAL.json'],
                {'block':block,'seal':seal,'materialization':materialization,'entropy':entropy},f'test-{block:02d}')
        blocks=[self.identity(f'TEST_BLOCK_{i:02d}.json') for i in range(32)]
        self.stage('aggregate',self.outcome_inputs(),{'blocks':blocks})
        aggregate=self.identity('GLOBAL_TEST_ENCLOSURE.json')
        for block in range(32):
            name=f'TEST_BLOCK_{block:02d}.json';row=self.load(name)
            self.stage('support_block',['MODEL.private.json.gz','GLOBAL_TEST_ENCLOSURE.json',name,
                row['PMFs']['file'],row['graphs']['file']],{'block':block,'aggregate':aggregate},f'support-{block:02d}')
        support_names=[f'TEST_SUPPORT_BLOCK_{i:02d}.json' for i in range(32)]
        self.stage('support_merge',['MODEL.private.json.gz','GLOBAL_TEST_ENCLOSURE.json']+support_names,
            {'aggregate':aggregate,'blocks':[self.identity(name) for name in support_names]})
        self.stage('statistics',self.outcome_inputs()+['GLOBAL_TEST_ENCLOSURE.json'],{'aggregate':aggregate})
        mat=self.load('FULL_MATERIALIZATION.json')
        self.stage('finalize',['MODEL.private.json.gz','GLOBAL_TEST_ENCLOSURE.json','GLOBAL_SUPPORT_CERTIFICATE.json',
            'STATISTICS.json','FULL_MATERIALIZATION.json','CANDIDATES_SEALED.json','FULL_BASE.private.json.gz']+
            [row['file'] for row in mat['staging'].values() if row is not None],
            {'aggregate':aggregate,'support':self.identity('GLOBAL_SUPPORT_CERTIFICATE.json'),'statistics':self.identity('STATISTICS.json')})
        assert self.number==MAX_STAGES
        return 'complete_fresh_test',self.identity('RESULT.json')

    def finish(self,status,result=None,error=None):
        artifact_index=save(self.root/'ARTIFACT_INDEX.json',self.index)
        child_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        final={'schema':'hepta-v6-bounded-rog-pipeline-result','status':status,'result_identity':result,
            'protocol':self.protocol_id,'authority':self.authority,'host_sources':self.host_hashes,
            'interpreter_executed':self.interpreter,'interpreter_realpath':self.interpreter_realpath,
            'stage_attempts':self.number,'stages_completed':len(self.completed),
            'stage_records':self.completed,'artifacts':artifact_index,'artifact_members':len(self.index),
            'completed_science_child_CPU_seconds':sum(x['child_total_CPU_seconds'] for x in self.completed),
            'all_children_CPU_seconds_including_failed_stage_and_dependency_preflight':child_usage.ru_utime+child_usage.ru_stime-self.initial_child_cpu,
            'coordinator_CPU_seconds':time.process_time()-self.cpu,'wall_seconds':time.monotonic()-self.started,
            'deadline_seconds':TOTAL_WALL_SECONDS,'error':error,'no_retry_performed':True,
            'cloud_scientific_execution':False,'production_adoption':False}
        save(self.root/'PIPELINE_RESULT.json',final)
        print(json.dumps({k:v for k,v in final.items() if k not in ('stage_records','authority','host_sources')}),flush=True)


def alarm_handler(signum,frame):raise TimeoutError('fixed coordinator wall deadline reached; no retry')


def main():
    parser=argparse.ArgumentParser()
    for name in ('prepared','authority','run-root','original-checkpoint'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--interpreter',required=True)
    args=parser.parse_args();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(600,601))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    signal.signal(signal.SIGALRM,alarm_handler);signal.alarm(TOTAL_WALL_SECONDS)
    pipeline=Pipeline(args)
    try:
        status,result=pipeline.run();pipeline.finish(status,result)
    except BaseException as exc:
        pipeline.finish('incomplete_stopped_without_retry',error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
        raise
    finally:signal.alarm(0)


if __name__=='__main__':main()
