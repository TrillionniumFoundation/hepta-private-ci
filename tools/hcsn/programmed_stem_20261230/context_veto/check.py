"""Offline receipt cross-check. No model, external corpora or network required."""
from hashlib import sha256
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
PINS={
    'LOCK':'6d02257d67be956d7d7366bb3dd1faf20eafe4e2cccfd5980655f766091e41fc',
    'KNOWN':'ed680f10f6e6e5fec176848d536985d863fd066078312ef3cc2b77205ad0b54a',
    'DEV_DECISIONS':'f8b28973894ba4895cf76011a9b5c0f93786f35fcafbf3b6ebab2c7d68317e5a',
    'DEV_RESULTS':'3a84ee221ac81b9170696127e3d844f2057e492c526bbc26eb7b7090798f413f'
}


def need(x):
    if not x:
        raise ValueError('inconsistent receipt')


def read(name):
    data=(ROOT/(name+'.json')).read_bytes()
    need(sha256(data).hexdigest()==PINS[name])
    obj=json.loads(data)
    need(obj['authority']=='DENY_ALL')
    if name!='LOCK':
        need(obj['lock']==PINS['LOCK'] and obj['executed'] is False)
    return obj


def check(p,arms):
    n=p['n']
    old=p['relative_child']
    need(n==sum(p['support']) and set(arms)==set(old))
    terms=[(k,z,'child') for k,z in old.items()]
    terms.extend(('compensation',z,base) for base,z in p['primary_vs'].items())
    for name,z,base in terms:
        need(z['decisions']==old[name]['decisions'])
        need(z['known_correct']==sum(z['right'][:-1]))
        need(0<=z['external_accepted']==p['support'][-1]-z['right'][-1])
        need(z['missed']+z['known_correct']+z['known_wrong']==n-p['support'][-1])
        need(sum(z['gain'])+sum(z['loss'])<=z['changed']<=n)
        need(z['gain'][-1]==z['fixed_false'] and z['loss'][-1]==z['new_false'])
        for i,(a,b) in enumerate(zip(old[base]['right'],z['right'],strict=True)):
            need(0<=b==a+z['gain'][i]-z['loss'][i]<=p['support'][i])
    # The veto can only move an accepted decision to abstention, hence it
    # cannot add a correct positive, or add an external false acceptance.
    for name in ('hard','unscoped','no_extension','veto','agree'):
        z=old[name]
        need(z['new_false']==sum(z['gain'][:-1])==0)
        need(z['changed']==z['fixed_false']+z['missed']-old['child']['missed'])
    a=p['primary_vs']['veto']
    need(a['fixed_false']==sum(a['loss'][:-1])==0)
    need(a['changed']==old['veto']['missed']-a['missed']+a['new_false'])
    need(old['compensation']['changed']==old['veto']['changed']+a['changed'])
    need(old['recover_only']['changed']==a['changed'])
    need(p['evidence'].get('recovered',0)==a['changed'])
    need(p['evidence'].get('denied',0)==old['veto']['changed'])
    if p['groups']:
        need(sum(v['n'] for v in p['groups'].values())==n)
        for name in ('child','compact','field','veto','compensation'):
            z=old[name]
            need(sum(r.get(name+'_false',0) for r in p['groups'].values())==z['external_accepted'])
            need(sum(r.get(name+'_correct',0) for r in p['groups'].values())==z['known_correct'])
        e=p['exact_explicit']
        if e:
            need(0<=e['veto']<=e['child']<=e['n'])
            need(e['veto']<=e['compensation']<=e['n'])
    return [old[k]['known_correct']-old[k]['external_accepted'] for k in ('compact','child','veto','compensation')]


def run():
    lock=read('LOCK')
    for name,digest in lock['sha256'].items():
        if name.startswith('context_veto/'):
            need(sha256((ROOT.parent/name).read_bytes()).hexdigest()==digest)
    known=read('KNOWN')
    dev=read('DEV_RESULTS')
    decisions=read('DEV_DECISIONS')
    need(dev['receipt']==PINS['DEV_DECISIONS'])
    need(dev['previous']==decisions['previous']==PINS['KNOWN'])
    source=decisions['source']
    need(source['n']==dev['panel']['n'])
    need(sum(source[k] for k in ('filtered','duplicates','inactive','n'))==source['total'])
    need(len(known['panels'])==11 and set(known['panels'])==set(known['decisions']))
    for name,p in {**known['panels'],'dev':dev['panel']}.items():
        print(name,p['n'],check(p,known['arms']))


if __name__=='__main__':
    run()
