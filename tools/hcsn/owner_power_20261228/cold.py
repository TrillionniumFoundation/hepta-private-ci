"""New Python process for each supervised run. Only the previous research fixture is supported."""
import sys


def encoded(v):
    return json.dumps(v,separators=(',',':'),sort_keys=True,allow_nan=False).encode()


def cut(s,head2,code):
    require(len(s.committed)==8 and s.pending is None and s.previous['seq']==8,'invalid cut')
    head=raw_digest(head2)
    require(head.hex()==evidence['head2'] and raw_digest(s.journal).hex()==evidence['first_journal'],'segment')
    current=raw_digest(b'hcsn-snapshot-v1',bytes.fromhex(evidence['second']),configuration(head,2),
                       code,SCOPE,OBJECTIVE,struct.pack('<Q',2))
    linked=raw_digest(b'hcsn-bridge-denoland/deno-254549617-v1',s.core[2],current,s.prior().encode(),
                      evidence['first_journal'].encode())
    s.journal=new_header(configuration(head,2),s.previous['after'])
    s.core=head,channels(head2,1024),linked,s.journal


def ledger(s,packet):
    n=packet[0]
    require(n==len(s.facts)+1,'ordered stream')
    s.facts.append(list(packet[:6]))


class Supervisor(TwoStage):
    def approve(self,packet):
        reply=super().approve(packet)
        ledger(self,packet)
        if packet[0]==9:
            # Use two independent records. The envelope is in a separate trusted directory.
            # Authorize this exact intent before returning the grant to the Rust worker.
            facts=encoded(self.facts)
            durable(self.reference/'history',facts)
            record=dict(domain='denoland/deno:254549617',window=[1,2,8,9],code=self.code.hex(),
                        weights=[evidence['weights'],evidence['second']],inputs=evidence['inputs'],
                        identities=[self.from_id,self.core[2].hex()],old=self.committed,
                        prepared=self.seals,history=raw_digest(facts).hex())
            durable(self.external/'pending',encoded(record))
            require((self.external/'pending').read_bytes()==encoded(record),'external record')
        return reply


def unfreeze(s,heads):
    ticket=json.loads((s.external/'pending').read_bytes())
    require(ticket['domain']=='denoland/deno:254549617' and ticket['window']==[1,2,8,9] and
            ticket['code']==s.code.hex() and ticket['inputs']==evidence['inputs'] and
            ticket['weights']==[evidence['weights'],evidence['second']],'trusted scope')
    history=(s.reference/'history').read_bytes()
    require(raw_digest(history).hex()==ticket['history'],'observation log')
    facts=json.loads(history)
    require(len(facts)==len(ticket['prepared'])==9 and len(ticket['old'])==8,'external floor')
    for i,fields in enumerate(facts,1):
        if i==9:
            require((s.work/'old.journal').read_bytes()==s.journal,'immutable prefix')
            cut(s,heads,s.code)
            require(ticket['identities']==[s.from_id,s.core[2].hex()],'runtime identity')
        capsule=(s.reference/f'{i}.intent').read_bytes()
        require(len(capsule)==197424 and raw_digest(capsule).hex()==ticket['prepared'][i-1],'intent')
        words=struct.unpack('<49152I',capsule[784:-32])
        packet=(*fields,words)
        step,image=decide(s.core,s.previous,i,packet)
        require(step['after'].hex()==evidence['checkpoints'][i-1],'external checkpoint')
        after=s.journal+step['frame']
        require(capsule==capsule_bytes(i,s.pin,s.journal,after,image,step),'exact independent seal')
        seal=raw_digest(capsule)
        if i<9:
            row=ticket['old'][i-1]
            require(row==dict(anchor=step['after'].hex(),frame=raw_digest(image).hex(),
                     journal=raw_digest(after).hex(),calls=i),'known receipt')
            require((s.reference/f'{i}.confirmed').read_bytes()==seal and
                    (s.work/f'{i}.frame').read_bytes()==image,'old witness')
            s.pin=raw_digest(image)
            s.committed.append(row)
            s.previous=step
            s.journal=after
        else:
            require(not (s.reference/'9.confirmed').exists() and not (s.work/'9.frame').exists()
                    and (s.work/'journal').read_bytes()==after,'inexact crash gap')
            s.pending=seal,image,after,step
            s.effects.append([project(s.original,fields[3])[8],fields[4][8]])
        s.facts.append(fields)
        s.forward_count+=1
        s.hidden.update(struct.pack('<1024q',*fields[3]))
        s.scores.update(struct.pack('<28q',*fields[4]))
        s.lags.update(struct.pack('<8q',*fields[5]))
        s.seals.append(seal.hex())
    return raw_digest(encoded(ticket)).hex()


def power_worker(mode,root,old_fd):
    global budgets,external_events
    budgets=[]
    base=root/'trusted'
    # Hold the same open-file-description lock through the lifetime of the Rust child.
    lock=os.open(base/'writer.lock',os.O_RDWR|os.O_NOFOLLOW)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        print('locked',flush=True)
        return 75
    if mode=='probe':
        print('free',flush=True)
        return 0
    require(mode in ('supervisor','resume'),'job')
    fresh=mode=='supervisor'
    capacity('controller',WEIGHT_BYTES)
    external_events=(base/'events').read_bytes()
    binary=root/'target/release/examples/host'
    code=raw_digest(binary.read_bytes())
    require(raw_digest(external_events).hex()==evidence['inputs'] and (base/'code').read_bytes()==code,'pins')
    require(os.fstat(old_fd).st_size==WEIGHT_BYTES and
            fcntl.fcntl(old_fd,getattr(fcntl,'F_GET_SEALS',1034))==15,'immutable base')
    head_bytes=28*1025*4
    parent=os.pread(old_fd,head_bytes,WEIGHT_BYTES-head_bytes)
    require(raw_digest(parent).hex()==evidence['head'],'old head')
    scratch=root/('original' if fresh else 'empty')
    scratch.mkdir()
    s=Supervisor(scratch,code,old_fd,parent)
    s.lock=lock
    s.external=base
    s.code=code
    s.from_id=s.core[2].hex()
    s.original=s.core[1]
    s.hidden=sha256()
    s.facts=[]
    s.effects=[]
    if fresh:
        s.execute(binary,'advance',8)
        (s.work/'journal').rename(s.work/'old.journal')
        sync_folder(s.work)
        sync_folder(s.reference)
        sync_folder(scratch)
        sync_folder(root)
        require((s.work/'old.journal').read_bytes()==s.journal,'old journal')
    new_fd,new_heads=install_after(old_fd,parent,8)
    os.close(old_fd)
    s.fd=new_fd
    capacity('owner',WEIGHT_BYTES)
    if fresh:
        cut(s,new_heads,code)
        s.execute(binary,'crash',9)
        raise RuntimeError('the supervisor should be gone')
    s.work=root/'original/actual'
    s.reference=root/'original/durable'
    frozen=unfreeze(s,new_heads)
    require(len(s.committed)==8 and s.pending and s.forward_count==9,'pending')
    s.execute(binary,'resume',16)
    require(s.trials==[['resume',16,7,8,0]] and len(s.committed)==16 and
            s.forward_count==16 and s.effects==evidence['effects'],'reboot')
    require(s.hidden.hexdigest()==evidence['hidden'] and s.scores.hexdigest()==evidence['logit_sha256']
            and s.lags.hexdigest()==evidence['prediction_sha256'],'numerics')
    require(raw_digest(s.journal).hex()==evidence['calculated_journal'] and
            raw_digest((s.work/'old.journal').read_bytes()).hex()==evidence['first_journal'],'history')
    for n,received in enumerate(s.committed,1):
        require(raw_digest((s.work/f'{n}.frame').read_bytes()).hex()==received['frame']
                and (s.reference/f'{n}.confirmed').read_bytes().hex()==s.seals[n-1],'snapshot')
    outcome=dict(committed=s.committed,intents=s.seals,identities=[s.from_id,s.core[2].hex()],
                 trials=s.trials,pending=frozen,budgets=budgets,logits=s.scores.hexdigest(),
                 lag=s.lags.hexdigest(),hidden=s.hidden.hexdigest(),observations=raw_digest(encoded(s.facts[:9])).hex())
    durable(base/'closed',encoded(outcome))
    print('restored',flush=True)
    return 0


def sync_folder(folder):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def pause_supervisor(s,proc,mode,forwards,finished):
    require((mode,forwards,finished)==('crash',1,0) and s.trials==[['advance',8,8,8,0]],'barrier')
    require((s.work/'journal').read_bytes()==s.pending[2] and not (s.work/'9.frame').exists(),'commit')
    require((s.external/'pending').is_file() and proc.poll() is None,'worker')
    sync_folder(s.work)
    sync_folder(s.reference)
    print('prepared',encoded(dict(budgets=budgets,first=s.trials,crash_callbacks=forwards,
          journals=[raw_digest((s.work/'old.journal').read_bytes()).hex(),raw_digest(s.pending[2]).hex()],
          pending=raw_digest((s.external/'pending').read_bytes()).hex())).decode(),flush=True)
    signal.pause()
    raise RuntimeError('not killed')
