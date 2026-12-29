"""Single writer with a separate parent process and one independently derived sparse step per tick."""
import base64
import copy
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import tempfile
import zlib


def capsule_bytes(seq,old,previous,expected,frame,one):
    # The log is append-only under the trusted test controller. One fixed-size step.
    return (b'PREDWAL1'+word(seq)+old+raw_digest(previous)+raw_digest(expected)
            +one['prefix']+one['token']+one['frame']+frame)


def header_data(code):
    blob=weight_bytes()
    heads=blob[-28*(D+1)*4:]
    head=raw_digest(heads)
    frozen=identity(raw_digest(blob),head,code)
    return head,channels(heads,D),frozen,header(configuration(head))


def decide(core, previous, ordinal, packet):
    head,table,ident,initial=core
    seq,who,request_tag,h,scores,lag,values=packet
    require(seq==ordinal and who==ident.hex(),'binding')
    require(isinstance(scores,list) and all(type(x) is int for x in scores)
            and scores==project(table,h),'head mismatch')
    require(lag==(previous['forecast'] if previous else [0]*8),'forecast mismatch')
    x=list(struct.unpack('<32q',events(seq)[-256:]))
    step=transition(head,seq,x,scores,previous)
    require(request_tag==step['token'].hex(),'request mismatch')
    image=witness(ident,step,struct.pack('<128I',*values))
    return step,image


def packet_of(line):
    mark,seq,ident,token,payload=line.split(' ',4)
    require(mark=='intent','protocol')
    h,scores,lag,values=map(json.loads,payload.split('|'))
    return (int(seq),ident,token,h,scores,lag,values)


class Authority:
    """Trusted research supervisor. No production signing key, publication or effect surface."""
    def __init__(self,folder,code):
        self.reference=folder/'durable'
        self.reference.mkdir()
        self.work=folder/'worker'
        self.work.mkdir()
        (self.work/'intent').mkdir()
        self.core=header_data(code)
        self.journal=self.core[3]
        self.previous=None
        self.pin=Z
        self.committed=[]
        self.packets=[]
        self.pending=None
        self.seals=[]
        self.trials=[]
        self.rejected=[]
        durable(self.work/'weight.f32',weight_bytes())

    def prior(self):
        return self.pin.hex() if self.previous else 'new'

    def journal_ok(self):
        return (self.work/'journal').read_bytes()==self.journal

    def approve(self,packet):
        n=len(self.committed)+1
        step,image=decide(self.core,self.previous,n,packet)
        # Independent derivation is complete before inspecting the present journal.
        after=self.journal+step['frame']
        raw=capsule_bytes(n,self.pin,self.journal,after,image,step)
        require(self.journal_ok() and not (self.work/f'{n}.frame').exists(),'not before commit')
        path=self.reference/f'{n}.intent'
        if self.pending:
            # Nothing committed. Only repeat this one still-pending inference.
            require(self.pending[0]==raw_digest(raw) and path.read_bytes()==raw,'non-identical retry')
        else:
            durable(path,raw)
            self.pending=raw_digest(raw),image,after,step
            self.packets.append(packet)
            self.seals.append(raw_digest(raw).hex())
        require(path.read_bytes()==raw,'write barrier')
        return 'durable '+raw_digest(image).hex()+' '+raw_digest(after).hex()

    def recovery(self):
        require(self.pending is not None,'no pending authorization')
        n=len(self.committed)+1
        seal,image,after,step=self.pending
        path=self.reference/f'{n}.intent'
        raw=path.read_bytes()
        require(raw_digest(raw)==seal and raw==capsule_bytes(n,self.pin,self.journal,after,image,step),
                'unconfirmed pending intent')
        where=self.work/'intent'/f'{n}.frame'
        if not where.exists():
            durable(where,image)
        require(where.read_bytes()==image,'wrong pending bytes')
        return raw_digest(image).hex(),raw_digest(after).hex()

    def confirm(self,line):
        _,number,mark,journal,after,calls=line.split()
        n=len(self.committed)+1
        seal,image,target,step=self.pending
        require(int(number)==n and mark==raw_digest(image).hex() and journal==raw_digest(target).hex()
                and after==step['after'].hex(),'wrong receipt')
        require((self.work/f'{n}.frame').read_bytes()==image and (self.work/'journal').read_bytes()==target,
                'physical readback')
        durable(self.reference/f'{n}.confirmed',seal)
        self.committed.append(dict(frame=mark,journal=journal,anchor=after,calls=int(calls)))
        self.previous=step
        self.pin=bytes.fromhex(mark)
        self.journal=target
        self.pending=None

    def command(self,binary,mode,stop,place=None):
        start=len(self.committed)
        folder=self.work if place is None else place
        if mode in ('resume','link'):
            mark,expected=self.recovery()
        else:
            mark='-'
            expected=raw_digest(self.journal if start else b'').hex()
        return [str(binary),str(D),str(LAYERS),str(folder),raw_digest(weight_bytes()).hex(),
                str(start),str(stop),self.prior(),'1',mode,mark,expected]

    def execute(self,binary,mode,stop):
        cmd=self.command(binary,mode,stop)
        (self.work/'events.i64').write_bytes(events(stop))
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,text=True,bufsize=1)
        forwards=0
        finished=0
        rc=None
        try:
            for raw in proc.stdout:
                line=raw.strip()
                if line.startswith('intent '):
                    forwards+=1
                    answer=self.approve(packet_of(line))
                    proc.stdin.write(answer+'\n')
                    proc.stdin.flush()
                elif line.startswith('confirmed '):
                    self.confirm(line)
                    finished+=1
                    require(self.committed[-1]['calls']==forwards,'callback count')
                elif line.startswith('paused '):
                    require(line=='paused '+mode and self.pending is not None,'invalid phase')
                    proc.kill()
                    rc=proc.wait(timeout=10)
                    require(rc==-signal.SIGKILL,'no SIGKILL')
                    _,image,target,_=self.pending
                    journal=(self.work/'journal').read_bytes()
                    current=self.work/f'{stop}.frame'
                    require(journal==(self.journal if mode=='before' else target),'phase boundary')
                    require(current.exists()==(mode=='link'),'frame timing')
                    if current.exists():
                        require(current.read_bytes()==image,'different linked bytes')
                    break
                elif not line.startswith('compute '):
                    raise ValueError(line[:180])
            if rc is None:
                rc=proc.wait(timeout=15)
                require(rc==0 and len(self.committed)==stop and self.pending is None,
                        ('host failed',mode,rc,proc.stderr.read()[-650:]))
            self.trials.append([mode,stop,forwards,finished,rc])
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)

    def negative(self,binary,stop):
        # Isolate every refusal. None may import or repair the rejected bytes.
        for name in ['truncate','suffix','replay-old','reseal','lost-intent','input','wrong-anchor','wrong-generation']:
            copyroot=self.work.parent/'refusal'
            self.recovery()
            shutil.copytree(self.work,copyroot)
            cmd=self.command(binary,'resume',stop,copyroot)
            path=copyroot/'journal'
            state=copyroot/'intent'/f'{stop}.frame'
            if name=='truncate':
                path.write_bytes(path.read_bytes()[:-1])
            elif name=='suffix':
                path.write_bytes(path.read_bytes()+b'x')
            elif name=='replay-old':
                path.write_bytes(self.journal)
            elif name=='reseal':
                data=bytearray(state.read_bytes())
                data[176]^=1
                data[-32:]=raw_digest(data[:-32])
                state.write_bytes(data)
            elif name=='lost-intent':
                state.unlink()
            elif name=='input':
                (copyroot/'events.i64').write_bytes(flip(events(stop)))
            elif name=='wrong-anchor':
                cmd[10]='00'*32
            else:
                cmd[8]='2'
            def snapshot():
                return {str(p.relative_to(copyroot)):raw_digest(p.read_bytes()) for p in copyroot.rglob('*') if p.is_file()}
            before=snapshot()
            bad=subprocess.run(cmd,capture_output=True,text=True,input='',timeout=10)
            require(bad.returncode!=0 and not bad.stdout.strip() and 'panicked' not in bad.stderr and
                    snapshot()==before,('negative',name,bad.stdout[:100],bad.stderr[:150]))
            self.rejected.append(name)
            shutil.rmtree(copyroot)


def run_attempt(root,binary):
    code=raw_digest(binary.read_bytes())
    work=root/'restart'
    work.mkdir()
    supervisor=Authority(work,code)
    def fixed():
        st=(supervisor.work/'journal').stat()
        return st.st_dev,st.st_ino,st.st_mtime_ns
    supervisor.execute(binary,'crash',1)
    old=fixed()
    supervisor.negative(binary,1)
    supervisor.execute(binary,'link',1)
    supervisor.execute(binary,'resume',1)
    require(fixed()==old,'first repair rewrote journal')
    supervisor.execute(binary,'before',2)
    supervisor.execute(binary,'advance',2)
    supervisor.execute(binary,'crash',3)
    old=fixed()
    supervisor.negative(binary,3)
    supervisor.execute(binary,'link',3)
    supervisor.execute(binary,'resume',3)
    require(fixed()==old,'later repair rewrote journal')
    supervisor.execute(binary,'advance',5)
    # This independent normal run happens only after all five primary acknowledgements.
    comparison=root/'normal'
    comparison.mkdir()
    normal=Authority(comparison,code)
    normal.execute(binary,'advance',5)
    require(normal.seals==supervisor.seals and normal.journal==supervisor.journal and
            normal.packets==supervisor.packets,'normal path differs')
    require(len(supervisor.journal)==2296,'size')
    for k in range(1,6):
        require((normal.work/f'{k}.frame').read_bytes()==(supervisor.work/f'{k}.frame').read_bytes(),
                'different frame')
    trace=json.dumps(dict(trials=supervisor.trials,normal=normal.trials,seals=supervisor.seals,
                          confirmations=supervisor.committed,rejections=supervisor.rejected,
                          packets=supervisor.packets),separators=(',',':'),sort_keys=True).encode()
    return dict(binary=code.hex(),trace_sha256=raw_digest(trace).hex(),
                archive=base64.b64encode(zlib.compress(trace,9)).decode(),
                final_journal=raw_digest(supervisor.journal).hex(),intent_bytes=len((supervisor.reference/'1.intent').read_bytes()),
                original_journals_unchanged=True,activated=False)


def run_wal(roots,pins,provided,files,guard,materialize,cargo):
    os.environ.update(CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='owner-wal-') as tmp:
        root=Path(tmp).resolve()
        binary,lock,example=compile_guard(root,roots,pins,provided,files,guard,materialize,cargo)
        result=run_attempt(root,binary)
        result.update(lock=lock,tree=TREE,example=example)
        print('RESULT',json.dumps(result,sort_keys=True,separators=(',',':')),flush=True)
