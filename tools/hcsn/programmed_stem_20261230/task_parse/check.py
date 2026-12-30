"""Authored development checks only. No corpora or external service are accessed."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from task_parse import LABELS, Parser, parse
from task_parse.weights import RULES, compile_weights, load
from task_parse.form import plan
from task_memory import Memory

PIN = '28e2c00ea9ce35035d9c8ea44fa60928f1c6530853dfd5bcd49068d7edb3fcf7'
A,B,G,P,R,W,S = LABELS
SCOPE = dict(device='desk',session='scratch')


def check(ok):
    if not ok:
        raise ValueError('authored form check mismatch')


def inert(response):
    check(response['authority']=='DENY_ALL' and response['executed'] is False)
    return response


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def verify():
    check(sha(HERE/'LOCK.json')==PIN)
    for f,expected in json.loads((HERE/'LOCK.json').read_bytes())['source_sha256'].items():
        check(sha(HERE.parent/f)==expected)
    model = load()
    check(model==compile_weights())
    for rule,row in model['integer_scores'].items():
        check(len(row)==len(model['labels']) and sum(x>0 for x in row)==1)
        check(RULES[rule]==(model['labels'][row.index(max(row))],max(row)))
    return dict(slot_count=len(model['labels']),rule_count=len(RULES))


def probe(task,text):
    prediction = inert(parse(task,text))
    spans = prediction['spans']
    check(prediction['slots']=={p['slot']:p['value'] for p in spans})
    check(all(0<=p['start']<p['end']<=len(text) and
              text[p['start']:p['end']]==p['value'] and p['slot'] in LABELS[task]
              for p in spans))
    check(all(a['end']<=b['start'] for a,b in zip(spans,spans[1:])))
    check(not set(prediction['review']).intersection(prediction['slots']))
    return prediction


def authored():
    samples = [
        (A,'Add “Echo 3” to my Demo Mix playlist.',dict(title='Echo 3',playlist='Demo Mix')),
        (B,'A table for twenty-five in Berlin on Tuesday at 7 pm.',
         dict(city='Berlin',time='Tuesday at 7 pm',party_size='twenty-five')),
        (G,'Will it be windy in Boston at 8 pm tonight?',
         dict(city='Boston',time='8 pm tonight',condition='windy')),
        (P,'Play “Echo 3” by Example Band on Spotify',
         dict(title='Echo 3',artist='Example Band',service='Spotify')),
        (R,'Rate “Volume 7” 4 out of 5 stars.',dict(title='Volume 7',rating='4',scale='5')),
        (W,'Find the painting "Day One" by Example Group.',
         dict(title='Day One',creator='Example Group',work_type='painting')),
        (S,'Showtimes for “Seven” at Demo Cinema in Boston on Friday.',
         dict(title='Seven',cinema='Demo Cinema',city='Boston',time='Friday'))]
    results = []
    for task,text,expected in samples:
        output = probe(task,text)
        check(output['slots']==expected and not output['review'])
        draft = inert(plan(task,text,**SCOPE,request=2,rev=1,ttl=10))
        check(draft['status']=='draft')
        for backend in ('dict','weights'):
            memory = Memory(backend)
            inert(memory.apply(dict(op='open',**SCOPE,request=1,rev=0),now=0))
            for event in draft['events']:
                check(inert(memory.apply(event,now=1))['status']=='stored')
            n = len(draft['events'])
            query = dict(op='recall',**SCOPE,task=task,request=n+2,rev=n+1)
            check(inert(memory.apply(query,now=2))['slots']==expected)
        results.append(dict(text=text,response=output))
    return results


def grid():
    n = 0
    errors = []
    for count,place,day,clock in product(
            ('2','four','twelve','twenty-five'),('London','San Diego','Paris','Edinburgh'),
            ('tomorrow','Monday','June 5th','2028-03-09'),('6 pm','7:30','noon')):
        text = f'Book a table for {count} in {place} {day} at {clock}.'
        target = dict(party_size=count,city=place,time=f'{day} at {clock}')
        result = probe(B,text)
        n+=1
        if result['slots']!=target or result['review']:
            errors.append(dict(text=text,expected=target,actual=result))
    quotes = 0
    for title,(left,right) in product(
            ('Tomorrow','New York at 9','Four by Two','Friday Night','月面 α','Spotify'),
            (('"','"'),('“','”'),("'","'"),('‘','’'))):
        text = f'Play {left}{title}{right} by Example Group on Apple Music.'
        out = probe(P,text)
        check(out['slots']==dict(title=title,artist='Example Group',service='Apple Music') and not out['review'])
        quotes+=1
    return dict(restaurant=n,restaurant_exact=n-len(errors),restaurant_failures=errors,
                quoted_title_exact=quotes)


def negative():
    tests = [(P,'Play “Red” or “Blue”.','title'),(P,'Play Red Horizon.','title'),
             (P,'Play "Unmatched.','title'),(G,'Weather in Boston or Miami today.','city'),
             (G,'Weather in Berlin on February 29, 2023.','time'),
             (G,'Weather in Berlin on 2022-02-29.','time'),
             (G,'Weather in Berlin on 6/7.','time'),(B,'Table for 2 or 3.','party_size'),
             (B,'A table for 4 at 25:61.','time'),(S,'Showtimes on Tuesday or Wednesday.','time'),
             (B,'Table for six at 7 pm in Berlin on Friday.','time')]
    for task,text,slot in tests:
        out = probe(task,text)
        check(slot in out['review'] and slot not in out['slots'])
        check(not inert(plan(task,text,**SCOPE,request=2,rev=1,ttl=10))['events'])
    for task,text in [('unknown','x'),(G,' '),(G,'x'*4097),(G,[]),(G,'\ud800'),(None,'x')]:
        reply = inert(parse(task,text))
        check(not reply['slots'] and not reply['spans'])
    for patch in ({'device':'桌'},{'ttl':False},{'request':2**31-1},{'rev':256}):
        params = dict(**SCOPE,request=2,rev=1,ttl=10)
        result = inert(plan(B,'Table for four in Paris.',**{**params,**patch}))
        check(result['status']=='bad_header' and not result['events'])
    return dict(ambiguity_or_invalid_slots=len(tests),invalid_inputs=6,bad_draft_headers=4)


def counterexamples():
    rows = []
    for task,text in [(B,'Book a table for 4 on the 31st of April'),
                      (B,'Book for two adults and three children'),
                      (B,'Find a table for one hundred people'),
                      (P,'Play the album Night Wind'),
                      (G,'Weather in basseterre')]:
        output = probe(task,text)
        draft = inert(plan(task,text,**SCOPE,request=2,rev=1,ttl=10))
        check(draft['status']=='review' and not draft['events'])
        rows.append(dict(text=text,baseline_slots=output['slots'],baseline_review=output['review'],
                         guarded_draft_review=draft['review'],events=0))
    return rows


def rollback():
    text = 'Play “Day 3” by Group X on Spotify.'
    before = probe(P,text)
    trial = inert(Parser({'quoted_title':9}).parse(P,text))
    after = inert(Parser().parse(P,text))
    check(trial['slots']=={'artist':'Group X','service':'Spotify'} and trial['review']==['title'])
    check(after==before==probe(P,text))
    for changes in ({'bad_rule':1},{'quoted_title':17},{'quoted_title':-1},{'quoted_title':True}):
        try:
            Parser(changes)
        except ValueError:
            continue
        raise AssertionError('invalid edit accepted')
    return dict(text=text,rule='quoted_title',original=before,threshold_crossed=trial,
                restored_equal=True,rejected_edits=4)


def dialogue(mode):
    memory = Memory(mode)
    inert(memory.apply(dict(op='open',request=1,rev=0,**SCOPE),now=0))
    rev,q = 1,1
    log = []
    for tick,text in enumerate(['A table for four, please.','In Lisbon.','Tomorrow at 6:30 PM.',
                                'At a Greek restaurant.','In London or Paris.','In Rome.'],1):
        draft = inert(plan(B,text,**SCOPE,request=q+1,rev=rev,ttl=20))
        statuses = []
        for event in draft['events']:
            q+=1
            result = inert(memory.apply(event,now=tick))
            statuses.append(result['status'])
            if result['status']!='stored':
                break
            rev = result['rev']
        q+=1
        state = inert(memory.apply(dict(op='recall',task=B,**SCOPE,request=q,rev=rev),now=tick))
        log.append(dict(text=text,review=draft['review'],events=statuses,state=state))
    check(log[3]['state']['slots']==dict(city='Lisbon',time='Tomorrow at 6:30 PM',
                                         cuisine='Greek',party_size='four'))
    check(log[4]['review']==['city'] and log[5]['events']==['conflict'])
    check(log[3]['state']==log[4]['state']==log[5]['state'])
    last = inert(memory.apply(dict(op='recall',task=B,**SCOPE,request=q+1,rev=rev),now=24))
    check(last['slots']=={})
    return dict(turns=log,expired=last)


def run():
    info = verify()
    result = dict(authority='DENY_ALL',executed=False,lock_sha256=PIN,weights=info,
                  development_only=True,independent_examples=0,authored=authored(),
                  grid=grid(),negative=negative(),known_limits=counterexamples(),
                  edit=rollback(),form=dialogue('weights'),
                  additional_sources={f:sha(HERE/f) for f in ('check.py','form.py')})
    check(result['form']==dialogue('dict') and verify()==info)
    return result


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
