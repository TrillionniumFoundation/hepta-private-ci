"""Balance true slot continuations against unrelated answers and role conflicts."""
from pathlib import Path
import sys,json
from collections import Counter

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell import stress as old
from dialogue_cell import guard as G
from dialogue_cell.state import need
from context_transfer.run import encoded


def run():
    reports={}
    for mode in G.MODES:
        z=Counter()
        for task in old.REQUESTS:
            def prepare(prompt):
                s=G.Guarded(mode)
                s.feed('USER',old.REQUESTS[task])
                s.feed('SYSTEM',old.PROMPTS[prompt])
                return s
            for msg in old.REPLIES:
                a=prepare(task)
                b=prepare(5-task)
                saved=b.state
                positive=a.feed('USER',msg)
                need(b.state==saved)
                conflict=b.feed('USER',msg)
                z['positive_n']+=1
                z['correct_fill']+=int(positive['phase']=='fill' and positive['index']==task)
                z['conflict_n']+=1
                z['conflict_accepted']+=int(conflict['index']>=0)
                if mode in ('guard','owner_only'):
                    need(conflict['index']==-1)
                for stop in old.STOP:
                    s=prepare(task)
                    need(s.feed('USER',stop)['phase']=='cancel')
                    need(s.feed('USER',msg)['phase']!='fill')
                    z['cancel_then_reply']+=1
            for msg in old.UNRELATED:
                a=prepare(task)
                r=a.feed('USER',msg)
                z['unrelated_n']+=1
                z['unrelated_fill']+=int(r['phase']=='fill')
            for msg in ('Please put this aside.','A new subject.','Do you know a joke?','I need help.',
                        'Start over.','On second thought, wait.','Maybe not.', 'Skip that.'):
                r=prepare(task).feed('USER',msg)
                z['new_unrelated_n']+=1
                z['new_unrelated_fill']+=int(r['phase']=='fill')
            for msg in ('Wake up','Lunch break','Weekly check in','Tea with friends'):
                s=G.Guarded(mode)
                s.feed('USER',old.REQUESTS[task])
                s.feed('SYSTEM','What title should I use?')
                r=s.feed('USER',msg)
                z['title_n']+=1
                z['title_fill']+=int(r['phase']=='fill' and r['index']==task)
            s=G.Guarded(mode)
            s.feed('SYSTEM',old.PROMPTS[task])
            r=s.feed('USER','At noon.')
            z['unanchored_fill']+=int(r['phase']=='fill')
        reports[mode]=z
    return dict(modes=reports,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(encoded(run()).decode(),end='')
