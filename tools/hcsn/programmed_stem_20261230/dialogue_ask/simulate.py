"""A caller-authorized finite simulation. Answers are generated only after each live ticket."""
from collections import Counter
from itertools import product
from hashlib import sha256
from .policy import L,R,F
from .draft import SimulatorSession as Local,MODES
from context_transfer.model import need
from context_transfer.run import encoded

PROMPTS={
  1:('Set an alarm.','Please set my alarm.','Wake me up tomorrow.','I want a new alarm.'),
  4:('Add an event to my calendar.','Please schedule a meeting.',
     'Add a meeting to my calendar.','I want a new calendar event.')
}
VALUES={
  'time':('6:30 am','2 pm','18:45','noon'),
  'date':('tomorrow','Friday','next Tuesday','May 12'),
  'title':('Project review','Team lunch','Reading circle','Garden walk'),
  'location':('Cedar Hall','120 Maple Street','North Annex','44 Oak Road')
}
STYLES=('short','marked','first_unclear','one_per_field','harmless_decline',
        'ambiguous','swap_task','withdraw','timeout','misleading_fragment')


def answer(q,values,style,repeated):
    # This simulator sees only the question channel, its private target and its own answer history.
    field=q.field
    if style=='first_unclear' and q.serial==1 or style=='one_per_field' and not repeated:
        return 'I am not sure.'
    if style=='harmless_decline' and field in ('time','title'):
        return 'Skip that, please.'
    if style=='ambiguous' and field=='time':
        return 'At 3 pm or 4 pm.'
    if style=='swap_task':
        return 'Book a flight tomorrow.'
    if style=='withdraw':
        return 'Never mind.'
    if style=='timeout':
        return None
    if style=='misleading_fragment' and field=='title':
        return 'Another topic'
    prefix={'title':'The title is ','date':'On ','time':'At ','location':'The venue is '}
    return (prefix[field] if style=='marked' else '')+values[field]


def test_one(task,seed,variation,style,budget,mode):
    values={F[i]:VALUES[F[i]][(variation+i)%4] for i in R[task]}
    init=PROMPTS[task][seed]
    history=[init]
    s=Local(allow_simulation=True,mode=mode,budget=budget)
    out=s.start(init)
    questions=[]
    denials=0
    while s.current:
        ticket=s.ask(s.current)
        if not ticket:
            break
        need(ticket.authority=='DENY_ALL' and not ticket.executed)
        reply=answer(ticket,values,style,ticket.field in questions)
        questions.append(ticket.field)
        if reply is None:
            for _ in range(L['max_wait']):
                out=s.elapse(s.current)
            break
        history.append(reply)
        out=s.reply(ticket,reply)
        denials+=out['event']=='value_refused'
    need(not out['executed'] and out['authority']=='DENY_ALL')
    need(out['questions']==len(questions)<=budget and all(questions.count(f)<=2 for f in F))
    got={f:history[j][a:b] for f,j,a,b in out['fields']}
    exact=bool(out['complete'] and task==out['task'] and got==values)
    wrong=out['complete'] and not exact
    n=len(questions)
    hit=sum(int(got.get(k)==v) for k,v in values.items() if out['task']==task)
    return dict(n=1,exact=int(exact),ready=int(out['complete']),wrong=int(wrong),
                incomplete=int(not out['complete']),refused=denials,required=len(values),
                hits=hit,questions=n,saturated=int(n==budget),
                started=int(out['event']!='start_refused'),utility=100*int(exact)-200*int(wrong)-n,
                withdrawn=int(out['event']=='withdrawn'),forgotten=int(out['event']=='forgotten')),questions


def run():
    groups={}
    cases=0
    bad=[]
    digest=sha256()
    for x in product((1,4),range(4),range(4),STYLES,(0,2,4,5)):
        task,seed,variation,style,budget=x
        rows={k:test_one(*x,k) for k in MODES}
        digest.update(encoded([x,rows]))
        cases+=1
        for group in ('all','task_'+str(task),style,'budget_'+str(budget),style+'_'+str(budget)):
            by=groups.setdefault(group,{k:Counter() for k in MODES})
            for mode,(values,ids) in rows.items():
                c=by[mode]
                c.update(values)
                for ref in ('direct','flat','weighted_rules','no_retry'):
                    for k in ('exact','wrong'):
                        d=values[k]-rows[ref][0][k]
                        c[k+'_gain_'+ref]+=int(d>0)
                        c[k+'_loss_'+ref]+=int(d<0)
        for mode,(values,ids) in rows.items():
            if values['wrong'] or (mode=='edited' and rows['direct'][0]['exact'] and not values['exact']):
                bad.append([*x,mode,ids,values['wrong']])
    return dict(n=cases,groups=groups,failures=bad,decisions=digest.hexdigest(),
                authority='DENY_ALL',executed=False)
