"""Process crash, lease and consumer tests on two deliberately chosen disagreement episodes."""
import os,sys,subprocess,json,sqlite3
from pathlib import Path
import numpy as np
from guard_owner import GuardOwner,SEAL2,ROOT,check,canonical,sha,package,decode
from mass_live import Engine
from clock_guard import batch,sign
from clock_draw import save
P=(0,ROOT)
C=(1,SEAL2)
R=(2,ROOT)
def dataset(bundle):
    # Find differences mechanically. This is not a new accuracy evaluation.
    rng=np.random.default_rng(770128010456711)
    cells,c=decode(bundle)
    data={}
    for n in [32,96]:
        for it in range(8):
            x=(1-2*rng.integers(2,size=(512,n))).astype('i1')
            pred,_,_=batch(x,cells,c)
            old=sign(pred['parent']);child=pred['edited']
            loc=np.flatnonzero(child!=old)
            if len(loc):
                i=loc[0]
                data[str(n)]=dict(obs=x[i].tolist(),parent=int(old[i]),edited=int(child[i]))
                break
    check(len(data)==2,'no change')
    return data
def event(x):
    y=np.zeros(32);y[0]=x
    return y
def feed(o,name,row,first,end):
    for j in range(first,end):
        o.forecast(name,2*j)
        o.observe(name,2*j+1,event(row['obs'][j]))
def terminal(o,name,n,row,expected):
    result=o.terminal(name,2*n)
    a=result['action']
    is_new=expected==C
    check(o.pin(name)==expected and (a['epoch'],a['version'])==expected,'wrong reader')
    check(a['decision']==row['edited' if is_new else 'parent'] and a['parent']==row['parent'],'wrong action')
    check(a['extra_forwards']==2*is_new and a['step']==n,'cost')
    return sha(canonical(result).encode())
def worker(mode,d,deps,proposal,score):
    db=d/'test.sqlite'
    jobs=json.loads((d/'witness.json').read_bytes())
    e=Engine(deps)
    class Fault(GuardOwner):
        def _fault(self,phase):
            if mode=='drop_'+phase:os._exit(87)
    with Fault(db,e)as o:
        if mode in ('drop_switch','race'):
            try:check(o.switch(P,package(proposal,score.read_bytes()))==C,'adoption')
            except ValueError as exc:
                if mode!='race'or str(exc)!='version conflict':raise
                return dict(won=False)
            return dict(won=True)
        if mode in ('drop_observe','reply_lost'):
            o.observe('new32',1,event(jobs['32']['obs'][0]))
            if mode=='reply_lost':os._exit(88)
            raise ValueError('fault not reached')
        if mode=='drop_terminal':
            o.terminal('new32',64)
            raise ValueError('fault not reached')
        if mode=='pre':
            check(o.current()==C,'restart adoption')
            return {'new32':terminal(o,'new32',32,jobs['32'],C),'extra':o.extra_cells}
        if mode=='post':
            check(o.current()==R,'restart restore')
            a=terminal(o,'new32',32,jobs['32'],C)
            check(o.extra_cells==0,'terminal replay performed work')
            z={'new32':a}
            for name,n,at,first in [('old32',32,P,7),('new96',96,C,17),('after32',32,R,0)]:
                row=jobs[str(n)]
                feed(o,name,row,first,n)
                z[name]=terminal(o,name,n,row,at)
                check(z[name]==terminal(o,name,n,row,at),'replay differs')
            z.update(extra=o.extra_cells,integrity=o.db.execute('PRAGMA integrity_check').fetchone()[0])
            return z
    raise ValueError(mode)
def verify(d,deps,proposal,score,first_score):
    db=d/'test.sqlite'
    bundle=package(proposal,score.read_bytes())
    jobs=dataset(bundle)
    (d/'witness.json').open('x').write(canonical(jobs))
    e=Engine(deps);log={};fail=[];statuses=[]
    def reject(label,fn):
        try:fn()
        except (ValueError,sqlite3.IntegrityError):fail.append(label)
        else:raise ValueError('failed to reject '+label)
    def start(mode):
        paths=json.dumps(sys.path)
        code=('import sys,json;sys.path[:]=json.loads(sys.argv[1]);from guard_tests import worker,Path;'
             'print(json.dumps(worker(sys.argv[2],*map(Path,sys.argv[3:]))))')
        return subprocess.Popen([sys.executable,'-I','-B','-c',code,paths,mode,*map(str,(d,deps,proposal,score))],
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def finish(mode,p=None,rc=0):
        if p is None:p=start(mode)
        out,err=p.communicate(timeout=120)
        if p.returncode!=rc:raise ValueError((mode,p.returncode,err.decode()[-800:]))
        statuses.append([mode,rc])
        return json.loads(out)if rc==0 else None
    with GuardOwner(db,e,create=True)as o:
        check(o.current()==P,'start')
        o.create_session('old32')
        row=jobs['32']
        feed(o,'old32',row,0,7);o.forecast('old32',14)
        pending=o.snapshot('old32')
        reject('rejected candidate',lambda:o.switch(P,bundle[:3]+(first_score.read_bytes(),)))
        for i,label in enumerate(('manifest','fast tensor','slow tensor','score')):
            b=list(bundle);b[i]=b[i]+b' '
            reject(label,lambda:o.switch(P,tuple(b)))
        finish('drop_switch',rc=87)
        check(o.current()==P and o.db.execute('SELECT count(*) FROM readers').fetchone()==(1,),'atomic rollback')
        a,b=start('race'),start('race')
        wins=[finish('race',p)['won']for p in (a,b)]
        check(sum(wins)==1 and o.current()==C,'one adopter')
        log['winning_writers']=sum(wins)
        check(o.snapshot('old32')==pending and o.pin('old32')==P,'pending changed')
        reject('old token',lambda:o.switch(P))
        o.create_session('new32');o.forecast('new32',0)
        before=o.snapshot('new32')
        finish('drop_observe',rc=87)
        check(o.snapshot('new32')==before and o.db.execute('SELECT count(*) FROM law').fetchone()==(0,),'mass rollback')
        finish('reply_lost',rc=88)
        after=o.snapshot('new32')
        check(after['revision']==2,'committed reply lost')
        raw=o.db.execute('SELECT raw FROM law WHERE session=?',('new32',)).fetchone()
        o.observe('new32',1,event(row['obs'][0]))
        check(o.snapshot('new32')==after and raw==o.db.execute('SELECT raw FROM law WHERE session=?',('new32',)).fetchone(),'double spend')
        reject('different replay',lambda:o.observe('new32',1,event(-row['obs'][0])))
        reject('short query',lambda:o.terminal('new32',2))
        feed(o,'new32',row,1,32)
        before=o.snapshot('new32')
        finish('drop_terminal',rc=87)
        check(o.snapshot('new32')==before and o.db.execute('SELECT count(*) FROM results').fetchone()==(0,),'result rollback')
        log['pre']=finish('pre')
        check(log['pre']['extra']==2,'cold forward')
        o.create_session('new96');feed(o,'new96',jobs['96'],0,17)
        o.forecast('new96',34);before=o.snapshot('new96')
        check(o.switch(C)==R and o.snapshot('new96')==before,'default rollback')
        reject('old epoch after rollback',lambda:o.switch(P,bundle))
        reject('pin mutation',lambda:o.db.execute('UPDATE pins SET epoch=2 WHERE session=?',('new96',)))
        o.create_session('after32')
        log['post']=finish('post')
        check(log['post']['integrity']=='ok' and log['post']['extra']==2,'cold continuation')
        check(log['post']['new32']==log['pre']['new32'],'pinned receipt')
        log['event_count']=o.db.execute('SELECT count(*) FROM events').fetchone()[0]
        log['answers']=o.db.execute('SELECT count(*) FROM results').fetchone()[0]
        log['transitions']=o.db.execute('SELECT epoch,reader FROM transitions ORDER BY epoch').fetchall()
        check(log['answers']==4 and log['event_count']==388 and log['transitions']==[P,C,R],'frontier')
        log['versions']={n:dict(parent=z['parent'],edited=z['edited'],input=sha(bytes(np.array(z['obs'],'i1'))))
                         for n,z in jobs.items()}
        log['runtime']=o.runtime_hash
    save(d,'owner_test.json',dict(log=log,fail_closed=fail,processes=statuses,ok=True))
