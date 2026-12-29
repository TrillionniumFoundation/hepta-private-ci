"""Apply the already checked native HIA edit to a second sealed file after tick 8."""
def install_after(old_fd,old_heads,n):
    require(n==8,'bridge position')
    capacity('before-patch',WEIGHT_BYTES)
    new_heads,patch=heads_after(old_heads,sum(evidence['y'][:4]))
    require(raw_digest(patch).hex()==evidence['patch'] and raw_digest(new_heads).hex()==evidence['head2'],
            'HIA row and bias')
    fd=os.memfd_create('pred-second',os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    try:
        proof=sha256()
        start=0
        limit=WEIGHT_BYTES-len(new_heads)
        while start<limit:
            buf=os.pread(old_fd,min(limit-start,1<<20),start)
            require(buf and os.write(fd,buf)==len(buf),'copy')
            proof.update(buf)
            start+=len(buf)
        require(os.write(fd,new_heads)==len(new_heads),'patched heads')
        proof.update(new_heads)
        require(proof.hexdigest()==evidence['second'] and os.fstat(fd).st_size==WEIGHT_BYTES,'HIA model')
        fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
        require(fcntl.fcntl(fd,getattr(fcntl,'F_GET_SEALS',1034))==15,'sealed child')
        require(os.pread(fd,len(new_heads),limit)==new_heads,'physical heads')
        return fd,new_heads
    except BaseException:
        os.close(fd)
        raise


class TwoStage(WideController):
    def command(self,binary,mode,stop,place=None):
        generation=1 if mode=='advance' else 2
        start=len(self.committed)
        require((start,stop,mode) in ((0,8,'advance'),(8,9,'crash'),(8,16,'resume')),'switch plan')
        expected=raw_digest(b'').hex()
        mark='-'
        if mode=='resume':
            mark,expected=self.recovery()
        return [str(binary),str(D),str(LAYERS),str(self.work if place is None else place),
                evidence['weights' if generation==1 else 'second'],str(start),str(stop),
                self.prior(),str(generation),mode,mark,expected,str(self.fd)]

    def approve(self,packet):
        response=super().approve(packet)
        self.hidden.update(struct.pack('<1024q',*packet[3]))
        if packet[0]>8:
            prior=project(self.original,packet[3])
            require([j for j,(a,b) in enumerate(zip(prior,packet[4])) if a!=b]==[8],'readout mask')
            self.effects.append([prior[8],packet[4][8]])
        return response

    def refusals(self,binary,old_fd=None):
        cmd=self.command(binary,'crash' if old_fd is not None else 'resume',9 if old_fd is not None else 16)
        (self.work/'events.i64').write_bytes(events(int(cmd[6])))
        cases=([(8,'1','wrong generation or window'),(4,evidence['weights'],'wrong version binding'),
                (12,str(old_fd),'physical version mismatch')] if old_fd is not None else
               [(8,'1','wrong generation or window'),(7,'00'*32,'old confirmed frame changed'),
                (10,'00'*32,'new segment or pending pin changed'),(11,'00'*32,'new segment or pending pin changed')])
        def snapshot():
            return {str(p.relative_to(self.work)):(raw_digest(p.read_bytes()),p.stat().st_mtime_ns)
                    for p in self.work.rglob('*') if p.is_file()}
        before=snapshot()
        for pos,value,reason in cases:
            test=cmd.copy()
            test[pos]=value
            proc=subprocess.run(test,input='',text=True,capture_output=True,pass_fds=(int(test[12]),),timeout=240)
            require(proc.returncode==1 and not proc.stdout.strip() and reason in proc.stderr and
                    'panic' not in proc.stderr and snapshot()==before,(pos,reason,proc.stderr[:150]))
            self.refused.append([cmd[9],pos,reason])


def bridge_trial(record,assets):
    global external_events,additions
    additions={}
    os.environ.update(CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='pred-bridge-') as td:
        root=Path(td).resolve()
        binary,lock,example=compile_guard(root,roots,pins,provided,files,guard,staged_materialize,cargo)
        code=raw_digest(binary.read_bytes())
        capacity('before-weights',2*WEIGHT_BYTES)
        fd,external_events,heads,seconds=deploy('0.1B',record,assets)
        child=None
        try:
            s=TwoStage(root,code,fd,heads)
            s.hidden=sha256()
            s.original=s.core[1]
            s.effects=[]
            s.refused=[]
            capacity('generation-1',WEIGHT_BYTES)
            start=time.monotonic()
            s.execute(binary,'advance',8)
            first=time.monotonic()
            old=s.work/'old.journal'
            (s.work/'journal').rename(old)
            def previous():
                st=old.stat()
                return st.st_ino,st.st_mtime_ns,raw_digest(old.read_bytes()).hex()
            still=previous()
            require(still[-1]==evidence['first_journal'] and old.read_bytes()==s.journal,'first segment')
            child,new_heads=install_after(fd,heads,len(s.committed))
            head=raw_digest(new_heads)
            predecessor=s.core[2]
            current=raw_digest(b'hcsn-snapshot-v1',bytes.fromhex(evidence['second']),configuration(head,2),
                         code,SCOPE,OBJECTIVE,struct.pack('<Q',2))
            linked=raw_digest(b'hcsn-bridge-denoland/deno-254549617-v1',predecessor,current,
                              s.prior().encode(),evidence['first_journal'].encode())
            require(predecessor!=linked and s.previous['seq']==8 and s.pending is None,'identity')
            s.journal=new_header(configuration(head,2),s.previous['after'])
            s.core=head,channels(new_heads,1024),linked,s.journal
            s.fd=child
            s.refusals(binary,fd)
            os.close(fd)
            fd=None
            capacity('generation-2',WEIGHT_BYTES)
            second=time.monotonic()
            s.execute(binary,'crash',9)
            gap=s.pending[2]
            require((s.work/'journal').read_bytes()==gap and len(gap)==608 and previous()==still,'first child gap')
            s.refusals(binary)
            capacity('recovery',WEIGHT_BYTES)
            third=time.monotonic()
            s.execute(binary,'resume',16)
            end=time.monotonic()
            require(previous()==still and len(s.journal)==3632 and s.journal.startswith(gap),'stable history')
            require(raw_digest(s.journal).hex()==evidence['calculated_journal'] and
                    s.scores.hexdigest()==evidence['logit_sha256'] and s.hidden.hexdigest()==evidence['hidden'] and
                    s.lags.hexdigest()==evidence['prediction_sha256'] and s.effects==evidence['effects'],'evidence')
            require(s.forward_count==16 and s.trials==[['advance',8,8,8,0],['crash',9,1,0,-9],['resume',16,7,8,0]],
                    'restart')
            for n,row in enumerate(s.committed,1):
                data=(s.work/f'{n}.frame').read_bytes()
                require(raw_digest(data).hex()==row['frame'] and data[8:40]==(predecessor if n<=8 else linked)
                        and len(data)==196816,'frame identity')
            report=dict(scope='0.1B Deno explicit successor',tree=TREE,binary=code.hex(),lock=lock,example=example,
                       additions=additions,weights=[evidence['weights'],evidence['second']],seals=[15,15],
                       identities=[predecessor.hex(),linked.hex()],inputs=raw_digest(external_events).hex(),
                       patch=evidence['patch'],effects=s.effects,rejected=s.refused,callbacks=s.forward_count,
                       logits=s.scores.hexdigest(),hidden=s.hidden.hexdigest(),lag=s.lags.hexdigest(),
                       journals=[still[-1],raw_digest(s.journal).hex()],unchanged_old=True,
                       journal_bytes=[3592,3632],unmodified_seed_rejections=2,pending_bytes=(s.reference/'9.intent').stat().st_size,
                       trials=s.trials,committed=s.committed,intents=s.seals,
                       seconds=[seconds,first-start,second-first,third-second,end-third],budgets=budgets,
                       published=False,activated=False)
            print('RESULT',json.dumps(report,separators=(',',':'),sort_keys=True),flush=True)
        finally:
            for handle in (child,fd):
                if handle is not None:
                    os.close(handle)
