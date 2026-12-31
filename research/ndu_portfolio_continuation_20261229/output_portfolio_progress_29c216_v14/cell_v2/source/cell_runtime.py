"""One bounded local role; source admission precedes every output mutation."""
from pathlib import Path
import argparse,os,resource,signal,sys,time,traceback
import cell_contract as K
import cell_io as I


ROLE_LIMITS={
    'producer':{'work_seconds':120,'close_seconds':60,'absolute_seconds':180,
                'cpu_soft_seconds':90,'cpu_hard_seconds':120},
    'reader':{'work_seconds':240,'close_seconds':60,'absolute_seconds':300,
              'cpu_soft_seconds':210,'cpu_hard_seconds':240},
}


class Clock:
    def __init__(self,role):
        self.limits=dict(ROLE_LIMITS[role])
        self.started=time.monotonic_ns()
        self.absolute=self.started+self.limits['absolute_seconds']*1_000_000_000
        self.close_state=None;self.phase='initialization';self.first_work_alarm=None
        for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGXFSZ):
            signal.signal(sig,self.work_alarm)
        signal.setitimer(signal.ITIMER_REAL,self.limits['work_seconds'])

    @staticmethod
    def hard_close(signum,frame):os._exit(124)

    def close(self):
        candidate=min(self.absolute,time.monotonic_ns()+60_000_000_000)
        previous=self.close_state
        end=candidate if previous is None else min(candidate,previous[0])
        # A complete tuple is published before unconditional re-arming.
        self.close_state=(end,)
        for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGXFSZ):
            signal.signal(sig,self.hard_close)
        remaining=end-time.monotonic_ns()
        if remaining<=0:os._exit(124)
        signal.setitimer(signal.ITIMER_REAL,remaining/1_000_000_000)

    def work_alarm(self,signum,frame):
        phase=self.phase;observed=time.monotonic_ns();self.close()
        if self.first_work_alarm is None:
            self.first_work_alarm={'signal':int(signum),'observed_monotonic_ns':observed,'phase':phase}
        raise TimeoutError('Registered work signal; closure is already armed')

    def guard(self):
        if self.close_state is not None or time.monotonic_ns()-self.started>=self.limits['work_seconds']*1_000_000_000:
            self.close();raise TimeoutError('No new work after work deadline')

    def phase_set(self,value):self.guard();self.phase=value


class Runtime:
    def __init__(self,args,role,clock):
        self.clock=clock;self.role=role;self.out=None;self.records={}
        self.reserved=(0,0);self.completed_bytes=0;self.parent=None
        self.source=Path(__file__).resolve().parent;self.source_sha=args.source_sha
        resource.setrlimit(resource.RLIMIT_CPU,(clock.limits['cpu_soft_seconds'],clock.limits['cpu_hard_seconds']))
        resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20))
        resource.setrlimit(resource.RLIMIT_FSIZE,(K.FILE_CAP,K.FILE_CAP))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        cpus=os.sched_getaffinity(0);I.need(bool(cpus),'Available CPU')
        os.sched_setaffinity(0,{min(cpus)})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
        self.before=I.source_snapshot(self.source,args.source_sha)
        target=Path(args.out)
        I.need(target.is_absolute() and target.name not in ('','.','..'),'Absolute new output')
        parent=target.parent.resolve(strict=True);target=parent/target.name
        I.need(str(target)==args.out and not target.exists(),'Canonical create-only output')
        I.disjoint(self.source,target)
        review_path=Path(args.review).resolve(strict=True);I.disjoint(target,review_path)
        review_raw,review_record=I.read(review_path,1<<20)
        I.need(K.pin(review_raw)['sha256']==args.review_sha,'Root review original SHA')
        review=K.strict_json(review_raw,1<<20)
        expected={'schema':'ndu.q4.cell-root-review.v1','approved':True,'role':role,
            'source_manifest_sha256':args.source_sha,'input_sha256':K.INPUT_SHA,
            'output_root':str(target),'producer_admission_sha256':
                args.producer_admission_sha if role=='reader' else None,'actual':None}
        I.need(I.same(review,expected),'Exact role/source/input/output root review')
        self.input_raw,self.input_record=I.read(self.source/'CELL_INPUT.json',1<<16)
        K.input_original(self.input_raw)
        self.input_records={'root_review':review_record,'fixed_input':self.input_record}
        if role=='reader':
            from cell_saved_origin import ProducerOriginals
            self.parent=ProducerOriginals(args,self.source,args.source_sha,target,clock.guard)
            self.input_records['producer_admission']=self.parent.admission_record
        # All source, input and namespace checks above are read-only.
        clock.guard();target.mkdir(mode=0o700);self.out=target
        self.emit('ROOT_REVIEW.original.json',review_raw)
        self.emit('SOURCE_BEFORE.json',I.encode(self.before))
        self.emit('SOURCE_ORIGINALS.zip',I.source_zip(self.source,self.before))
        self.emit('INPUT_SNAPSHOTS_BEFORE.json',I.encode(self.input_records))
        request={'schema':'ndu.q4.cell-local-request.v1','role':role,
            'argv':sys.argv,'cwd':os.getcwd(),'executable':sys.executable,
            'runtime_kind':'root_local_process','source_root':str(self.source),
            'output_root':str(target),'source_manifest_sha256':args.source_sha,
            'producer_root':None if self.parent is None else str(self.parent.root)}
        self.emit('REQUEST.json',I.encode(request))
        if self.parent is not None:
            self.emit('PRODUCER_ADMISSION.original.json',self.parent.admission_raw)
            self.emit('PRODUCER_SNAPSHOT_BEFORE.json',I.encode(self.parent.snapshot))

    def emit(self,name,raw):
        I.relative(name);I.need(type(raw) is bytes and len(raw)<=K.FILE_CAP,'Bounded complete output bytes')
        I.need(self.out is not None and name not in self.records,'Owned new artifact')
        closing=self.clock.close_state is not None
        byte_cap=K.TOTAL_CAP if closing else K.TOTAL_CAP-(4<<20)
        file_cap=K.MAX_FILES if closing else K.MAX_FILES-8
        old=self.reserved;new=(old[0]+len(raw),old[1]+1)
        I.need(new[0]<=byte_cap and new[1]<=file_cap,'Nonrefundable bytes and file slots')
        self.reserved=new
        path=self.out/name;path.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(raw)
            while view:
                count=os.write(fd,view);I.need(count>0,'Complete write');view=view[count:]
            os.fsync(fd)
        finally:os.close(fd)
        again,_=I.read(path,K.FILE_CAP);I.need(again==raw,'Exact complete output readback')
        self.records[name]=K.pin(raw);self.completed_bytes+=len(raw)

    def fetch_own(self,name):
        self.clock.guard();I.relative(name);I.need(name in self.records,'Existing full artifact')
        raw,_=I.read(self.out/name,K.FILE_CAP)
        I.need(I.same(K.pin(raw),self.records[name]),'Original output stable before use')
        return raw

    def finish(self,result):
        self.clock.close()
        after=I.source_snapshot(self.source,self.source_sha)
        I.need(I.same(after,self.before),'Complete source bytes and tokens unchanged')
        inputs={}
        for key,record in self.input_records.items():
            _,current=I.read(record['path'],record['cap'])
            I.need(I.same(current,record),'Every input original unchanged');inputs[key]=current
        if self.parent is not None:
            self.emit('PRODUCER_SNAPSHOT_AFTER.json',I.encode(self.parent.after()))
        self.emit('INPUT_SNAPSHOTS_AFTER.json',I.encode(inputs))
        self.emit('SOURCE_AFTER.json',I.encode(after))
        self.emit('RESULT.json',I.encode(result))
        process={'schema':'ndu.q4.cell-local-process.v1','role':self.role,'status':'COMPLETE',
            'source_manifest_sha256':self.source_sha,'elapsed_ns':time.monotonic_ns()-self.clock.started,
            'first_work_alarm':self.clock.first_work_alarm,'preservation_errors':[],
            'runtime_kind':'root_local_process','pid':os.getpid(),'single_cpu':len(os.sched_getaffinity(0))==1,
            'cpu_soft_seconds':self.clock.limits['cpu_soft_seconds'],
            'cpu_hard_seconds':self.clock.limits['cpu_hard_seconds'],'address_space_bytes':768<<20,
            'work_seconds':self.clock.limits['work_seconds'],'close_seconds':60,
            'absolute_seconds':self.clock.limits['absolute_seconds'],
            'mathematical_actual_inherited':False}
        self.emit('PROCESS.json',I.encode(process))
        names,_=I.inventory(self.out)
        I.need(names==sorted(self.records),'No partial or undeclared success artifact')
        output={'schema':'ndu.q4.cell-output-manifest.v1','files':dict(self.records),
                'total_bytes':self.completed_bytes}
        self.emit('OUTPUT_MANIFEST.json',I.encode(output))
        receipt={'schema':'ndu.q4.cell-local-receipt.v1','role':self.role,'passed':True,
            'source_manifest_sha256':self.source_sha,'output_manifest':self.records['OUTPUT_MANIFEST.json'],
            'result':self.records['RESULT.json'],'process':self.records['PROCESS.json'],
            'external_exit_and_full_logs_required':True,'actual':None}
        raw=I.encode(receipt);self.emit('RECEIPT.json',raw)
        sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
        # Keep the original absolute hard-close armed through interpreter exit.

    def fail(self):
        self.clock.close();errors=[];original=traceback.format_exc().encode('utf-8')
        try:self.emit('ERROR.original.txt',original)
        except BaseException as exc:errors.append({'artifact':'ERROR.original.txt','error':type(exc).__name__})
        events=sorted(n for n in self.records if n.startswith('events/') and n.endswith('.json'))
        last=events[-1] if events else None
        diagnostic={'schema':'ndu.q4.cell-failed-prefix.v1','status':'FAILED','prefix_status':'PREFIX_HOLD',
            'role':self.role,'elapsed_ns':time.monotonic_ns()-self.clock.started,
            'first_work_alarm':self.clock.first_work_alarm,'phase':self.clock.phase,
            'nonrefundable_reserved_bytes':self.reserved[0],'nonrefundable_reserved_slots':self.reserved[1],
            'completed_bytes':self.completed_bytes,'completed_files':dict(self.records),
            'last_complete_proposal_event':None if last is None else {'file':last,'pin':self.records[last]},
            'prefix_independent_reader_implemented':False,'continuous_gap_actual_qualified':False,
            'producer_commit_is_only_a_proposal':True,'preservation_errors':errors,'actual':None}
        try:self.emit('FAILURE_PROCESS.json',I.encode(diagnostic))
        except BaseException as exc:errors.append({'artifact':'FAILURE_PROCESS.json','error':type(exc).__name__})
        sys.stderr.buffer.write(I.encode({'passed':False,'status':'FAILED','prefix_status':'PREFIX_HOLD',
                                        'preservation_errors':errors,'actual':None}))
        sys.stderr.buffer.flush()


def dispatch(role,body):
    clock=Clock(role);runtime=None
    try:
        parser=argparse.ArgumentParser()
        for name in ('out','source-sha','review','review-sha'):parser.add_argument('--'+name,required=True)
        if role=='reader':
            for name in ('producer-root','producer-admission','producer-admission-sha'):
                parser.add_argument('--'+name,required=True)
        args=parser.parse_args();runtime=Runtime.__new__(Runtime)
        Runtime.__init__(runtime,args,role,clock)
        clock.phase_set('mathematical_work');result=body(runtime)
        runtime.finish(result);return 0
    except BaseException:
        clock.close()
        if runtime is not None and getattr(runtime,'out',None) is not None:runtime.fail()
        else:
            sys.stderr.write(traceback.format_exc());sys.stderr.flush()
        return 1
