"""Kill only the disposable supervision process in each fixture. No external host calls."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile

from emit import HERE,PLUS
from whole import check_all
from oracle import require
from verify import REPORT as PRIOR

PHASES=['acquired']+[k+'-'+v for k in ('frame','close') for v in ('partial','synced','linked','published')]
MODS=['wrong old history','wrong predecessor','wrong pending','wrong scope','wrong old generation',
      'wrong new generation','wrong identity','truncated','additional tail','different entry',
      'torn intent','missing intent','foreign witness','witness before commit','misplaced close',
      'rolled-back published witness','wrong closed bytes']


def canonical(item):
    return json.dumps(item,sort_keys=True,separators=(',',':')).encode()


def source(models,supplement):
    r=json.loads((PRIOR/'BRIDGE.json').read_bytes())
    data={}
    proof=check_all('BRIDGE',models,supplement,r,capture=data)
    require(proof['passed'],'no real byte match')
    floor=r['committed'][7]
    inputs=dict(scope='denoland/deno:254549617',window=[1,2,8,9],history=floor['journal'],prior=floor['frame'],
                floor=floor['anchor'],pending=r['intents'][8],from_id=r['identities'][0],to_id=r['identities'][1])
    src={'actual/old.journal':data[8][1],'actual/8.frame':data[8][0],
         'actual/9.intent':data[9][2],'actual/journal':data[9][1],
         'trusted/pending':canonical(inputs),'trusted/writer.lock':b'owner-private-lock'}
    next_row=r['committed'][8]
    expected={'actual/9.frame':data[9][0],'trusted/closed':b'OWNER-PROBE-V1'+sha256(src['trusted/pending']).digest()
              +b''.join(bytes.fromhex(next_row[k]) for k in ('frame','journal','anchor'))}
    return src,expected


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def fixture(root,src):
    with tempfile.TemporaryDirectory(dir=root,prefix='owner-test-') as folder:
        path=Path(folder)
        for area in ('actual','trusted'):
            (path/area).mkdir()
        for name,content in src.items():
            with (path/name).open('xb') as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
        for where in [path/'actual',path/'trusted',path]:
            sync(where)
        yield path


def snapshot(path):
    return {p.relative_to(path).as_posix():(p.stat().st_ino,p.stat().st_mtime_ns,sha256(p.read_bytes()).hexdigest())
            for p in path.rglob('*') if p.is_file()}


def start(base,stop):
    return subprocess.Popen([sys.executable,'-I','-B',str(HERE/'publish.py'),str(base),str(PLUS/'gap.py'),stop],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)


def wait_line(p,name):
    with selectors.DefaultSelector() as ready:
        ready.register(p.stdout,selectors.EVENT_READ)
        require(ready.select(20),'child timeout')
    actual=p.stdout.readline().strip()
    require(actual==name,('barrier',name,actual))


def dispose(p):
    if p.poll() is None:
        p.kill()
        p.wait(timeout=10)
    for stream in (p.stdout,p.stderr,p.stdin):
        if stream and not stream.closed:
            stream.close()


def evaluate(base,allowed):
    p=start(base,'finish')
    try:
        out,err=p.communicate(timeout=20)
        event=out.strip()
        code={'busy':75,'unconfirmed':3,'repeat-required':76}.get(event,0)
        require(event in allowed and code==p.returncode and not err,(event,p.returncode,err[:150]))
        return event
    finally:
        dispose(p)


def confirmed(base,src,done):
    for name,blob in {**src,**done}.items():
        require((base/name).read_bytes()==blob,'wrong recorded result')
    before=snapshot(base)
    evaluate(base,['finished-before'])
    require(before==snapshot(base),'duplicate commit')


def interruption(root,src,done,phase):
    with fixture(root,src) as base:
        initial=snapshot(base)
        p=start(base,phase)
        try:
            wait_line(p,'barrier '+phase)
            old=snapshot(base)
            evaluate(base,['busy'])
            require(snapshot(base)==old,'conflicting writer')
            p.kill()
            require(p.wait(timeout=10)==-signal.SIGKILL,'signal')
        finally:
            dispose(p)
        present=snapshot(base)
        require(all(present[k]==v for k,v in initial.items()),'changed historical bytes')
        # Unflushed directory entries could disappear on a storage failure. Exercise
        # that alternative on a separate copy, never by deleting the original.
        modeled=None
        if phase.endswith('-linked'):
            lost='actual/9.frame' if phase=='frame-linked' else 'trusted/closed'
            with fixture(root,{k:(base/k).read_bytes() for k in present if k!=lost and
                               '/.prepare-' not in k}) as altered:
                modeled=evaluate(altered,['linked' if phase=='frame-linked' else 'confirmed'])
                confirmed(altered,src,done)
        expected=('finished-before' if 'trusted/closed' in present else
                  'confirmed' if 'actual/9.frame' in present else 'linked')
        event=evaluate(base,[expected])
        confirmed(base,src,done)
        return dict(point=phase,signal_exit=-9,concurrent=75,temporary=sum('/.prepare-' in k for k in present),
                    reboot=event,modeled_loss_of_unflushed_link=modeled)


def race(root,src,done):
    with fixture(root,src) as base:
        entrants=[]
        try:
            for _ in range(5):
                p=start(base,'race')
                entrants.append(p)
            for p in entrants:
                wait_line(p,'barrier race')
            for p in entrants:
                p.stdin.write('continue\n')
                p.stdin.flush()
            results=[]
            winner=None
            for p in entrants:
                with selectors.DefaultSelector() as events:
                    events.register(p.stdout,selectors.EVENT_READ)
                    require(events.select(20),'no contention')
                outcome=p.stdout.readline().strip()
                if outcome=='barrier winner':
                    require(winner is None,'double lock')
                    winner=p
                else:
                    require(outcome=='busy' and p.wait(timeout=10)==75,'failed loser')
                    results.append(75)
            require(len(results)==4 and winner is not None and not (base/'actual/9.frame').exists(),'bad race')
            winner.stdin.write('continue\n')
            winner.stdin.flush()
            wait_line(winner,'linked')
            require(winner.wait(timeout=10)==0,'failed winner')
            confirmed(base,src,done)
            return dict(entrants=5,winners=1,conflicts=4,repeat='finished-before')
        finally:
            for p in entrants:
                dispose(p)


def negatives(root,src,done):
    tests=[]
    for name in MODS:
        bad=dict(src)
        x='actual/journal'
        key='trusted/pending'
        external=json.loads(src[key])
        if name in MODS[:7]:
            change=['history','prior','pending','scope','from_id','to_id','window'][MODS.index(name)]
            external[change]='00'*32 if change!='window' else [2,2,8,9]
            bad[key]=canonical(external)
        elif name=='truncated':
            bad[x]=bad[x][:-1]
        elif name=='additional tail':
            bad[x]+=b'X'
        elif name=='different entry':
            bad[x]=bad[x][:176]+bad['actual/old.journal'][-432:]
        elif name=='torn intent':
            bad['actual/9.intent']=bad['actual/9.intent'][:200]
        elif name=='missing intent':
            del bad['actual/9.intent']
        elif name=='foreign witness':
            bad['actual/9.frame']=bad['actual/8.frame']
        elif name=='witness before commit':
            bad[x]=bad[x][:176]
            bad['actual/9.frame']=done['actual/9.frame']
        elif name=='misplaced close':
            bad.update(done)
            bad[x]=bad[x][:176]
            del bad['actual/9.frame']
        elif name=='rolled-back published witness':
            bad['trusted/closed']=done['trusted/closed']
        elif name=='wrong closed bytes':
            bad.update(done)
            bad['trusted/closed']=b'X'
        else:
            raise ValueError(name)
        with fixture(root,bad) as base:
            before=snapshot(base)
            code=evaluate(base,['unconfirmed'])
            require(snapshot(base)==before,'failure mutated fixture')
            tests.append([name,code])
    return tests


def inspect(root,models,supplement):
    src,done=source(models,supplement)
    report=dict(source_sha256={k:sha256(v).hexdigest() for k,v in {**src,**done}.items()},
                interrupted=[interruption(root,src,done,k) for k in PHASES],
                simultaneous=[race(root,src,done) for _ in range(3)],negative=negatives(root,src,done))
    with fixture(root,{**src,'actual/journal':src['actual/journal'][:176]}) as base:
        before=snapshot(base)
        report['header_only']=evaluate(base,['repeat-required'])
        require(snapshot(base)==before,'unchanged empty segment')
    # Both domains rolled back together look exactly like the first interrupted run.
    with fixture(root,src) as base:
        evaluate(base,['linked'])
        confirmed(base,src,done)
        completed=snapshot(base)
        for changed in done:
            (base/changed).unlink()
        sync(base/'actual')
        sync(base/'trusted')
        require(set(snapshot(base))==set(src),'snapshot restore')
        report['entire_old_snapshot']=evaluate(base,['linked'])
        confirmed(base,src,done)
        after=snapshot(base)
        require({k:v[2] for k,v in completed.items()}=={k:v[2] for k,v in after.items()},'idempotent payload')
        report['whole_domain_rollback_detection']=False
    return dict(**report,scope='local publication protocol on reconstructed 0.1B BRIDGE bytes',
                physical_host_power_cut=False,original_rust_process_started_in_this_test=False,authority=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('supplement',type=Path)
    p.add_argument('--work',default=Path.cwd(),type=Path)
    args=p.parse_args()
    print(json.dumps(inspect(args.work,args.models,args.supplement),indent=2))
