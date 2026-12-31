"""Local process interruption and WAL prefix snapshots. Never touches a user database."""
from pathlib import Path
import tempfile,sys,os,json,sqlite3
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_journal as j
from r7_core import need,sha
def write(policy,q,op='write',observer=None):
    head,stack=j.check(q)
    if op=='write':
        options=[(ppm,bits)for (old,new,ppm),bits in policy.rows.items()if old==head[3]]
        need(len(options)==1,'single release')
        ppm,bits=options[0]
    else:_,_,ppm,bits=stack[-1]
    return policy.commit(q,head[:4],op,ppm,bits,observe=observer)
def expect_reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('bad input accepted')
def snapshots(q,path,policy,d):
    need(q.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()==(0,0,0),'empty WAL')
    before=j.view(q);after=write(policy,q)
    base=path.read_bytes();wal=Path(str(path)+'-wal').read_bytes()
    page=int.from_bytes(wal[8:12],'big')
    stride=page+24
    need(page>0 and len(wal)>32 and (len(wal)-32)%stride==0,'standard WAL')
    n=(len(wal)-32)//stride
    sizes={0,1,31,32,len(wal)}
    for i in range(n):
        for k in (1,23,24,page//2,stride-1,stride):
            sizes.add(32+i*stride+k)
    restored={before[0]:0,after[0]:0}
    for i,end in enumerate(sorted(sizes)):
        copy=d/('walcopy%d.db'%i)
        copy.open('xb').write(base)
        Path(str(copy)+'-wal').open('xb').write(wal[:end])
        db=j.connect(copy)
        try:
            z,stack=j.check(db)
            need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'copy integrity')
            need(z[:4]==(after if end==len(wal)else before[:4]),'prefix state')
            restored[z[0]]+=1
        finally:db.close()
    return dict(page_size=page,frames=n,old=restored[before[0]],new=restored[after[0]],tested=len(sizes))
def interrupt(policy,d):
    results={}
    for point in ('log','head','done'):
        path=d/(point+'.db')
        db=j.connect(path)
        j.create(db)
        a=write(policy,db)
        db.close()
        # Child has its own connection and no inherited live SQLite handle.
        pid=os.fork()
        if not pid:
            try:
                db=j.connect(path)
                def cut(stage):
                    if stage==point:os._exit(73)
                write(policy,db,observer=cut)
            except BaseException:os._exit(74)
            os._exit(75)
        _,status=os.waitpid(pid,0)
        need(os.waitstatus_to_exitcode(status)==73,'actual interruption')
        db=j.connect(path)
        h,s=j.check(db)
        need(h[0]==(2 if point=='done'else 1),'commit boundary')
        if point!='done':need(h[:4]==a,'rolled back')
        need(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'reopened')
        db.close()
        results[point]=h[0]
    return results
def cycle(policy,d):
    path=d/'main.db'
    db=j.connect(path)
    j.create(db)
    first=j.view(db)
    a=write(policy,db)
    before=j.view(db)
    row=next((key,v)for key,v in policy.rows.items()if key[0]==a[3])
    (_,next_digest,rate),ids=row
    expect_reject(lambda:policy.commit(db,first[:4],'write',rate,ids))
    expect_reject(lambda:policy.commit(db,a,'write',rate+1,ids))
    expect_reject(lambda:policy.commit(db,a,'write',rate,ids+ids))
    expect_reject(lambda:policy.commit(db,a,'write',rate,ids[:-1]))
    expect_reject(lambda:policy.commit(db,a,'undo',rate,ids))
    need(j.view(db)==before,'negative controls')
    for col,value in (('core','wrong'),('ref','bad'),('body',bytes(6664))):
        db.execute('UPDATE head SET '+col+'=?',(value,))
        expect_reject(lambda:policy.commit(db,a,'write',rate,ids))
        db.execute('UPDATE head SET '+col+'=?',({'core':a[2],'ref':a[1],'body':before[4]}[col],))
    snap=snapshots(db,path,policy,d)
    need(j.view(db)[3]==next_digest,'second grade')
    other=j.connect(path)
    token=j.view(other)[:4]
    write(policy,db,'undo')
    expect_reject(lambda:policy.commit(other,token,'undo',rate,ids))
    # Same field and core as version 1, newer event revision.
    expect_reject(lambda:policy.commit(other,a,'write',rate,ids))
    write(policy,other,'undo')
    last,stack=j.check(db)
    need(last[4]==first[4]and last[0]==4 and not stack,'LIFO undo')
    other.close();db.close()
    return dict(wal=snap,rejections=10,restored=sha(last[4]),events=last[0])
def test(policy):
    with tempfile.TemporaryDirectory(prefix='r7_test_')as d:
        x=Path(d)
        z=interrupt(policy,x)
        return dict(crash=z,cycle=cycle(policy,x),sqlite=sqlite3.sqlite_version)
