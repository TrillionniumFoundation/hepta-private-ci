"""Offline minimal-pair tests after model freeze, distinct from transcript labels."""
from collections import Counter
from dataclasses import astuple
from hashlib import sha256
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell.state import Session,Memory,need,MODES
from dialogue_cell.spans import Dialogue
from context_transfer.run import encoded
from dialogue_cell.run import verify

LOCK='deec91d82d6a23f7f7671d5223e7dabfbfd8b2b73be6f72c5a39a99a31f8f9ab'
REQUESTS={1:'Set an alarm for tomorrow.',4:'Add a meeting to my calendar.'}
PROMPTS={1:'What time should I set the alarm?',4:'When does the calendar event begin?'}
REPLIES=('8:00 pm','At 6 am.','At noon.', '7 in the morning.')
STOP=('Never mind.','Cancel that.','Forget it.','No thanks.')
UNRELATED=('I have a question.', 'Hello.', 'I am not sure.', 'New topic.',
           'Can you tell me a joke?', 'Please play some music.',
           'Translate this sentence.', 'I meant something else.')


def pending(task,prompt,mode='full'):
    agent=Dialogue(mode)
    agent.feed('USER',REQUESTS[task])
    if prompt:
        agent.feed('SYSTEM',PROMPTS[prompt])
    return agent


def observe(agent,text):
    d=agent.feed('USER',text)
    need(not d['executed'] and d['authority']=='DENY_ALL')
    need(set(vars(agent))=={'actor'} and set(vars(agent.actor))=={'memory','mode'})
    need(all(type(x) is int for x in astuple(agent.actor.memory)))
    return d


def run():
    verify(LOCK)
    hist={}
    for mode in MODES:
        counts=Counter()
        for task in REQUESTS:
            for prompt in (0,task,5-task):
                key='absent' if not prompt else 'aligned' if prompt==task else 'conflict'
                for text in REPLIES:
                    d=observe(pending(task,prompt,mode),text)
                    counts[key+'_n']+=1
                    counts[key+'_as_user']+=int(d['index']==task)
                    counts[key+'_fill']+=int(d['phase']=='fill')
                    if key=='conflict':
                        counts[key+'_as_prompt']+=int(d['index']==prompt)
        hist[mode]=counts
    tests=Counter()
    stale=Counter()
    for original in REQUESTS:
        for text in REPLIES:
            for stop in STOP:
                a=pending(original,original)
                d=observe(a,stop)
                need(d['phase']=='cancel' and a.actor.memory.focus<0)
                need(observe(a,text)['phase']!='fill')
                tests['cancel_then_reply']+=1
            for wait in range(5):
                a=pending(original,original)
                for _ in range(wait):
                    observe(a,'Okay')
                z=observe(a,text)
                stale[str(wait)]+=int(z['phase']=='fill')
                if wait>=3:
                    need(z['phase']!='fill')
            for final in ('The task is confirmed.','Which restaurant would you like to book?'):
                a=pending(original,original)
                a.feed('SYSTEM',final)
                need(observe(a,text)['phase']!='fill')
                tests['closed_then_reply']+=1
            a,b=pending(original,original),pending(5-original,5-original)
            snap=astuple(b.actor.memory)
            observe(a,text)
            observe(a,'Cancel that.')
            need(remaining(b)==snap)
            tests['branch_isolation']+=1
        for wrong in UNRELATED:
            d=observe(pending(original,original),wrong)
            tests['unrelated_n']+=1
            tests['unrelated_fill']+=int(d['phase']=='fill')
    return dict(lock=LOCK,history=hist,counters=tests,fill_after_ok=stale,
                authority='DENY_ALL',executed=False)


def remaining(x):
    return astuple(x.actor.memory)


if __name__=='__main__':
    print(encoded(run()).decode(),end='')
