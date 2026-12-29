"""Launch only this experiment's supervisor. No external jobs, signals or services."""
import selectors


def wait_path(path,deadline):
    while not path.exists():
        if time.monotonic()>=deadline:
            raise TimeoutError('orphan rendezvous')
        time.sleep(.04)


def power_run(record,helpers):
    os.environ.update(CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='owner-power-') as td:
        global additions
        root=Path(td).resolve()
        additions={}
        binary,lock,example=compile_guard(root,roots,pins,provided,files,guard,staged_materialize,cargo)
        code=raw_digest(binary.read_bytes())
        script=root/'lifecycle.py'
        durable(script,portable+b'\nraise SystemExit(power_worker(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3])))\n')
        store=root/'trusted'
        store.mkdir()
        durable(store/'writer.lock',b'writer-v1')
        durable(store/'code',code)
        worker=root/'original/actual'
        starts=[]
        def invoke(mode,fd=-1):
            return [sys.executable,'-I','-B',str(script),mode,str(root),str(fd)]
        def start(mode):
            capacity('reconstruct-'+mode,2*WEIGHT_BYTES)
            fd,x,heads,elapsed=deploy('0.1B',record,helpers)
            try:
                starts.append(elapsed)
                if mode=='supervisor':
                    durable(store/'events',x)
                    sync_folder(root)
                else:
                    require((store/'events').read_bytes()==x,'inputs')
                return subprocess.Popen(invoke(mode,fd),pass_fds=(fd,),stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE,text=True,stdin=subprocess.DEVNULL)
            finally:
                os.close(fd)
        observations=[]
        def probe(phase,busy):
            t=time.monotonic()
            while True:
                p=subprocess.run(invoke('probe'),input='',text=True,capture_output=True,timeout=20)
                if (p.returncode,p.stdout.strip())==(75,'locked') and not busy and time.monotonic()-t<10:
                    time.sleep(.05)
                    continue
                require((p.returncode,p.stdout.strip())==((75,'locked') if busy else (0,'free')),
                        ('probe',phase,p.returncode,p.stderr[:200]))
                observations.append([phase,p.returncode])
                break
        first=time.monotonic()
        supervisor=start('supervisor')
        try:
            with selectors.DefaultSelector() as ready:
                ready.register(supervisor.stdout,selectors.EVENT_READ)
                require(ready.select(600),'first deadline')
            message=supervisor.stdout.readline()
            if not message.startswith('prepared '):
                raise RuntimeError(('first supervisor',message[:180],supervisor.stderr.read()[-700:]))
            pending=json.loads(message[9:])
            require(pending['pending']==raw_digest((store/'pending').read_bytes()).hex(),'external pending')
            probe('supervisor-and-owner',True)
            supervisor.kill()
            killed=supervisor.wait(timeout=15)
            require(killed==-signal.SIGKILL,'unexpected process state')
            wait_path(worker/'orphan',time.monotonic()+12)
            probe('owner-alone',True)
            durable(worker/'release',b'close')
            wait_path(worker/'released',time.monotonic()+12)
            probe('closed',False)
        finally:
            if supervisor.poll() is None:
                supervisor.kill()
                supervisor.wait(timeout=10)
            if (worker/'orphan').is_file() and not (worker/'release').exists():
                durable(worker/'release',b'close')
        require(not (worker/'9.frame').exists() and not (store/'closed').exists(),'before recovery')
        second=time.monotonic()
        resume=start('resume')
        try:
            stdout,stderr=resume.communicate(timeout=600)
            require(resume.returncode==0 and stdout.strip()=='restored',
                    ('resume',resume.returncode,stderr[-850:]))
        finally:
            if resume.poll() is None:
                resume.kill()
                resume.wait(timeout=15)
        finished=time.monotonic()
        probe('after-resume',False)
        outcome=json.loads((store/'closed').read_bytes())
        require(outcome['pending']==pending['pending'] and (worker/'9.frame').is_file(),'completion')
        report=dict(scope='offline Deno 0.1B fresh supervisor',binary=code.hex(),lock=lock,tree=TREE,
                    example=example,additions=additions,process_exit=killed,lock_probes=observations,
                    before=pending,runner_limits=budgets,builds=starts,wall=[second-first,finished-second],
                    weights=[evidence['weights'],evidence['second']],inputs=evidence['inputs'],
                    patch=evidence['patch'],activated=False,published=False,**outcome)
        print('RESULT',encoded(report).decode(),flush=True)
