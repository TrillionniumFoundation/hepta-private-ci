"""0.1B experiment. The parent supplies pinned CPU construction functions, never model text."""
import gc
import fcntl
import time
import resource


def deploy(name,record,assets):
    import numpy as np
    size='0.1B'
    require(name==size and assets['SIZES'][size]==(1024,24),'expected 0.1B')
    basis=assets['basis']
    prepare=assets['prepare']
    x,_=assets['panel_input'](record['outcomes'])
    require(assets['dig'](x)==record['inputs'],'event source')
    inputs=assets['quant'](x[0]).astype('<i8').tobytes()
    require(raw_digest(inputs).hex()==evidence['inputs'] and len(inputs)==4096,'archived features')
    fd=os.memfd_create('owner-wal-physical',os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    started=time.monotonic()
    try:
        params,facts=prepare(size,record,basis(1024))
        require(facts['parameters']==100824092,'size')
        # Release each tensor after one sequential write to the kernel's RAM-backed file.
        checksum=sha256()
        with os.fdopen(os.dup(fd),'wb',buffering=0) as handle:
            for key in list(params):
                for arr in params.pop(key):
                    require(arr.dtype==np.dtype('<f4') and arr.flags.c_contiguous,'F32 contiguous')
                    require(handle.write(arr.data)==arr.nbytes,'short physical transfer')
                    checksum.update(arr.data)
        del params,arr
        gc.collect()
        require(checksum.hexdigest()==evidence['weights'] and os.fstat(fd).st_size==403296368,'full checksum')
        flags=0x01|0x08|0x02|0x04  # Linux: seal, write, shrink, grow.
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),flags)
        require(fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))==flags,'read-only memfd')
        count=28*1025*4
        heads=os.pread(fd,count,os.fstat(fd).st_size-count)
        require(raw_digest(heads).hex()==evidence['head'],'head identity')
        return fd,inputs,heads,time.monotonic()-started
    except BaseException:
        os.close(fd)
        raise


class WideController(Authority):
    def __init__(self,folder,code,fd,heads):
        self.reference=folder/'durable'
        self.reference.mkdir()
        self.work=folder/'actual'
        self.work.mkdir()
        (self.work/'intent').mkdir()
        self.fd=fd
        head=raw_digest(heads)
        self.core=head,channels(heads,1024),identity(bytes.fromhex(evidence['weights']),head,code),header(configuration(head))
        self.journal=self.core[3]
        self.previous=None
        self.pin=Z
        self.committed=[]
        self.packets=[]
        self.pending=None
        self.seals=[]
        self.trials=[]
        self.scores=sha256()
        self.lags=sha256()
        self.forward_count=0

    def command(self,binary,mode,stop,place=None):
        start=len(self.committed)
        require((start,stop,mode) in [(0,8,'crash'),(7,16,'resume')],'two process plan')
        if mode=='resume':
            mark,expected=self.recovery()
        else:
            mark='-'
            expected=raw_digest(b'').hex()
        return [str(binary),'1024','24',str(self.work),evidence['weights'],str(start),str(stop),
                self.prior(),'1',mode,mark,expected,str(self.fd)]

    def approve(self,packet):
        response=super().approve(packet)
        n=packet[0]
        require(n==self.forward_count+1,'duplicate forward')
        self.forward_count+=1
        require(self.pending[3]['after'].hex()==evidence['checkpoints'][n-1],'archived checkpoint')
        self.scores.update(struct.pack('<28q',*packet[4]))
        self.lags.update(struct.pack('<8q',*packet[5]))
        self.packets.clear()
        return response


def run_physical(record,assets):
    global external_events
    os.environ.update(CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='real-wal-') as td:
        root=Path(td).resolve()
        binary,lock,example=compile_guard(root,roots,pins,provided,files,guard,materialize,cargo)
        code=raw_digest(binary.read_bytes())
        fd,external_events,heads,construction=deploy('0.1B',record,assets)
        try:
            supervisor=WideController(root,code,fd,heads)
            t0=time.monotonic()
            supervisor.execute(binary,'crash',8)
            t1=time.monotonic()
            require(len(supervisor.committed)==7 and supervisor.pending is not None,'gap')
            prior_bytes=supervisor.pending[2]
            require((supervisor.work/'journal').read_bytes()==prior_bytes and len(prior_bytes)==3592,
                    'physical gap prefix')
            supervisor.execute(binary,'resume',16)
            t2=time.monotonic()
            require(supervisor.trials==[['crash',8,8,7,-9],['resume',16,8,9,0]],'single pass')
            require(supervisor.forward_count==16 and len(supervisor.committed)==16,'coverage')
            require(supervisor.scores.hexdigest()==evidence['logit_sha256'] and
                    supervisor.lags.hexdigest()==evidence['prediction_sha256'],'native output identity')
            require(supervisor.journal.startswith(prior_bytes) and
                    raw_digest(supervisor.journal).hex()==evidence['calculated_journal'],'final journal')
            frames=[(supervisor.work/f'{j}.frame').read_bytes() for j in range(1,17)]
            require([raw_digest(b).hex() for b in frames]==[r['frame'] for r in supervisor.committed],
                    'physically retained witnesses')
            require(all(len(b)==196816 for b in frames),'full frame shape')
            report=dict(scope='offline 0.1B single writer',binary=code.hex(),tree=TREE,lock=lock,example=example,
                weights=evidence['weights'],one_memfd_bytes=os.fstat(fd).st_size,
                memfd_seals=fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034)),head=evidence['head'],inputs=evidence['inputs'],
                callbacks=supervisor.forward_count,logits=supervisor.scores.hexdigest(),lag=supervisor.lags.hexdigest(),
                pending_bytes=(supervisor.reference/'8.intent').stat().st_size,state_bytes=len(frames[0]),
                journal_bytes=len(supervisor.journal),trials=supervisor.trials,matched_checkpoints=16,
                journal=raw_digest(supervisor.journal).hex(),committed=supervisor.committed,seals=supervisor.seals,
                construction_seconds=construction,child_seconds=[t1-t0,t2-t1],
                maxrss_kib_parent=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                maxrss_kib_children_including_build=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                published=False,activated=False)
            print('RESULT',json.dumps(report,separators=(',',':'),sort_keys=True),flush=True)
        finally:
            os.close(fd)
