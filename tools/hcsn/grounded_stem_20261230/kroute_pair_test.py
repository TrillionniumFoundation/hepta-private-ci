"""Optional one-host process tests in two disposable directories. No network calls."""
from pathlib import Path
import json,os,sqlite3,subprocess,sys,tempfile
APP=Path(__file__).resolve().with_name('kroute_pair.py')
deny=['hold']

def need(x):
    if not x:
        raise ValueError('unexpected transition')

def test(tmp):
    def call(*args,data=None,fault=''):
        s=data if type(data) is str else json.dumps(data,separators=(',',':'))+'\n'
        p=subprocess.run([sys.executable,'-IB',str(APP),*map(str,args),*([fault] if fault else [])],
             env={**os.environ,'TMPDIR':tmp},input=s,text=True,capture_output=True,timeout=25)
        if fault:
            need(p.returncode==75 and not p.stdout)
            return
        if p.returncode:
            raise RuntimeError(p.stderr[-400:])
        return json.loads(p.stdout)
    a=call('new-client')
    sid,left=a['sid'],a['root']
    right=call('new-witness',sid)['root']
    ask=lambda i:call('ask',left,i)
    commit=lambda x,f='':call('commit',right,data=x,fault=f)
    take=lambda i,x,y,f='':call('take',left,i,x[4],data=y,fault=f)
    show=lambda:call('show-witness',right)
    stages=[]
    for i in range(1,5):
        need(ask(i+1)==deny)
        first=ask(i)
        if i==1:
            mixed=first[:]
            mixed[1]=('0' if sid[0]!='0' else '1')+sid[1:]
            raw=json.dumps(first,separators=(',',':'))
            need(commit(mixed)==commit(raw+'\n'+raw)==commit(raw[:-1])==deny)
        if i>=3:
            need(commit(stages[i-3][0])==deny)
        commit(first,'pre')
        need(show()['cursor']==i-1)
        commit(first,'post')
        snap=show()
        need(snap['cursor']==i)
        reply=commit(first)
        current=ask(i)
        need(first[4]!=current[4] and take(i,first,reply)==deny and take(i,current,reply)==deny)
        good=commit(current)
        need(show()==snap and reply[6]==good[6] and good==commit(current))
        take(i,current,good,'pre')
        need(call('show-client',left)['cursor']==i-1)
        ok=take(i,current,good)
        need(take(i,current,good)==deny)
        stages.append([current,good,ok,call('show-client',left),show()])
    need(ask(5)==deny and commit(stages[1][0])==deny)
    another=call('new-client')
    fresh=call('new-witness',another['sid'])['root']
    need(call('commit',fresh,data=stages[0][0])==deny)
    req=call('ask',another['root'],1)
    res=call('commit',fresh,data=req)
    args=['take',another['root'],1,req[4]]
    call(*args,data=res,fault='post')
    need(call('show-client',another['root'])['cursor']==1 and call(*args,data=res)==deny)
    # Simulate a missing local authority record solely in the disposable test copy.
    with sqlite3.connect(Path(right)/'store') as db:
        db.execute('DELETE FROM kp_log WHERE i=3')
    db.close()
    need(show()==commit(stages[-1][0])==deny)
    return stages

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='kpair-check-') as sandbox:
        result=test(sandbox)
    print(json.dumps(result,separators=(',',':')))
