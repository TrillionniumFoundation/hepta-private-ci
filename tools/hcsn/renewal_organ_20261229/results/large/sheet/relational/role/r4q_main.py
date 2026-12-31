"""Public protocol before forecast. Separate execution for reference scoring."""
import os,sys,argparse,json,gzip,hashlib,gc,re
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
FILES=('r4q_main.py','r4q_fetch.py','r4q_source.py','r4q_ir.py','r4q_field.py','r4q_lex.py',
       'r4q_solve.py','r4q_predict.py','r4q_judge.py','r4q_check.py','r4q_veto.py','R4Q_PLAN_ZH.md')
PARENT='6996e73da290ed75ebc7dd8b5f6399f2519e7d15e7475f873309ab5616bd9ecf'
def protocol(a):
    import r3q_replay
    from sheet_split import sha,check
    from r4q_field import Field
    from r4q_predict import ARMS
    from r4q_fetch import SHA
    from r4q_judge import COMPARISONS
    root=Path(r3q_replay.__file__).resolve().parent
    data=(root/'r3q_release.json').read_bytes()
    check(sha(data)==PARENT,'parent')
    for k,pin in json.loads(data).items():
        check(sha((root/k).read_bytes())==pin,'prior '+k)
    parts=Field().report()
    return dict(files={n:sha((HERE/n).read_bytes())for n in FILES},archive=SHA,arms=list(ARMS),
        comparisons=list(COMPARISONS),active=parts['after'],rollback=parts['before'],
        parent=PARENT,controls=r3q_replay.checksum(a))
def audit(a):
    from sheet_split import sha,check
    raw=(a.run/'r4q_lock.json').read_bytes()
    check(a.expected==sha(raw)and json.loads(raw)==protocol(a),'protocol changed')
    if a.split!='dev':check(re.fullmatch('[0-9a-f]{40}',a.release or '')is not None,'published release')
    return a.expected
def forecast(a,h):
    from sheet_split import check,canonical,write,sha
    from r3q_replay import model
    from r4q_field import Field
    from r4q_source import opened,Database,roster
    from r4q_predict import Adapter,ARMS
    folder=a.run/a.split
    folder.mkdir(mode=0o700)
    engine,child,switch,compiled=model(a,folder)
    from r4q_veto import Guard
    f=Field(child.vm);veto=Guard(a,h,child.vm)
    source=opened(a);q,keep,meta=roster(a,source)
    bydb=defaultdict(list)
    for idx,(k,text)in enumerate(q):bydb[k].append(idx)
    rows=[None]*len(q)
    selected=Counter();info=Counter()
    auth=hashlib.sha256()
    for step,(k,indices)in enumerate(sorted(bydb.items())):
        db=Database(source,k)
        auth.update(canonical([k,db.sha]))
        info.update(tables=len(db.ids),usable=len(db.usable))
        adapter=Adapter(db,engine,child,switch,f)
        for i in indices:
            z=adapter.infer(q[i][1],veto)
            selected.update(key for key in ARMS if z[key])
            rows[i]=canonical(z).rstrip(b'\n')+b'\n'
        adapter.release();db.close();del db,adapter;gc.collect()
        if (step+1)%10==0:print('finished databases',step+1,flush=True)
    source.close()
    acc=hashlib.sha256()
    with (folder/'private_predictions.gz').open('xb')as f0,gzip.GzipFile(filename='',fileobj=f0,mode='wb',mtime=0,compresslevel=3)as out:
        for row in rows:
            check(row is not None,'missing')
            out.write(row);acc.update(row)
    rec=dict(protocol=h,policy=a.policy,release=a.release,split=a.split,data=meta,compiled=compiled,counts=info,issued=selected,
             database=auth.hexdigest(),predictions=acc.hexdigest(),control=engine.hia.details(),
             clock=engine.bank.details(),votes=child.vm.details(),packet=f.report())
    seal=write(folder/'r4q_seal.json',rec)
    print('forecast',a.split,seal,meta['counts'],info,selected,flush=True)
    return seal
def main():
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=('fetch','init','predict','score','check','calibrate'))
    for k in ('run','archive','corpus','dest','data','sheet','clock','direct','tools','legacy','deps'):
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--split',choices=('dev','held','transfer'),default='dev')
    for k in ('expected','release','seal','policy'):p.add_argument('--'+k)
    a=p.parse_args()
    os.umask(0o077)
    sys.path[:0]=[str(z.resolve())for z in (HERE,a.legacy,a.sheet,a.direct,a.clock,a.tools)]
    if a.step=='fetch':
        from r4q_fetch import fetch
        print(fetch(a.archive));return
    from sheet_split import write,check
    if a.step=='init':
        a.run.mkdir(mode=0o700)
        print(write(a.run/'r4q_lock.json',protocol(a)))
        return
    h=audit(a)
    if a.step=='check':
        from r4q_check import test
        test(a)
    elif a.step=='calibrate':
        from r4q_veto import calibrate
        calibrate(a,h)
    elif a.step=='predict':forecast(a,h)
    else:
        from r4q_judge import judge
        judge(a,h)
if __name__=='__main__':main()
