"""Isolated evidence-owner harness. No product service, identity or effect authority."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import time

LOCKS = {
    "0.1B": {
        "parent": "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "child": "4ecff14c8b540a615221569536657846fcef5508fc23c139e4f77ca83c861e8f",
        "model": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "inputs": "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a"
    },
    "0.5B": {
        "parent": "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "child": "029a821e9e9ecdd12e7d6db49921ebd7bb4aa2fc73d38487ba48857199d47484",
        "model": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "inputs": "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8"
    },
    "1B": {
        "parent": "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "child": "3707a380a3740bebed9c36c8143c360d20e69769eec386f9b52cb3d262305d0d",
        "model": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "inputs": "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2"
    }
}
TEST = 'cell_journal::tests::temporal::event::spoken::restart::recoverable_generation_trial'
SCHEME = 'trial-only/representation/v1'
OWNER = 'observer'
PROPOSER = 'proposal'
ZERO = '0'*64
BUNDLE_DOMAIN = b'spoken.v1.projection.q20.centroids6.margin8.dt91.dt135'
REASONS = ['baseline','trial','revoke']


def need(q,label):
    if not q:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()


def read(p):
    st=p.lstat()
    need(p.resolve()==p and stat.S_ISREG(st.st_mode) and st.st_nlink==1 and
         st.st_uid==os.geteuid() and st.st_size<4_000_000, 'file')
    return p.read_bytes()


def directory(p):
    st=p.lstat()
    need(p.resolve()==p and stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid()
         and stat.S_IMODE(st.st_mode)==0o700,'directory')


def fsync_dir(p):
    fd=os.open(p,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(p,data):
    with p.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fsync_dir(p.parent)


def check_artifacts(root,tag,versions):
    fixed=LOCKS[tag]
    directory(root)
    need(read(root/'stream.bin').hex()==fixed['model'],'model')
    for g in (1,2):
        expected=fixed['parent' if g==1 else 'child']
        details=versions[str(g)]
        where=root/f'g{g}'
        directory(where)
        b=read(where/'head.bin')
        need(len(b)==81920 and sha(b)==expected==details['head'],'artifact')
        need(details['generation']==g and details['physical']==fixed['model'],'generation')
        digest=sha(BUNDLE_DOMAIN+bytes.fromhex(fixed['model']+expected))
        need(details['bundle']==digest,'bundle')
        need(details['owner']==OWNER and details['authority']=='DENY_ALL','role')
        need(all(re.fullmatch('[0-9a-f]{64}',details[k]) and details[k]!=ZERO
                 for k in ['transition','definition']),'identity')
    a,b=versions['1'],versions['2']
    need(a['definition']!=b['definition'] and a['transition']==b['transition'],'role reset')


def state_files(root,g):
    return [sha(read(root/f'g{g}'/k)) for k in ('journal','witness')]


def guest(exe,root,tag,kind,version=None,index=0,expected=0):
    env={k:os.environ[k] for k in ['PATH','HOME','TMPDIR','HCSN_PRIVATE_SPOKEN']}
    env.update(TRIAL_GUEST_ACTION=kind, TRIAL_TAG=tag, TRIAL_PRIVATE=str(root))
    if version is not None:
        current=version
        env.update(TRIAL_GENERATION=str(current['generation']),TRIAL_FEATURE=str(index),
                   TRIAL_HEAD=current['head'],TRIAL_DEFINITION=current['definition'],
                   TRIAL_BUNDLE=current['bundle'],TRIAL_INPUTS=LOCKS[tag]['inputs'],
                   TRIAL_PARENT=sha(BUNDLE_DOMAIN+bytes.fromhex(LOCKS[tag]['model']+LOCKS[tag]['parent'])))
    child=subprocess.Popen([exe,'--exact',TEST,'--nocapture','--test-threads=1'],
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           cwd=root,env=env)
    stdout,stderr=child.communicate(timeout=25)
    if child.returncode!=expected:
        detail=re.findall(rb'([A-Za-z_0-9]+\.rs:\d+:\d+)',stderr)
        label=detail[-1].decode() if detail else 'unknown'
        raise ValueError('guest-'+kind+'-'+str(child.returncode)+'-'+label)
    if kind=='init':
        need(stderr==f'SPKCALL,{tag},candidate,1,1,1,1,1\n'.encode(),'fresh proposal')
    else:
        need(not stderr,'guest diagnostics')
    if expected==0:
        need(b'1 passed; 0 failed;' in stdout,'guest complete')
    return re.findall(r'TRIAL_(?:VERSION|STEP|REJECT),[^\n]+',stdout.decode()),child.pid


def open_db(root):
    db=sqlite3.connect(root/'owner.sqlite3',timeout=15,isolation_level=None)
    need(db.execute('pragma journal_mode').fetchone()[0]=='delete','journal')
    db.execute('pragma synchronous=FULL')
    need(db.execute('pragma synchronous').fetchone()[0]==2,'sync')
    return db


def entry(epoch,previous,versions):
    g=(1,2,1)[epoch-1]
    intent=dict(scheme=SCHEME,evidence_owner=OWNER,generation=g,epoch=epoch,
                decision=REASONS[epoch-1],previous=previous,authority='DENY_ALL',
                physical_binding=versions[str(g)])
    return (epoch,g,OWNER,REASONS[epoch-1],previous,sha(encode(intent)))


def initialize(exe,root,tag):
    root.mkdir(mode=0o700)
    rows,pid=guest(exe,root,tag,'init')
    need(len(rows)==2,'version count')
    versions={}
    for line in rows:
        marker,g,head,stream,bundle,definition,transition,observer,authority=line.split(',')
        need(marker=='TRIAL_VERSION' and g in ['1','2'] and g not in versions,'unique versions')
        versions[g]=dict(generation=int(g),head=head,physical=stream,bundle=bundle,
                         definition=definition,transition=transition,owner=observer,authority=authority)
    check_artifacts(root,tag,versions)
    wire=encode(versions)
    write(root/'versions.json',wire)
    for g in (1,2):
        fsync_dir(root/f'g{g}')
    db=open_db(root)
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('create table decisions(epoch integer primary key, generation integer not null, owner text not null, purpose text not null, prior text not null, receipt text not null unique)')
        db.execute('insert into decisions values (?,?,?,?,?,?)',entry(1,ZERO,versions))
        db.execute('create table selected(singleton integer primary key check(singleton=1), epoch integer not null)')
        db.execute('insert into selected values(1,1)')
    db.close()
    fsync_dir(root)
    return versions,sha(wire),pid


def pinned(root,seal):
    data=read(root/'versions.json')
    need(sha(data)==seal,'catalog')
    return json.loads(data)


def validate(db,versions):
    need(db.execute('pragma quick_check').fetchone()==('ok',),'database')
    rows=db.execute('select * from decisions order by epoch').fetchall()
    need(1<=len(rows)<=3,'authority history')
    previous=ZERO
    for epoch,row in enumerate(rows,1):
        need(row==entry(epoch,previous,versions),'receipt chain')
        previous=row[-1]
    need(db.execute('select * from selected').fetchall()==[(1,len(rows))],'pointer')
    return len(rows),rows[-1][1],previous


def snapshot(root,seal):
    versions=pinned(root,seal)
    db=open_db(root)
    try:
        db.execute('begin')
        return validate(db,versions)
    finally:
        db.close()


def owner(spec):
    root=Path(spec['root'])
    directory(root)
    v=pinned(root,spec['seal'])
    tag=spec['tag']
    cmd=spec['command']
    db=open_db(root)
    if cmd=='race':
        # Both writers must have opened their own connection before the holder releases.
        write(root/('ready-'+spec['writer']),b'ready')
    try:
        db.execute('BEGIN IMMEDIATE')
        epoch,g,last=validate(db,v)
        if spec['actor']!=OWNER or spec['capability']!=SCHEME:
            return dict(status='denied')
        if [epoch,g,last]!=spec['observed']:
            return dict(status='stale')
        try:
            check_artifacts(root,tag,v)
        except ValueError as e:
            if str(e)=='artifact':
                return dict(status='artifact_rejected')
            raise
        if cmd in ('trial','race','revoke','promote'):
            next_op=REASONS[epoch] if epoch<3 else None
            action='trial' if cmd=='race' else cmd
            if action!=next_op:
                return dict(status='denied')
            db.execute('insert into decisions values(?,?,?,?,?,?)',entry(epoch+1,last,v))
            n=db.execute('update selected set epoch=? where singleton=1 and epoch=?',(epoch+1,epoch)).rowcount
            need(n==1,'compare and swap')
            if spec.get('crash')=='before':
                os._exit(75)
            db.commit()
            if spec.get('crash')=='after':
                os._exit(76)
            return dict(status='selected')
        need(cmd in ('commit','commit_lost','replay','damaged_log'),'action')
        # A single-writer SQLite transaction fences the selection through inference.
        before=state_files(root,g)
        untouched=state_files(root,3-g)
        lines,pid=guest(spec['exe'],root,tag,cmd,v[str(g)],spec['index'],
                        78 if cmd=='commit_lost' else 0)
        after=state_files(root,g)
        need(untouched==state_files(root,3-g),'other generation touched')
        need((epoch,g,last)==validate(db,v),'pointer moved')
        if cmd in ('commit','commit_lost'):
            need(all(a!=b for a,b in zip(before,after)),'durability')
        else:
            need(before==after,'read-only replay')
        if cmd=='commit_lost':
            need(not lines,'unacknowledged')
            return dict(status='lost',pid=pid)
        if cmd=='damaged_log':
            need(lines==['TRIAL_REJECT,journal,0'],'bad journal')
            return dict(status='journal_rejected',pid=pid)
        need(len(lines)==1,'result')
        marker,action,gen,start,end,calls,head,bundle,definition,diff,equal,auth=lines[0].split(',')
        item=v[str(g)]
        need((marker,action,gen)==('TRIAL_STEP',cmd,str(g)),'step')
        need((head,bundle,definition)==(item['head'],item['bundle'],item['definition']),'actual weights')
        need((diff,equal,auth)==('1','39','DENY_ALL'),'readout locality')
        k=spec['index']
        need((int(start),int(end),int(calls))==(k+int(cmd=='replay'),k+1,int(cmd!='replay')),'progress')
        db.commit()
        return dict(status='ok',pid=pid,action=cmd,generation=g,epoch=epoch,
                    before=int(start),after=int(end),dispatches=int(calls),head=head,bundle=bundle)
    finally:
        db.close()


def run_trial(exe,root,tag):
    versions,seal,first=initialize(exe,root,tag)
    rust_ids={first}
    owner_ids=set()
    events=[]
    baseline=snapshot(root,seal)
    need(baseline[:2]==(1,1),'baseline')
    def start(command,observed,**extras):
        spec=dict(command=command,observed=observed,root=str(root),tag=tag,seal=seal,
                  actor=OWNER,capability=SCHEME,index=0,exe=str(exe))
        spec.update(extras)
        return subprocess.Popen([sys.executable,'-I','-B','-S',str(Path(__file__).resolve()),'--owner'],
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                env={k:os.environ[k] for k in ['PATH','HOME','TMPDIR','HCSN_PRIVATE_SPOKEN']},
                                cwd=root),encode(spec)

    def finish(child,payload,exitcode=0):
        raw,err=child.communicate(payload,timeout=45)
        need(child.pid not in owner_ids,'owner process reused')
        owner_ids.add(child.pid)
        if child.returncode!=exitcode or err:
            # No data payloads, file paths or inherited stderr are exported.
            marker=next((s for s in err.decode(errors='replace').splitlines()
                         if s.startswith('ValueError:')), 'unknown')
            raise ValueError('owner-'+str(child.returncode)+'-'+marker[:90])
        if exitcode:
            need(not raw,'crash output')
            return {'status':'crash-'+str(exitcode)}
        row=json.loads(raw)
        if 'pid' in row:
            pid=row.pop('pid')
            need(pid not in rust_ids,'guest process reused')
            rust_ids.add(pid)
        return row

    def step(action,pointer,want='ok',exitcode=0,**opts):
        response=finish(*start(action,pointer,**opts),exitcode=exitcode)
        need(response['status']==want,action+'-unexpected')
        events.append(dict(operation=action,**response))

    def flip(path,fn):
        original=read(path)
        changed=bytearray(original)
        changed[0]^=1
        def install(b):
            with path.open('r+b') as f:
                f.write(b)
                f.flush()
                os.fsync(f.fileno())
            need(read(path)==b,'fault injection')
        try:
            install(changed)
            fn()
        finally:
            install(original)

    step('commit',baseline)
    parent_files=state_files(root,1)
    step('trial',baseline,'denied',actor=PROPOSER)
    step('trial',baseline,'denied',capability='unscoped')
    step('promote',baseline,'denied')
    step('trial',baseline,'crash-75',75,crash='before')
    need(snapshot(root,seal)==baseline,'failure before commit')
    db=open_db(root)
    db.execute('BEGIN IMMEDIATE')
    contenders=[]
    try:
        for name in ('left','right'):
            worker,payload=start('race',baseline,writer=name)
            worker.stdin.write(payload)
            worker.stdin.close()
            worker.stdin=None
            contenders.append(worker)
        limit=time.monotonic()+8
        while not all((root/('ready-'+name)).exists() for name in ('left','right')):
            need(time.monotonic()<limit,'readiness')
            time.sleep(.01)
    finally:
        db.rollback()
        db.close()
    outcomes=sorted(finish(proc,None)['status'] for proc in contenders)
    need(outcomes==['selected','stale'],'race')
    events.append({'operation':'race','status':'one-winner','outcomes':outcomes})
    trial=snapshot(root,seal)
    need(trial[:2]==(2,2),'trial')
    step('commit',baseline,'stale')
    step('promote',trial,'denied')
    child_before=state_files(root,2)
    flip(root/'g2/head.bin',lambda:step('commit',trial,'artifact_rejected'))
    need(child_before==state_files(root,2),'corruption reached owner')
    flip(root/'g2/journal',lambda:step('damaged_log',trial,'journal_rejected'))
    need(child_before==state_files(root,2),'corrupt journal changed')
    need(snapshot(root,seal)==trial,'fault changed selection')
    step('commit_lost',trial,'lost')
    step('replay',trial)
    step('commit',trial,index=1)
    child_final=state_files(root,2)
    need(parent_files==state_files(root,1),'original state leaked')
    step('revoke',trial,'crash-76',76,crash='after')
    reverted=snapshot(root,seal)
    need(reverted[:2]==(3,1),'rollback after lost acknowledgement')
    step('commit',trial,'stale')
    step('trial',baseline,'stale')
    step('trial',reverted,'denied')
    step('commit',reverted,index=1)
    step('replay',reverted,index=1)
    need(state_files(root,2)==child_final,'child state leaked')
    need(snapshot(root,seal)==reverted,'late selection')
    check_artifacts(root,tag,versions)
    # Damage an isolated copy of the selection ledger. Never repair or overwrite the active DB.
    copydir=root/'invalid-copy'
    copydir.mkdir(mode=0o700)
    write(copydir/'versions.json',read(root/'versions.json'))
    write(copydir/'owner.sqlite3',read(root/'owner.sqlite3'))
    bad=open_db(copydir)
    bad.execute('update selected set epoch=1 where singleton=1')
    bad.close()
    try:
        snapshot(copydir,seal)
    except ValueError as exc:
        need(str(exc)=='pointer','wrong rejection')
    else:
        raise ValueError('corrupt pointer')
    need(len(rust_ids)==8 and len(owner_ids)==20,'fresh processes')
    return dict(versions=versions,events=events,decisions=[baseline,trial,reverted],
                owner_processes=len(owner_ids),rust_processes=len(rust_ids),
                corrupt_pointer_refused=True,active_epoch=3,active_generation=1,
                selector_mode=SCHEME,public_authority=False,adopted=False)


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--owner']:
        result=owner(json.loads(sys.stdin.buffer.read(4096)))
        sys.stdout.buffer.write(encode(result))
    else:
        exe=Path(sys.argv[1]).resolve()
        root=Path(sys.argv[2]).absolute()
        need(not root.exists() and root.resolve()==root,'fresh location')
        root.mkdir(mode=0o700)
        directory(root)
        results={}
        for tag in LOCKS:
            results[tag]=run_trial(exe,root/tag,tag)
        report=dict(models=results,production_changed=False,quality_scored=False,
                    migration='same-role-explicit-reset',system='sqlite-full-synchronous-local')
        write(root/'TRIAL.json',encode(report))
