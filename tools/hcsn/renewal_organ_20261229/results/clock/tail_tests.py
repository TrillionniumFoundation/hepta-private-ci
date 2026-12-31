"""Restart an existing v2 database, switch by CAS, crash at the final write and verify old sessions."""
from pathlib import Path
import sys,os,subprocess,json,sqlite3
import numpy as np
from guard_owner import GuardOwner,ROOT,SEAL2,canonical,parse,package,sha,check,decode
from tail_owner import TailOwner,register,SEAL3,SCORE3
from clock_draw import save,draw,rows
from clock_tail import select,Engine
P=(0,ROOT);A=(1,SEAL2);B=(2,SEAL3);C=(3,SEAL2);D=(4,ROOT)
def make_rows(b2,b3):
    cells,c=decode(b2)
    bank=register(*b3)
    rng=np.random.default_rng(750311219)
    cases={}
    for _ in range(16):
        data=draw(rng,1024)
        for n in (32,96):
            if str(n)in cases:continue
            _,x=rows(data,n)
            pred=select(x,cells,c,bank)[0]
            changed=np.flatnonzero(pred[:,0]!=pred[:,1])
            if len(changed):
                a=changed[0]
                cases[str(n)]=[x[a].tolist(),*pred[a,:3].tolist()]
        if len(cases)==2:return cases
    raise ValueError('witness absent')
def feed(o,name,w,first,stop):
    x=w[0]
    for i in range(first,stop):
        obs=np.zeros(32)
        obs[0]=x[i]
        o.forecast(name,2*i)
        o.observe(name,2*i+1,obs)
def end(o,name,w,pin):
    n=len(w[0])
    row=o.terminal(name,2*n)
    z=row['action']
    check((z['epoch'],z['version'])==pin==o.pin(name),'version conflict')
    check(z['parent']==w[3] and z['decision']==w[{ROOT:3,SEAL2:1,SEAL3:2}[pin[1]]],'output')
    if pin[1]==SEAL3:
        check(z['guard2']==w[1] and z['decision']!=w[1] and z['score']==SCORE3,'wrong decision')
        check(z['count']==sum(1 for t in w[0] if t==1),'wrong count')
    return sha(canonical(row).encode())
def worker(mode,d,deps,field,score):
    pack=(field.read_bytes(),score.read_bytes())
    w=parse((d/'synthetic.json').read_text())
    class Crash(TailOwner):
        def _fault(self,phase):
            if mode=='crash_'+phase:os._exit(79)
    with Crash(d/'new.sqlite',Engine(deps))as o:
        if mode in ('crash_promote','race'):
            try:check(o.promote(A,pack)==B,'install')
            except ValueError as ex:
                if str(ex)!='version conflict'or mode!='race':raise
                return 0
            return 1
        if mode in ('crash_overlay','lost_ack'):
            end(o,'b32',w['32'],B)
            if mode=='lost_ack':os._exit(80)
            raise ValueError('no crash')
        if mode=='resume':
            check(o.current()==C,'wrong frontier')
            earlier=end(o,'b32',w['32'],B)
            check(o.extra_cells==0,'duplicate forward')
            after={}
            for name,n,begin,pin in [('a32',32,6,A),('b96',96,47,B),('c32',32,0,C),('p32',32,0,P)]:
                feed(o,name,w[str(n)],begin,n)
                after[name]=end(o,name,w[str(n)],pin)
                check(after[name]==end(o,name,w[str(n)],pin),'changed retry')
            return dict(earlier=earlier,answers=after,extra=o.extra_cells)
    raise ValueError(mode)
def run(d,deps,proposal,prior_score,field,score):
    db=d/'new.sqlite'
    b2=package(proposal,prior_score.read_bytes())
    b3=(field.read_bytes(),score.read_bytes())
    w=make_rows(b2,b3)
    with (d/'synthetic.json').open('x')as f:f.write(canonical(w))
    runs=[];rejected=[]
    def start(mode):
        code=('import sys,json;sys.path[:]=json.loads(sys.argv[1]);from tail_tests import worker,Path;'
              'print(json.dumps(worker(sys.argv[2],*map(Path,sys.argv[3:]))))')
        return subprocess.Popen([sys.executable,'-I','-B','-c',code,json.dumps(sys.path),mode,
            *map(str,(d,deps,field,score))],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def finish(mode,p=None,rc=0):
        if p is None:p=start(mode)
        out,err=p.communicate(timeout=120)
        if p.returncode!=rc:raise ValueError((mode,p.returncode,err.decode()[-680:]))
        runs.append([mode,rc])
        if rc==0:return json.loads(out)
    def reject(reason,op):
        try:op()
        except (ValueError,sqlite3.IntegrityError):rejected.append(reason)
        else:raise ValueError('unexpected success')
    engine=Engine(deps)
    with GuardOwner(db,engine,create=True)as o:
        o.create_session('p32')
        check(o.switch(P,b2)==A,'original upgrade')
        o.create_session('a32')
        feed(o,'a32',w['32'],0,6)
        o.forecast('a32',12)
        a32=o.snapshot('a32')
    with TailOwner(db,engine)as o:
        check(o.current()==A and o.snapshot('a32')==a32,'v2 migration')
        reject('wrong score',lambda:o.promote(A,(b3[0],b2[3])))
        reject('threshold mutation',lambda:o.promote(A,(b3[0]+b' ',b3[1])))
        reject('stale writer',lambda:o.promote(P,b3))
        finish('crash_promote',rc=79)
        check(o.current()==A and o.db.execute('SELECT COUNT(*) FROM conditional_field').fetchone()==(0,),'publish crash')
        procs=[start('race'),start('race')]
        wins=sum(finish('race',q)for q in procs)
        check(wins==1 and o.current()==B and o.snapshot('a32')==a32,'only one writer')
        reject('skip parent',lambda:o.switch(B))
        reject('stale promotion',lambda:o.promote(A,b3))
        o.create_session('b32')
        feed(o,'b32',w['32'],0,32)
        x=o.snapshot('b32')
        finish('crash_overlay',rc=79)
        check(o.snapshot('b32')==x and o.db.execute('SELECT COUNT(*) FROM results').fetchone()==(0,),'abort result')
        finish('lost_ack',rc=80)
        h=end(o,'b32',w['32'],B)
        check(o.extra_cells==0,'lost ack replay')
        o.create_session('b96')
        feed(o,'b96',w['96'],0,47)
        o.forecast('b96',94)
        mid=o.snapshot('b96')
        check(o.promote(B)==C and o.snapshot('b96')==mid,'revert parent')
        reject('same version different epoch',lambda:o.promote(A,b3))
        reject('mutate pin',lambda:o.db.execute("UPDATE pins SET epoch=3 WHERE session='b96'"))
        o.create_session('c32')
        log=finish('resume')
        check(log['extra']==6 and log['earlier']==h,'resume')
        check(o.switch(C)==D,'root rollback')
        check(end(o,'b96',w['96'],B)==log['answers']['b96'],'stable child')
        check(o.db.execute('PRAGMA integrity_check').fetchone()==('ok',),'integrity')
        chain=o.db.execute('SELECT epoch,reader FROM transitions ORDER BY epoch').fetchall()
        check(chain==[P,A,B,C,D],'history')
        total=o.db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
        check(total==4*65+193,'event count')
        cap=o.reader_code
    with TailOwner(db,Engine(deps))as o:
        check(o.current()==D and end(o,'b32',w['32'],B)==h and not o.extra_cells,'cold root')
    save(d,'tail_owner.json',dict(qualified=SCORE3,chain=chain,events=total,winners=wins,reader=cap,
        answers=5,final_root=True,rejections=rejected,runs=runs,log=log,
        differences={k:dict(x=sha(bytes(np.array(v[0],'i1'))),v2=v[1],v3=v[2],initial=v[3])for k,v in w.items()}))
