"""Fresh, private, disposable test stores only. Client and witness run in separate processes."""
from contextlib import closing
from pathlib import Path
import hashlib,json,shutil,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kroute_witness as w
need=w.need
roles=['data','fence','witness']
events=w.k.fixtures()['events']
first,second=(['event',row['input']] for row in events[:2])
old,new=([1,*row['after'][:6]] for row in events[:2])
dead=[2,*new[1:]]
peek=['read',10]
revoke=['revoke',new]
hold=['hold']

def paths(root):
    return [root/name/'file.sqlite' for name in roles]

def call(root,action,fault=''):
    p=w.child('client',paths(root),[action,fault])
    if fault in ('d.pre','d.post','f.pre','f.post'):
        need(p.returncode==75 and not p.stdout)
        return ['exit']
    if p.returncode:
        raise RuntimeError(p.stderr[-500:])
    return json.loads(p.stdout)

def states(root):
    a,f,r=paths(root)
    with closing(w.connect(a,'data')) as db:
        data=w.token(db)
    with closing(w.connect(f,'fence')) as db:
        fence=json.loads(db.execute('SELECT image FROM mark WHERE id=1').fetchone()[0])
    with closing(w.connect(r,'witness')) as db:
        witness=w.token(db)
    return [data,fence,witness]

def restore(src,dst,which):
    # Only after all processes have terminated and connections are closed.
    for i in which:
        target=paths(dst)[i]
        need(not Path(str(target)+'-journal').exists())
        shutil.copyfile(paths(src)[i],target)

def run(tmp):
    seed=tmp/'seed'
    for file,role in zip(paths(seed),roles):
        file.parent.mkdir(parents=True)
        w.initialize(file,role)
    need(call(seed,first)==['advance',old,None])
    need(states(seed)==[old]*3)
    warm=shutil.copytree(seed,tmp/'warm')
    need(call(warm,second)==['advance',new,None])
    need(states(warm)==[new]*3)
    need(call(warm,peek)==['read',new,[1,0]])
    need(call(warm,['read',13])==['read',new,[0,0]])
    need(call(warm,['read',9])==hold)
    need(call(warm,['revoke',old])==['stale',new,None])
    need(call(warm,second)==['reject',new,None])
    # Bits refer to newer data, fence and witness, in that order.
    cuts={'offline':'000','link.pre':'000','w.pre':'000','w.post':'001',
          'link.post':'001','d.pre':'001','d.post':'101','f.pre':'101',
          'f.post':'111','link.final':'111'}
    seen={}
    for label,action,template,x,y in [('event',second,seed,old,new),('revoke',revoke,warm,new,dead)]:
        seen[label]={}
        for fault,bits in cuts.items():
            root=shutil.copytree(template,tmp/(label+'-'+fault))
            r=call(root,action,fault)
            need(r==(['exit'] if fault[:2] in ('d.','f.') else hold))
            actual=states(root)
            need(actual==[y if i=='1' else x for i in bits])
            seen[label][fault]=''.join(str(int(t==y)) for t in actual)
            goal=y if bits[2]=='1' else x
            expected=['revoked',dead,None] if goal==dead else ['read',goal,[int(goal==new),0]]
            need(call(root,peek)==expected and states(root)==[goal]*3)
            result=call(root,action)
            code='revoked' if label=='revoke' else ('advance' if goal==x else 'reject')
            need(result==[code,y,None] and states(root)==[y]*3)
            if y==dead:
                need(call(root,second)==['revoked',dead,None])
    restores={}
    for mask in range(1,8):
        root=shutil.copytree(warm,tmp/str(mask))
        ids=[i for i in range(3) if mask&(1<<i)]
        restore(seed,root,ids)
        r=call(root,peek)
        if mask==7:
            need(r==['read',old,[0,0]] and call(root,second)==['advance',new,None])
            outcome='reaccepted'
        elif 2 in ids:
            need(r==hold and states(root)==[old if i in ids else new for i in range(3)])
            outcome='hold'
        else:
            need(r==['read',new,[1,0]] and states(root)==[new]*3)
            outcome='repaired'
        restores['+'.join(roles[i] for i in ids)]=outcome
    rev=shutil.copytree(warm,tmp/'revoked')
    need(call(rev,revoke)==['revoked',dead,None])
    restore(warm,rev,[0,1])
    need(call(rev,peek)==['revoked',dead,None] and states(rev)==[dead]*3)
    # Loss of an unacknowledged witness-only transaction is intrinsically ambiguous.
    lost=shutil.copytree(seed,tmp/'lost')
    need(call(lost,second,'w.post')==hold and states(lost)==[old,old,new])
    restore(seed,lost,[2])
    need(call(lost,second)==['advance',new,None])
    # An equal-serial disagreement must not be healed by trusting a local row.
    damaged=shutil.copytree(warm,tmp/'different')
    with closing(w.connect(paths(damaged)[0],'data')) as db:
        need(db.execute('UPDATE ks_cell SET code=22 WHERE k=2 AND p=0 AND code=23').rowcount==1)
    need(call(damaged,peek)==hold)
    missing=shutil.copytree(warm,tmp/'missing')
    paths(missing)[2].unlink()
    need(call(missing,peek)==hold and not paths(missing)[2].exists())
    # Independent, already frozen replay of all 35 inputs on fresh durable roles.
    trace=shutil.copytree(seed,tmp/'trace')
    for item in events[1:]:
        post=[1,*item['after'][:6]]
        need(call(trace,['event',item['input']])==[item['status'],post,None])
        need(states(trace)==[post]*3)
    need(call(trace,['read',w.k.MAX])==['read',post,[0,1]])
    return dict(schema='kroute.witness.v1',source=w.k.BOOK,cuts=seen,restores=restores,
        paired_revoke_repaired=True,unacknowledged_loss_reaccepted=True,
        equal_serial_hold=True,missing_hold=True,trace=len(events),last=post,
        runtime=hashlib.sha256((w.HERE/'kroute_witness.py').read_bytes()).hexdigest())

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='kroute-witness-') as name:
        folder=Path(name)
        result=run(folder)
    need(not folder.exists())
    print(json.dumps(dict(result,removed=True),sort_keys=True))
