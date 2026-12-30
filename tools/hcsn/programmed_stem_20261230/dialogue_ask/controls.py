"""Post-failure confirmatory simulation, with a stronger no-HIA direct baseline."""
from pathlib import Path
import sys,json,argparse
from itertools import product
from collections import Counter
from hashlib import sha256

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ask import run as D,simulate as M
from dialogue_ask.confirm import Confirmation as Session,Verify
from context_transfer.model import need
from context_transfer.run import encoded
from dialogue_ask.policy import F,L,R

LOCK='d26e22d25fb3aaa8a7b531b3dd3095752161ab2f251d363085ed45d8e286e864'
BASE='2602f9a390e4ff435e15457a2d1e6d4195a06e694c4c1f052c8e0ce7b05d1067'
ARMS={
    'old':('edited','never','cooperative'),
    'direct_plus':('improved_direct','never','cooperative'),
    'rules_verify':('improved_direct','bare','cooperative'),
    'confirm':('edited','bare','cooperative'),
    'always':('edited','always','cooperative'),
    'binary':('edited','bare','binary'),
    'blind_yes':('edited','bare','blind_yes'),
    'decline':('edited','bare','decline')
}


def check(pin):
    D.check(LOCK)
    need(sha256((ROOT/'SIMULATION.json').read_bytes()).hexdigest()==BASE)
    files=('controls.py','confirm.py','CONFIRM_PROTOCOL_ZH.md')
    val=D.save('CONFIRM_LOCK',pin is None,previous=LOCK,baseline=BASE,
               sha256={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in files})
    need(pin is None or val==pin)


def feedback(q,target,history,kind):
    j,a,b=q.candidate
    if kind=='decline':
        return 'No.'
    if kind=='blind_yes' or target==history[j][a:b]:
        return 'Yes.'
    if kind=='binary':
        return 'No.'
    return 'No, the title is "' + target + '".'


def simulate(task,seed,variation,style,budget,arm):
    mode,policy,user=ARMS[arm]
    s=Session(allow_simulation=True,budget=budget,control=mode,scope=policy)
    private={F[i]:M.VALUES[F[i]][(i+variation)%4] for i in R[task]}
    history=[M.PROMPTS[task][seed]]
    out=s.start(history[0])
    asks=[]
    checked=repaired=confirmed=0
    while s.current:
        q=s.ask(s.current)
        if q is None:
            break
        if isinstance(q,Verify):
            checked+=1
            reply=feedback(q,private['title'],history,user)
        else:
            reply=M.answer(q,private,style,q.field in asks)
        asks.append(q.field)
        if reply is None:
            for _ in range(L['max_wait']):
                out=s.elapse(s.current)
            break
        history.append(reply)
        out=s.reply(q,reply)
        repaired+=int(out['event']=='repaired')
        confirmed+=int(out['event']=='confirmed')
    need(len(asks)==out['questions']<=budget and all(asks.count(f)<=2 for f in F))
    need(out['authority']=='DENY_ALL' and not out['executed'])
    need(not out['pending_title'] or not out['complete'])
    got={f:history[j][a:b] for f,j,a,b in out['fields']}
    exact=bool(out['task']==task and out['complete'] and got==private)
    bad=out['complete'] and not exact
    return dict(n=1,exact=int(exact),wrong=int(bad),questions=len(asks),
                hits=sum(int(got.get(k)==v) for k,v in private.items() if out['task']==task),
                checks=checked,confirmed=confirmed,repaired=repaired,pending=int(out['pending_title']),
                utility=100*int(exact)-200*int(bad)-len(asks))


def test():
    def prepare():
        s=Session(allow_simulation=True)
        s.start('Add an event to my calendar.')
        for v in ('6 pm','Friday','Lunch group'):
            s.reply(s.ask(s.current),v)
        q=s.ask(s.current)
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
    need(a.reply(a.ask(a.current),'North Annex')['complete'])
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
