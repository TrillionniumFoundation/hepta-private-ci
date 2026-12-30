"""Revision to the test fixture only. Preserve the failed assumption in CONFIRM_FIX."""
from pathlib import Path
import sys,json,argparse
from itertools import product
from collections import Counter
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ask.controls import check as previous,simulate,ARMS,Verify,Session,D,M,need,encoded

PREVIOUS='a45f425f11252bf647d7721c06fb315712403167dcc63ab33a9be51e780b5815'


def check(pin):
    previous(PREVIOUS)
    d=D.save('CONFIRM_FIX',pin is None,previous=PREVIOUS,
             failure='controls.test assumed time/date/title but first request emitted time/title/date',
             change='follow actual questions in preparation and completion of state tests',
             sha256={'recheck.py':sha256((ROOT/'recheck.py').read_bytes()).hexdigest()})
    need(pin is None or d==pin)
    return d


def test():
    def prepare():
        s=Session(allow_simulation=True)
        s.start('Add an event to my calendar.')
        values={'time':'6 pm','date':'Friday','title':'Lunch group','location':'North Annex'}
        for _ in range(5):
            q=s.ask(s.current)
            if isinstance(q,Verify):
                break
            need(q is not None)
            s.reply(q,values[q.field])
        need(isinstance(q,Verify) and not s.status()['complete'])
        need(all(f!='title' for f,j,a,b in s.status()['fields']))
        return s,q
    a,q=prepare()
    b,w=prepare()
    actions=[lambda:a.reply(w,'Yes'),lambda:a.revise(a.current,'title','Tea time')]
    count=0
    for fn in actions:
        try:
            fn()
        except ValueError:
            count+=1
    need(a.reply(q,'No, the title is "Garden walk".')['event']=='repaired')
    while not a.status()['complete']:
        key=a.ask(a.current)
        need(key is not None and key.field in ('date','location','time'))
        a.reply(key,{'date':'Friday','location':'North Annex','time':'6 pm'}[key.field])
    b.start('Set an alarm.',replace=b.current)
    for s,key in ((a,q),(b,w)):
        try:
            s.reply(key,'Yes')
        except ValueError:
            count+=1
    need(count==4)
    for text in ('Maybe','No','Never mind.','Book a hotel.'):
        s,q=prepare()
        out=s.reply(q,text)
        need(not out['complete'] and all(f!='title' for f,j,a,b in out['fields']))
        count+=1
    return count


def run(pin,collect):
    check(pin)
    checks=test()
    groups={}
    exceptions=[]
    d=sha256()
    for args in product((1,4),range(4),range(4),M.STYLES,(0,2,4,5)):
        t,seed,variant,style,budget=args
        values={k:simulate(*args,k) for k in ARMS}
        d.update(encoded([args,values]))
        for key in ('all','task_'+str(t),'budget_'+str(budget),style):
            z=groups.setdefault(key,{k:Counter() for k in ARMS})
            for k,v in values.items():
                c=z[k]
                c.update(v)
                for field in ('exact','wrong'):
                    delta=v[field]-values['old'][field]
                    c[field+'_gain']+=int(delta>0)
                    c[field+'_loss']+=int(delta<0)
        primary=values['confirm']
        if primary['wrong'] or primary['exact']<values['old']['exact']:
            exceptions.append(list(args))
    prev=json.loads((ROOT/'SIMULATION.json').read_bytes())['groups']
    for key,batch in groups.items():
        for metric in ('n','exact','wrong','hits','questions','utility'):
            need(batch['old'][metric]==prev[key]['edited'][metric])
    check(pin)
    D.save('CONFIRM',collect,lock=pin,tests=checks,groups=groups,
           exceptions=exceptions,digest=d.hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    run(a.lock,a.collect)
