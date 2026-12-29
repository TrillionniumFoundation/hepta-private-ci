"""One create-only, bounded saved-data stage. It never launches other work.

All numerical-model/native/codec modules are absent from this import closure.
At the absolute closing deadline _exit(124) bypasses implicit I/O finalizers.
"""
from pathlib import Path
import argparse, fcntl, json, os, resource, signal, sys, time, traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import h2_saved_contract as C
import h2_saved_io as io


class ReaderDeadlineExceeded(RuntimeError):
    """Not an OSError: directory-library OSError handlers cannot swallow it."""


class Budget:
    def __init__(self,entry,limits):
        self.entry=entry;self.limits=limits;self.work_end=entry+limits['work_wall']
        self.total_end=self.work_end+limits['close_wall'];self.close_end=None
        self.phase='work';self.work_expired=False
        signal.signal(signal.SIGALRM,self.expire);signal.signal(signal.SIGXCPU,self.expire)
        self.arm(self.work_end)

    def arm(self,end):
        remaining=end-time.monotonic()
        if remaining<=0:
            if self.phase=='closing':os._exit(124)
            self.work_expired=True;self.begin_close();raise ReaderDeadlineExceeded('Fixed saved-reader work deadline')
        signal.setitimer(signal.ITIMER_REAL,remaining)

    def expire(self,signum,frame):
        if self.phase=='closing':
            if time.monotonic()>=self.close_end:os._exit(124)
            self.arm(self.close_end)
            raise ReaderDeadlineExceeded('Saved-reader signal during original closing interval '+str(signum))
        self.work_expired=True;self.begin_close()
        raise ReaderDeadlineExceeded('Saved-reader fixed work signal '+str(signum))

    def work(self):
        if self.phase!='work' or self.work_expired:raise ReaderDeadlineExceeded('Mathematical/readback work permanently closed')
        if time.monotonic()>=self.work_end:
            self.work_expired=True;self.begin_close();raise ReaderDeadlineExceeded('Fixed saved-reader work deadline')

    def begin_close(self):
        if self.phase!='closing':
            # Neither a caught signal nor a later exception starts another 60s.
            self.close_end=min(self.total_end,time.monotonic()+self.limits['close_wall'])
            self.phase='closing'
        self.close()
        self.arm(self.close_end)

    def close(self):
        if self.phase!='closing':raise RuntimeError('Explicit fixed closing phase required')
        if time.monotonic()>=self.close_end:os._exit(124)

    def checkpoint(self):
        return self.work() if self.phase=='work' else self.close()


class Writer:
    def __init__(self,root,budget,global_before):
        self.root=root;self.budget=budget;self.used=0;self.names=set();self.global_before=global_before;self.external=0
    def reserve(self,n):
        self.budget.checkpoint()
        io.require(type(n) is int and n>=0 and self.used+n<=C.OUTPUT_CAP
            and self.global_before+self.external+self.used+n<=C.GLOBAL_OUTPUT_CAP,
            'shared stage and complete multi-stage output byte caps')
        self.used+=n
    def reserve_external(self,n):
        self.budget.close();io.require(type(n) is int and n>=0
            and self.global_before+self.used+self.external+n<=C.GLOBAL_OUTPUT_CAP,'pre-write archive/receipt global byte cap')
        self.external+=n
    def raw(self,name,raw):
        self.budget.checkpoint();io.relative(name)
        io.require('/' not in name and name not in self.names and len(self.names)<65536,'unique flat owned original')
        self.names.add(name);self.reserve(len(raw));return io.write(self.root/name,raw,C.OUTPUT_CAP)
    def json(self,name,value):return self.raw(name,io.encoded(value))


def configure(limits):
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
    cpus=sorted(os.sched_getaffinity(0));io.require(bool(cpus),'one permitted reader CPU')
    os.sched_setaffinity(0,{cpus[0]})
    resource.setrlimit(resource.RLIMIT_CPU,tuple(limits['cpu']))
    resource.setrlimit(resource.RLIMIT_AS,(limits['as_bytes'],limits['as_bytes']))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(C.ZIP_CAP,C.ZIP_CAP))
    return {'python':sys.version,'executable':sys.executable,'resolved_executable':str(Path(sys.executable).resolve()),
        'platform':sys.platform,'uname':list(os.uname()),'affinity':sorted(os.sched_getaffinity(0)),
        'initial_allowed_affinity':cpus,'affinity_selection':'minimum initially permitted CPU, unchanged V1 policy',
        'resources':limits,'archive_file_cap':C.ZIP_CAP,'owned_uncompressed_output_cap':C.OUTPUT_CAP,
        'complete_multistage_output_cap':C.GLOBAL_OUTPUT_CAP,'parallel_workers':1,
        'candidate_imports':0,'numerical_replays':0}


def producer_source(root):
    """Original files only. No import of its admission or scientific modules."""
    raw=io.read(Path(root)/'SOURCE_MANIFEST.json',C.SOURCE_CAP)
    io.require(io.pin(raw)['sha256']==C.PRODUCER_SHA,'fixed original H2 source manifest')
    value=io.decode(raw,C.SOURCE_CAP);files=value['files'];total=len(raw)
    io.require(type(files) is dict and 0<len(files)<=512,'bounded original frozen source closure')
    for name,p in sorted(files.items()):
        io.relative(name);data=io.read(Path(root)/name,C.SOURCE_CAP,p);total+=len(data)
        io.require(total<=C.SOURCE_CAP,'complete original source cap')
    active={p.relative_to(root).as_posix() for d in ('source','executor') for p in (Path(root)/d).rglob('*.py')}
    io.require(not active-{n for n in files if n.endswith('.py')},'no unmanifested old executable source')
    return {'manifest_sha256':C.PRODUCER_SHA,'members':len(files),'bytes':total,'files':files}


def original_controls(source_root,math_root,writer,*,require_live_source):
    p=Path(source_root)/'provenance/actual';math=Path(math_root)
    result={}
    for real,saved in (('PROCESS.json','MATH_PROCESS.original.json'),('RESULT.json','MATH_RESULT.original.json')):
        raw=io.read(math/real,C.FILE_CAP);io.require(raw==io.read(p/saved,C.FILE_CAP),'actual original math '+real)
        result[real]=io.pin(raw)
    before=io.read(math/'SOURCE_BEFORE.json',C.SOURCE_CAP);after=io.read(math/'SOURCE_AFTER.json',C.SOURCE_CAP)
    io.require(before==after,'complete original successful math source before/after exact bytes')
    result['SOURCE_BEFORE.json']=io.pin(before);result['SOURCE_AFTER.json']=io.pin(after)
    source=io.decode(before,C.SOURCE_CAP)
    io.require(source['manifest_sha256']==C.PRODUCER_SHA,'old actual math source identity')
    if require_live_source:
        now=producer_source(C.OLD_SOURCE);io.require(io.exact(now,source),'original complete producer sources still same bytes')
        writer.json('PRODUCER_SOURCE_BEFORE.json',now)
    envraw=io.read(math/'ENVIRONMENT.json',C.FILE_CAP);env=io.decode(envraw,C.FILE_CAP)
    import numpy as np
    io.require(np.__version__==env['lock']['numpy_version'],'same saved NumPy ABI for inert dtype/NPZ only')
    writer.json('SAVED_INPUT_ADMISSION.json',{'original_controls':result,'original_environment':io.pin(envraw),
        'analysis_numpy_version':np.__version__,'analysis_numpy_file':str(Path(np.__file__).resolve()),
        'source_before':source,'original_math_passed':True,'original_outer_passed':False,
        'candidate_imports':0,'read_only_numpy_uses':'dtype/shape/buffer/NPZ parsing; no model/DP/gradient'})
    return source


def main():
    entry=time.monotonic()
    p=argparse.ArgumentParser()
    for name in ('root','source-sha','binding','binding-sha','stage','output'):p.add_argument('--'+name,required=True)
    for name in ('plan','plan-sha','task','completions','completions-sha'):p.add_argument('--'+name)
    a=p.parse_args();io.require(a.stage in C.RESOURCE,'one predeclared saved stage')
    limits=C.RESOURCE[a.stage];environment=configure(limits);budget=Budget(entry,limits)
    root=Path(a.root).resolve(strict=True);out=Path(a.output)
    io.require(root==Path(C.NEW_ROOT)/'source_package' and out.is_absolute(),'fixed independent owned source/output')
    error=None;secondary=[];returned=None;journal=None;writer=None;source_before=None;index_after=None
    archive=None;journal_pin=None;old_source_before=None;lockfd=None
    inventory=None;inventory_pin=None;plan_progress={};output_traversal={}
    try:
        budget.work()
        io.require(out.parent==Path(C.NEW_ROOT)/'first_saved_readback_v1r1' and out.parent.is_dir(),
            'fixed installed existing stage parent')
        lockfd=os.open(out.parent/'STAGES.lock',os.O_RDWR|os.O_CREAT|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
        fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        os.fsync(lockfd);io.sync_dir(out.parent)
        total=files=0
        from h2_saved_inventory import walk_files
        for path,name,stat in walk_files(out.parent,budget.work,file_cap=500000,
                byte_cap=C.GLOBAL_OUTPUT_CAP,metrics=output_traversal):
            total+=stat[2];files+=1
            io.require(total<=C.GLOBAL_OUTPUT_CAP and files<=500000,'bounded complete existing stage outputs')
        out=io.exclusive_dir(out);writer=Writer(out,budget,total)
        writer.json('GLOBAL_OUTPUT_BEFORE.json',{'bytes':total,'files':files,'maximum':C.GLOBAL_OUTPUT_CAP,
            'exclusive_stage_lock':str(out.parent/'STAGES.lock'),'automatic_concurrent_workers':False,
            'traversal':output_traversal})
        writer.json('REQUEST.json',vars(a));writer.json('ENVIRONMENT.json',environment)
        source_before=io.source_inventory(root,a.source_sha);writer.json('SOURCE_BEFORE.json',source_before)
        from h2_saved_admission import binding as admit_binding
        binding=admit_binding(a.binding,a.binding_sha,a.source_sha)
        io.require(Path(binding['output_root'])==out.parent,'one direct child of the new owned output root')
        ident=a.stage if a.stage in ('plan','join') else a.task
        io.require(out.name==ident and (a.stage in ('plan','join') or type(a.task) is str),'fixed stage output name')
        writer.raw('ROOT_BINDING.original.json',io.read(a.binding,1<<20))
        old_source_before=original_controls(root,binding['math_root'],writer,require_live_source=a.stage in ('plan','join'))
        journal=io.Journal(out/'JOURNAL.jsonl',budget.work,writer.reserve)
        if a.stage=='plan':
            io.require(all(x is None for x in (a.plan,a.plan_sha,a.task,a.completions,a.completions_sha)),
                'plan has no task/completion input')
            from h2_saved_admission import historical
            actual=historical(root,writer.raw,budget.work);writer.json('HISTORICAL_ADMISSION.json',actual)
            io.require(io.exact(actual['source_before'],old_source_before),'same old outer/math source inventory')
            from h2_saved_plan import make_plan
            inventory=io.Journal(out/'INPUT_FILES.jsonl',budget.work,writer.reserve,
                block_lines=C.INVENTORY_BLOCK_LINES,block_bytes=C.INVENTORY_BLOCK_BYTES)
            plan,pp=make_plan(binding,a.source_sha,out,journal,budget.work,
                inventory=inventory,progress_state=plan_progress)
            returned={'schema':'ndu.H2.saved-plan.result.v1','complete_plan':True,'plan':pp,
                'task_count':len(plan['tasks']),'task_counts':{k:sum(t['kind']==k for t in plan['tasks']) for k in C.SHARD_LIMITS},
                'aggregate_declared_worker_wall_upper_seconds':sum(C.RESOURCE[t['kind']]['work_wall']+
                    C.RESOURCE[t['kind']]['close_wall'] for t in plan['tasks']),
                'complete_plan_index':C.INDEX_PIN,'original_outer_state':'failed','old_math_passed':True,
                'new_scientific_calls':0,'no_runtime_speed_guarantee':True}
        else:
            io.require(type(a.plan) is str and type(a.plan_sha) is str,'actual immutable plan required')
            from h2_saved_plan import read_plan
            plan,index=read_plan(a.plan,a.plan_sha,binding,a.source_sha)
            if a.stage=='join':
                io.require(a.task is None and type(a.completions) is str and type(a.completions_sha) is str,
                    'one complete actual-stage custody binding')
                writer.raw('COMPLETIONS.original.json',io.read(a.completions,C.PLAN_CAP))
                from h2_saved_completion import join_completed
                returned=join_completed(binding,root,a.source_sha,a.binding,a.binding_sha,plan,a.plan,a.plan_sha,
                    a.completions,a.completions_sha,writer.raw,journal,budget.work)
            else:
                io.require(a.completions is None and a.completions_sha is None,'workers consume no other worker results')
                matches=[t for t in plan['tasks'] if t['id']==a.task]
                io.require(len(matches)==1 and matches[0]['kind']==a.stage,'one exact planned immutable slice')
                from h2_saved_tasks import run_task
                returned=run_task(a.stage,matches[0],plan,index,journal,budget.work)
        budget.work()
        writer.json('RESULT.json',returned)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        budget.begin_close()
        if writer is not None:
            def close_step(name,fn):
                budget.close()
                try:
                    value=fn();budget.close();return value
                except BaseException as exc:
                    secondary.append({'phase':name,'error':{'type':type(exc).__name__,'message':str(exc)}})
                    budget.close();return None
            if error is not None:close_step('error',lambda:writer.json('ERROR.json',error))
            if inventory is not None:
                inventory.checkpoint=budget.close
                inventory_pin=close_step('inventory_close',inventory.close)
                close_step('inventory_status',lambda:writer.json('INVENTORY_STATUS.json',{
                    'complete_tree':returned is not None and bool(returned.get('complete_plan')),
                    'original_primary_error':error,'inventory':inventory_pin,
                    'planning_progress':plan_progress,'policy':C.INVENTORY_POLICY,
                    'prefix_is_complete_snapshot':returned is not None and bool(returned.get('complete_plan'))}))
            if journal is not None:
                journal.checkpoint=budget.close
                journal_pin=close_step('journal_close',journal.close)
            after=close_step('source_after',lambda:io.source_inventory(root,a.source_sha))
            if after is not None:
                close_step('source_after_original',lambda:writer.json('SOURCE_AFTER.json',after))
                if not io.exact(after,source_before):secondary.append({'phase':'source_after_compare','error':'source changed'})
            index_after=close_step('index_after',lambda:io.stream_pin(Path(C.MATH_ROOT)/'evidence/INDEX.json',C.INDEX_CAP,budget.close))
            if index_after is not None and not io.exact(index_after,C.INDEX_PIN):
                secondary.append({'phase':'index_after_compare','error':'original INDEX changed'})
            if old_source_before is not None and a.stage in ('plan','join'):
                old_after=close_step('producer_source_after',lambda:producer_source(C.OLD_SOURCE))
                if old_after is not None:
                    close_step('producer_source_after_original',lambda:writer.json('PRODUCER_SOURCE_AFTER.json',old_after))
                    if not io.exact(old_after,old_source_before):secondary.append({'phase':'producer_source_compare','error':'old source changed'})
            if returned is None:close_step('missing_return',lambda:writer.json('RESULT.json',{'complete':False,'error':error}))
            usage=resource.getrusage(resource.RUSAGE_SELF)
            passed=error is None and not secondary and returned is not None and journal_pin is not None
            process={'schema':'ndu.H2.saved-stage.process.v1','passed_before_archive':passed,
                'reader_source_manifest_sha256':a.source_sha,'binding_sha256':a.binding_sha,'stage':a.stage,'task':a.task,
                'error':error,'preservation_errors':list(secondary),'journal':journal_pin,'index_after':index_after,
                'inventory':inventory_pin,'planning_progress':plan_progress,
                'wall_seconds':time.monotonic()-entry,'user_cpu_seconds':usage.ru_utime,
                'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
                'work_expired':budget.work_expired,'absolute_closing_deadline':budget.close_end,
                'deadline_is_monotonic_process_local':True,'fixed_limits':limits,'new_scientific_calls':0}
            close_step('process',lambda:writer.json('PROCESS.json',process))
            if not secondary:
                def preserve():
                    writer.reserve_external(C.ZIP_CAP)
                    value=io.small_archive(out,out.with_name(out.name+'.original.zip'),budget.close)
                    writer.external-=C.ZIP_CAP-value['archive']['bytes']
                    return value
                archive=close_step('complete_small_archive',preserve)
            passed=passed and not secondary and archive is not None
            receipt={'schema':'ndu.H2.saved-stage.receipt.v1','passed':passed,'reader_source_manifest_sha256':a.source_sha,
                'binding_sha256':a.binding_sha,'output':str(out),'stage':a.stage,'task':a.task,
                'error':error,'preservation_errors':list(secondary),'archive':archive,'new_scientific_calls':0,
                'old_outer_passed':False,'old_readback_passed':False}
            budget.close();receipt_raw=io.encoded(receipt);writer.reserve_external(len(receipt_raw))
            rp=io.write(out.with_name(out.name+'.RECEIPT.json'),receipt_raw,C.FILE_CAP)
            budget.close();print(json.dumps({'passed':passed,'receipt_sha256':rp['sha256']},separators=(',',':')),flush=True)
            budget.close();os._exit(0 if passed else 1)
        budget.close();print(json.dumps({'passed':False,'error':error,'receipt_available':False}),flush=True)
        budget.close();os._exit(1)


if __name__=='__main__':main()
