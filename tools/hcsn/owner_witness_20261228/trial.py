"""Independent prefix controller. The real journal is never the source of a recovery pin."""
from pathlib import Path
import os
import shutil
import signal
import struct
import subprocess
import tempfile
import time

if 'compile_guard' not in globals():
    from build import TREE, compile_guard, verify, wdigest

D, LAYERS = 32, 2


def weight_bytes():
    values = []
    def affine(rows, cols, bias=0):
        for i in range(rows):
            for j in range(cols):
                values.append(((19*i+7*j+len(values))%31-15)/1024+(1/8 if i==j else 0))
        values.extend([bias]*rows)
    affine(D,32)
    for _ in range(4*LAYERS):
        affine(D,D)
    for k in range(7):
        affine(4,D,.5 if k==2 else 0.)
    return struct.pack('<%df'%len(values),*values)


def events(n):
    return b''.join(struct.pack('<32q',*[((k*11+j*3)%19-9)*(1<<18) for j in range(32)])
                    for k in range(n))


def durable(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def flip(raw):
    return bytes([raw[0]^1])+raw[1:]


def reboot_trial(binary, root):
    weights = weight_bytes()
    identity = wdigest(weights)
    def workspace(name):
        path=root/name
        path.mkdir()
        (path/'intent').mkdir()
        durable(path/'weight.f32',weights)
        return path

    verify(binary.is_file() and os.name=='posix', 'Linux host')
    live=workspace('live')
    protected=root/'supervisor'
    protected.mkdir()
    facts=[]
    empty=wdigest(b'')
    old='new'
    old_journal=empty
    old_bytes=b''
    prior_states=[]
    lineage=None

    def start(path, seq, mode, prior='new', expected='-', source='-', post='-', generation=1,
              data=None, reject=None):
        initial=0 if mode=='shadow' else seq-1
        (path/'events.i64').write_bytes(events(seq) if data is None else data)
        cmd=[str(binary), str(D), str(LAYERS), str(path), identity, str(initial), str(seq),
             prior, str(generation), mode, expected, source, post]
        if mode in ('crash','link'):
            marker=path/'waiting'
            verify(not marker.exists(), 'stale marker')
            p=subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                cutoff=time.monotonic()+15
                while not (marker.exists() and marker.read_bytes()==mode.encode()):
                    if p.poll() is not None:
                        raise RuntimeError((mode,p.returncode,p.communicate()))
                    if time.monotonic()>cutoff:
                        raise TimeoutError(mode)
                    time.sleep(.002)
                p.kill()
                out,err=p.communicate(timeout=5)
                verify(p.returncode==-signal.SIGKILL and not err,(mode,p.returncode,err))
                verify(out.count(b'compute ')==int(mode=='crash'),('forwards',out))
                marker.unlink()
                return p.returncode
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait(timeout=5)
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=15)
        if reject is not None:
            verify(p.returncode!=0 and reject in p.stderr and 'compute ' not in p.stdout,
                   ('wrong refusal',mode,p.returncode,reject,p.stderr[-300:],p.stdout[-200:]))
            return
        verify(p.returncode==0,(mode,p.returncode,p.stderr[-700:]))
        rows=[line.split() for line in p.stdout.splitlines() if line.startswith('checked ')]
        verify(len(rows)==1,'completion')
        _, observed, mark, journal, checkpoint, calls, subject=rows[0]
        verify(int(observed)==seq and int(calls)==(seq if mode=='shadow' else int(mode=='advance')), 'forwards')
        verify(p.stdout.count('compute ')==int(calls), 'callback count')
        return dict(frame=mark,journal=journal,checkpoint=checkpoint,calls=int(calls),identity=subject)

    for seq in range(1,6):
        # Isolated preflight from genesis, with ONLY the current event prefix.
        preview=workspace(f'shadow{seq}')
        intent=start(preview,seq,'shadow')
        if lineage is None:
            lineage=intent['identity']
        verify(lineage==intent['identity'], 'wrong lineage')
        want=(preview/f'{seq}.frame').read_bytes()
        jbytes=(preview/'journal').read_bytes()
        verify(intent['frame']==wdigest(want) and intent['journal']==wdigest(jbytes), 'retention')
        verify(want[48:80].hex()==intent['checkpoint'] and jbytes.startswith(old_bytes), 'preview continuity')
        verify(len(jbytes)-len(old_bytes)==432 or seq==1, 'one frame')
        if seq>1:
            verify(wdigest((preview/f'{seq-1}.frame').read_bytes())==old, 'wrong supervisor predecessor')
        record=dict(seq=seq,old=old,before=old_journal,events=wdigest(events(seq)),model=identity,**intent)
        capsule=json.dumps(record,sort_keys=True,separators=(',',':')).encode()
        seal=wdigest(capsule)
        durable(protected/f'{seq}.intent',capsule)
        durable(protected/f'{seq}.frame',want)
        pending=live/'intent'/f'{seq}.frame'
        durable(pending,want)
        shutil.rmtree(preview)
        destination=live/f'{seq}.frame'
        journal=live/'journal'
        args=(old,intent['frame'],old_journal,intent['journal'])
        entry=dict(seq=seq,seal=seal,preflight=record,crashes=[],refusals=[])
        def authorize():
            saved=(protected/f'{seq}.intent').read_bytes()
            verify(wdigest(saved)==seal and json.loads(saved)==record,'uncorroborated intent')
            verify(len(prior_states)==seq-1 and record['old']==old, 'stale supervisor floor')
        authorize()
        if seq in (1,3,4):
            entry['crashes'].append(start(live,seq,'crash',*args))
            before_stat = journal.stat()
            original_file = (before_stat.st_dev,before_stat.st_ino,before_stat.st_mtime_ns)
            entry['refusals_isolated']=True
            verify(journal.read_bytes()==jbytes and not destination.exists(),'wrong crash gap')
            # Never touch the surviving primary bytes during fault injection.
            rejected=root/'fault-copy'
            shutil.copytree(live,rejected)
            def failed(name,reason,mode='resume',change=None,**options):
                test=list(args)
                if change:
                    test[change[0]]=change[1]
                def snapshot():
                    return {p.name:wdigest(p.read_bytes()) for p in rejected.iterdir()
                            if p.is_file() and p.name!='events.i64'}
                before=snapshot()
                start(rejected,seq,mode,*test,reject=reason,**options)
                verify(snapshot()==before,'refusal mutated live state')
                entry['refusals'].append(name)
            failed('legacy','BootstrapRequiresEmptyJournal' if seq==1 else 'Unavailable',mode='legacy')
            failed('wrong-generation','mismatched snapshot',generation=2)
            failed('wrong-input','mismatched snapshot',data=flip(events(seq)))
            failed('wrong-pending-pin','mismatched snapshot',change=(1,'00'*32))
            if seq>1:
                failed('stale-floor','mismatched snapshot',change=(0,'00'*32))
                failed('different-next','mismatched snapshot',data=events(seq-1)+flip(events(seq)[-256:]))
            altered=bytearray(want)
            altered[176]^=1
            altered[-32:]=bytes.fromhex(wdigest(altered[:-32]))
            bad_pending=rejected/'intent'/pending.name
            bad_pending.write_bytes(altered)
            failed('resealed-pending','mismatched snapshot')
            bad_pending.unlink()
            failed('missing-pending','No such file')
            durable(bad_pending,(protected/f'{seq}.frame').read_bytes())
            other=workspace('other')
            start(other,seq,'shadow',data=events(seq-1)+flip(events(seq)[-256:]))
            divergent=(other/'journal').read_bytes()
            verify(divergent!=jbytes and divergent.startswith(old_bytes),'unrelated branch')
            shutil.rmtree(other)
            for name,bad in [('alternate-valid',divergent),('damaged',flip(jbytes)),('torn',jbytes[:-1]),
                              ('extra-byte',jbytes+b'x'),('rolled-back',old_bytes)]:
                (rejected/'journal').write_bytes(bad)
                failed(name,'journal differs from external prefix')
            shutil.rmtree(rejected)
            verify(journal.read_bytes()==jbytes and not destination.exists(),'untouched gap')
            if seq in (1,3):
                authorize()
                entry['crashes'].append(start(live,seq,'link',*args))
                verify(destination.read_bytes()==want and journal.read_bytes()==jbytes, 'after sync')
                shutil.copytree(live,rejected)
                (rejected/destination.name).write_bytes(altered)
                failed('bad-existing-frame','unexpected destination')
                shutil.rmtree(rejected)
                verify(destination.read_bytes()==want,'unaltered publication')
            authorize()
            result=start(live,seq,'resume',*args)
            after_stat = journal.stat()
            verify(original_file==(after_stat.st_dev,after_stat.st_ino,after_stat.st_mtime_ns),
                   'recovery replaced or rewrote journal')
            entry['journal_unchanged']=True
        else:
            result=start(live,seq,'advance',*args)
        for field in ['journal','frame','identity','checkpoint']:
            verify(result[field]==intent[field],field)
        verify(journal.read_bytes()==jbytes and destination.read_bytes()==want, 'exact postcondition')
        verify([wdigest((live/f'{i}.frame').read_bytes()) for i in range(1,seq)]==prior_states, 'prior mutation')
        prior_states.append(intent['frame'])
        old,old_journal,old_bytes=intent['frame'],intent['journal'],jbytes
        entry['actual']=result
        entry['bytes']=dict(journal=len(jbytes),state=len(want))
        facts.append(entry)
    # Uninterrupted execution on all five prefixes is compared only after all restarts.
    final=workspace('reference')
    clean=start(final,5,'shadow')
    verify(clean['journal']==old_journal and clean['frame']==old, 'reference')
    verify([wdigest((final/f'{k}.frame').read_bytes()) for k in range(1,6)]==prior_states, 'full replay')
    return dict(scope='offline, trusted parent, single writer, no activation',model_bytes=len(weights),
                generation=1,steps=facts,clean=clean,authority=False,duplicate_recovery_inference=0)


def run_checked(roots,pins,provided,files,guard,materialize,cargo):
    os.environ.update(CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='owner-barrier-') as td:
        root=Path(td).resolve()
        binary,lock,example=compile_guard(root,roots,pins,provided,files,guard,materialize,cargo)
        record=reboot_trial(binary,root)
        record.update(lock=lock,tree=TREE,binary=wdigest(binary.read_bytes()),example=example)
        print('RESULT',json.dumps(record,separators=(',',':'),sort_keys=True),flush=True)
