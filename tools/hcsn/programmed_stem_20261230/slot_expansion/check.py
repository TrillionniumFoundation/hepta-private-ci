"""Check frozen source identities, local edits, address collisions and development ablations."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from slot_expansion import consume, legacy_plan, LABELS, LEGACY, parse, Parser
from slot_expansion.field import ADDRESSES, INDEX, CAPACITY, VOTES, compiled
from slot_expansion.develop import data, spans
from task_memory import Memory

PIN = '88bc9536b3799b71dec5e96c75707855834f86a0fd090b92b860fdf3c76df4c6'


def check(ok):
    if not ok:
        raise ValueError('slot expansion check failed')


def verify():
    record = (HERE/'LOCK.json').read_bytes()
    check(sha256(record).hexdigest()==PIN)
    for f,digest in json.loads(record)['sources'].items():
        check(sha256((HERE.parent/f).read_bytes()).hexdigest()==digest)


def inert(r):
    check(r['authority']=='DENY_ALL' and r['executed'] is False)
    return r


def structural():
    vocabulary = ('a in book for at tomorrow this table to the on three ? ” “ Z α 234 9012 cold '
                  "22:00 am ' foo Book state of May album play in will to by").split()
    rng = Random(1003)
    count = 0
    for t in LABELS:
        for _ in range(250):
            text = ' '.join(rng.choices(vocabulary,k=rng.randrange(1,40)))
            p = inert(parse(t,text))
            check(p==consume(t,text)==consume(t,text,'dict'))
            check(all(text[s['start']:s['end']]==s['value'] and s['slot'] in LABELS[t] for s in p['spans']))
            check(all(a['end']<=b['start'] for a,b in zip(p['spans'],p['spans'][1:])))
            check(not set(p['slots']).intersection(p['review']))
            count+=1
    keys = {CAPACITY*INDEX[pair]+i for pair in ADDRESSES for i in range(CAPACITY)}
    check(keys==set(range(212)))
    for task,text in [(None,'test'),('Unknown','abc'),('PlayMusic',''),('PlayMusic','\ud800'),
                      ('PlayMusic','a\x00b'),('GetWeather','a'*4097),(1,None)]:
        p = inert(consume(task,text))
        check(p['task'] is None and p['slots']=={} and not p['spans'])
    check(len(compiled()['rows'])==20)
    return dict(generated=count,addresses=len(keys),invalid_inputs=7,logical_slots=len(ADDRESSES),
                legacy_mapped=sum(len(v) for v in LEGACY.values()))


def projection():
    env = dict(device='desk',session='example',request=2,rev=1,ttl=10)
    multiple = inert(legacy_plan('PlayMusic','Play “Dawn” and “Sunset”.',**env))
    check(multiple['slots']=={'track':['Dawn','Sunset']} and multiple['collisions']==['title'] and not multiple['events'])
    review = inert(consume('PlayMusic','Play “A” “B” “C” “D” “E”.'))
    check(review['review']==['track'] and not review['slots'])
    weather = inert(legacy_plan('GetWeather','Will it be cold and rainy in Chicago?',**env))
    check(weather['collisions']==['condition'] and not weather['events'])
    result = inert(legacy_plan('BookRestaurant','Book a restaurant for two in London on Tuesday.',**env))
    check(result['status']=='partial' and result['unmapped']==['restaurant_type'])
    saved = []
    for mode in ('dict','weights'):
        memory = Memory(mode)
        config = dict(device=env['device'],session=env['session'])
        inert(memory.apply(dict(op='open',request=1,rev=0,**config),now=0))
        for row in result['events']:
            check(inert(memory.apply(row,now=1))['status']=='stored')
        saved.append(inert(memory.apply(dict(op='recall',task='BookRestaurant',request=5,rev=4,**config),now=2)))
    check(saved[0]==saved[1] and saved[0]['slots']==dict(city='London',party_size='two',time='Tuesday'))
    return dict(repeated_title=multiple,overflow=review,merged_condition_rejected=True,
                partial=sorted(result['unmapped']),legacy_read=saved[0])


def edits():
    task,text = 'PlayMusic','Play Synthetic Sky by Demo Group.'
    initial = inert(parse(task,text))
    key = (task,'album','credit_follows')
    tie = inert(Parser({key:8}).parse(task,text))
    changed = inert(Parser({key:0}).parse(task,text))
    check(initial['slots']==dict(album=['Synthetic Sky'],artist=['Demo Group']))
    check(tie['review']==['album','track'] and tie['slots']==dict(artist=['Demo Group']))
    check(changed['slots']==dict(track=['Synthetic Sky'],artist=['Demo Group']))
    check(parse(task,text)==Parser().parse(task,text)==initial)
    for change in ({key:-1},{key:17},{key:True},{('Unknown','album','credit_follows'):8}):
        try:
            Parser(change)
        except ValueError:
            continue
        raise AssertionError('invalid edit accepted')
    return dict(original=initial,tied=tie,changed=changed,rollback=True,invalid_edits=4)


def ablate(folder):
    variants = {'frozen':Parser(),
        'no_music_context':Parser({(t,s,k):0 for k,(t,votes) in VOTES.items()
                                    if k not in ('add_default','music_default') for s in votes}),
        'lexicon_off':Parser({(t,s,'lexicon'):0 for t,s in ADDRESSES}),
        'case_readout_off':Parser({(t,s,'case'):0 for t,s in ADDRESSES})}
    counts = {k:Counter() for k in variants}
    comparison = Counter()
    for task,text,gold in data(folder):
        for name,model in variants.items():
            out = inert(model.parse(task,text))
            p = spans(out)
            exact = p==gold and not out['review']
            counts[name].update(n=1,exact=int(exact),gold=len(gold),predicted=len(p),
                                correct=len(p&gold),review=int(bool(out['review'])))
            if name=='frozen':
                base = exact
            else:
                comparison[name+('_won' if exact>base else '_lost' if exact<base else '_equal')]+=1
    baseline = json.loads((HERE/'DEVELOPMENT.json').read_bytes())['table']['original']['total']
    for c in counts.values():
        c['f1'] = 2*c['correct']/(c['gold']+c['predicted'])
    check(dict(counts['frozen'])==baseline)
    return dict(variants=counts,paired_exact_vs_frozen=comparison,development_only=True)


def run(folder=None):
    verify()
    result = dict(authority='DENY_ALL',executed=False,lock_sha256=PIN,
                  code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  structural=structural(),projection=projection(),edit=edits())
    if folder is not None:
        result['development']=ablate(folder)
    verify()
    return result


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
