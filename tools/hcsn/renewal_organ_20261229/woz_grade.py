"""MultiWOZ 2.2: frozen eight-slot aggregate evaluator, Python 3.10+.
grade(split, root, arms) is the scoring entry point. The CLI runs synthetic
and optional schema / README checks only. No model imports, network or writes.
"""
import argparse
from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import random

REPO='budzianowski/multiwoz'
COMMIT='fe0c8e65cfcd8462bd33c86e35f21addc84ca82b'
TREE='2f5c0eb41655b9c4207b584b88ded777170925ce'
META_SHA='a4964eb2f5d9242de76f022cca9cfaaed3b6396f805aa6d72c2b01dc6b510d1b'
DOCS={'README.md':'a9b2c9bb4ca61fdf1eb64a3c5d421271b14ffcc45029852fd26c71ca32302c9e',
      'schema.json':'ae9e2390f38fb967af64623c2f4f7e0c636fb377ad523b582a03161d3ddbdf68'}
DIR='data/MultiWOZ_2.2'
SLOTS=('restaurant-bookday','restaurant-bookpeople','restaurant-booktime',
       'hotel-bookday','hotel-bookpeople','hotel-bookstay','train-day','train-bookpeople')
DOMAINS=('restaurant','hotel','train')
PANELS=('nonempty','first_nonempty','changed_nonempty','changed_after_first',
        'changed_any','all','outside')+DOMAINS
BASE='latch'
SEED=20261229
N_BOOT=4096


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    result={}
    for key,value in pairs:
        need(key not in result,'duplicate JSON key')
        result[key]=value
    return result


def read_pinned(path,oid,n):
    raw=path.read_bytes()
    need(len(raw)==n and sha1(b'blob %d\0'%n+raw).hexdigest()==oid,'blob pin')
    return raw


def metadata():
    for root in (Path(__file__).resolve().parent,Path.cwd(),Path.cwd()/'tools/hcsn/renewal_organ_20261229'):
        path=root/'woz_meta.json'
        if path.is_file():
            break
    raw=path.read_bytes()
    need(digest(raw)==META_SHA,'inventory')
    m=json.loads(raw,object_pairs_hook=unique)
    need((m['repo'],m['commit'],m['tree'])==(REPO,COMMIT,TREE),'source')
    return m


def plan(split):
    need(split in ('test','dev'),'split')
    rows=[tuple(item) for item in metadata()['files'] if item[0].startswith(f'{DIR}/{split}/')]
    need([p for p,_,_ in rows]==[f'{DIR}/{split}/dialogues_{i:03d}.json' for i in (1,2)],'coverage')
    return rows


def verify_docs(specs):
    listing={p:(oid,n) for p,oid,n in metadata()['files']}
    for name,expected in DOCS.items():
        raw=read_pinned(Path(specs)/name,*listing[f'{DIR}/{name}'])
        need(digest(raw)==expected,'document digest')
        if name=='schema.json':
            services=json.loads(raw,object_pairs_hook=unique)
            slots={k['name']:s['service_name'] for s in services for k in s['slots']}
            need(all(slots.get(k)==k.split('-')[0] for k in SLOTS),'eight-slot registration')
    return True


def _seal(arms):
    need(type(arms) is dict and BASE in arms and all(type(k) is str and k for k in arms),'arms')
    result={}
    for name,arm in arms.items():
        rows=[]
        for obj in arm:
            need(type(obj) is dict and all(type(k) is str and type(v) is str for k,v in obj.items()),
                 'prediction must be a string dictionary')
            rows.append(obj.copy())
        result[name]=rows
    need(len({len(arm) for arm in result.values()})==1,'arm lengths')
    return result


def _reference(turn):
    out={}
    for frame in turn['frames']:
        state=frame['state']['slot_values']
        need(type(state) is dict,'state values')
        for k in SLOTS:
            if k in state:
                vs=state[k]
                need(type(vs) is list and all(type(v) is str for v in vs),'candidate type')
                if vs:
                    out.setdefault(k,set()).update(vs)
    return {k:frozenset(out[k]) for k in SLOTS if k in out}


def _dialogues(records,path):
    need(type(records) is list and records,'file contents')
    for di,record in enumerate(records):
        rows=[]
        for ti,t in enumerate(record['turns']):
            need(t['speaker'] in ('USER','SYSTEM'),'speaker')
            if t['speaker']=='USER':
                uid=digest(f'{COMMIT}/{path}/{di}/{ti}'.encode())
                rows.append((uid,_reference(t)))
        need(rows,'dialogue with no USER')
        yield rows


def _corpus(root,entries):
    for p,oid,n in entries:
        raw=read_pinned(Path(root)/p,oid,n)
        yield from _dialogues(json.loads(raw,object_pairs_hook=unique),p)


def _measure(gold,pred):
    overlap=gold.keys()&pred.keys()
    match=sum(pred[k] in gold[k] for k in overlap)
    same=gold.keys()==pred.keys()
    return Counter(n=1,exact=int(same and match==len(gold)),keys_exact=int(same),
        reference_nonempty=int(bool(gold)),emitted=int(bool(pred)),
        reference_fields=len(gold),predicted_fields=len(pred),key_overlap=len(overlap),
        matched_fields=match,missing_fields=len(gold)-len(overlap),
        extra_fields=len(pred)-len(overlap),wrong_value_fields=len(overlap)-match,
        unknown_fields=sum(k not in SLOTS for k in pred))


def _zero():
    return Counter({k:0 for k in _measure({},{})})


def _panel(names):
    return dict(n=0,dialogues=0,arms={k:_zero() for k in names},
                paired={k:Counter(improved=0,declined=0,both_exact=0,both_wrong=0)
                        for k in names if k!=BASE})


def _row(panel,gold,pred):
    panel['n']+=1
    bits={}
    for name,data in pred.items():
        counts=_measure(gold,data)
        panel['arms'][name].update(counts)
        bits[name]=counts['exact']
    a=bits[BASE]
    diff=[]
    for name,t in panel['paired'].items():
        b=bits[name]
        t[('both_wrong','improved','declined','both_exact')[a*2+b]]+=1
        diff.append(b-a)
    return diff


def _selected(gold,previous,seen):
    yield 'all'
    if gold!=previous:
        yield 'changed_any'
    if gold:
        yield 'nonempty'
        if not seen:
            yield 'first_nonempty'
        if gold!=previous:
            yield 'changed_nonempty'
            if seen:
                yield 'changed_after_first'
        for domain in DOMAINS:
            if any(k.startswith(domain+'-') for k in gold):
                yield domain
    else:
        yield 'outside'


def _project(obj,panel):
    return {k:v for k,v in obj.items() if k.startswith(panel+'-')} if panel in DOMAINS else obj


def _pp(num,den):
    return round(100*num/den,6) if den else None


def _intervals(clusters,n_arms):
    """Resample eligible dialogues, recomputing the ratio of paired turn sums."""
    n=len(clusters)
    if not n:
        return [None]*n_arms
    sizes=[c[0] for c in clusters]
    nz=[[(i,c[j+1]) for i,c in enumerate(clusters) if c[j+1]] for j in range(n_arms)]
    values=[[] for _ in range(n_arms)]
    rng=random.Random(SEED)
    if any(nz):
        draw=rng.randrange
        for _ in range(N_BOOT):
            weights=[0]*n
            for _ in range(n):
                weights[draw(n)]+=1
            den=sum(w*k for w,k in zip(weights,sizes))
            for j,col in enumerate(nz):
                if col:
                    values[j].append(100*sum(weights[i]*d for i,d in col)/den)
    lo=(N_BOOT+39)//40-1
    hi=(39*N_BOOT+39)//40-1
    ans=[]
    for v in values:
        v.sort()
        ans.append([round(v[lo],6),round(v[hi],6)] if v else [0.,0.])
    return ans


def _finish(panel,clusters):
    n=panel['n']
    panel['dialogues']=len(clusters)
    need(n==sum(x[0] for x in clusters),'dialogue accounting')
    for c in panel['arms'].values():
        need(c['n']==n and c['exact']<=c['keys_exact']<=n and
             c['reference_fields']==c['missing_fields']+c['key_overlap'] and
             c['predicted_fields']==c['extra_fields']+c['key_overlap'] and
             c['key_overlap']==c['wrong_value_fields']+c['matched_fields'],'field accounting')
        c['accuracy_percent']=_pp(c['exact'],n)
    intervals=_intervals(clusters,len(panel['paired']))
    for j,(name,t) in enumerate(panel['paired'].items()):
        d=t['improved']-t['declined']
        need(sum(t.values())==n and d==sum(c[j+1] for c in clusters) and
             d==panel['arms'][name]['exact']-panel['arms'][BASE]['exact'],'paired accounting')
        t['delta_count']=d
        t['delta_pp']=_pp(d,n)
        t['ci95_pp']=intervals[j]


def _evaluate(dialogues,arms):
    names=tuple(arms)
    panels={k:_panel(names) for k in PANELS}
    clusters={k:[] for k in PANELS}
    fields={k:{name:Counter(reference=0,predicted=0,matched=0,missing=0,extra=0,wrong=0)
               for name in names} for k in SLOTS}
    h=sha256()
    length=len(arms[BASE])
    pos=0
    for dialog in dialogues:
        previous={}
        seen=False
        counts={p:[0]*len(names) for p in PANELS}
        for uid,gold in dialog:
            need(pos<length,'fewer predictions than USER turns')
            h.update(uid.encode('ascii'))
            pred={k:arm[pos] for k,arm in arms.items()}
            pos+=1
            for k in SLOTS:
                for name,guess in pred.items():
                    c=fields[k][name]
                    c['reference']+=k in gold
                    c['predicted']+=k in guess
                    if k in gold and k in guess:
                        c['matched' if guess[k] in gold[k] else 'wrong']+=1
                    elif k in gold:
                        c['missing']+=1
                    elif k in guess:
                        c['extra']+=1
            for p in _selected(gold,previous,seen):
                y=_project(gold,p)
                x={k:_project(v,p) for k,v in pred.items()}
                diffs=_row(panels[p],y,x)
                counts[p][0]+=1
                for j,d in enumerate(diffs,1):
                    counts[p][j]+=d
            seen=seen or bool(gold)
            previous=gold
        for p,c in counts.items():
            if c[0]:
                clusters[p].append(tuple(c))
    need(pos==length,'more predictions than USER turns')
    for p in PANELS:
        _finish(panels[p],clusters[p])
    need(panels['all']['n']==pos==panels['nonempty']['n']+panels['outside']['n'] and
         panels['changed_nonempty']['n']==panels['changed_after_first']['n']+panels['first_nonempty']['n'] and
         panels['first_nonempty']['n']==panels['nonempty']['dialogues'],'panel accounting')
    for name in names:
        total=panels['all']['arms'][name]
        inside=panels['nonempty']['arms'][name]
        outside=panels['outside']['arms'][name]
        need(total['exact']==inside['exact']+outside['n']-outside['emitted'],'outside accounting')
        for sub,count in [('matched','matched_fields'),('wrong','wrong_value_fields'),
                          ('missing','missing_fields'),('extra','extra_fields')]:
            extra=total['unknown_fields'] if sub=='extra' else 0
            need(sum(fields[k][name][sub] for k in SLOTS)+extra==total[count],'per-field accounting')
    return dict(users=pos,dialogues=panels['all']['dialogues'],uids_sha256=h.hexdigest(),panels=panels,
                fields=fields,baseline=BASE,slots=list(SLOTS),
                bootstrap=dict(seed=SEED,repetitions=N_BOOT,cluster='eligible_dialogue',
                               interval='paired nearest-rank percentile 95%, percentage points'))


def grade(split,root,arms):
    """Score a dict of flat complete snapshots in pinned USER order, including latch."""
    entries=plan(split)
    copies=_seal(arms)
    result=_evaluate(_corpus(root,entries),copies)
    result['source']=dict(repo=REPO,split=split,commit=COMMIT,tree=TREE,files=len(entries),
                         inventory_sha256=META_SHA,script_sha256=digest(Path(__file__).read_bytes()))
    return result


def self_test():
    """Only invented states and predictions. No serialized dialogue files."""
    def fail(fn):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError('expected rejection')

    def user(*frames):
        return dict(speaker='USER',frames=[dict(state=dict(slot_values=x)) for x in frames])
    system=dict(speaker='SYSTEM')
    r,h,t=SLOTS[0],SLOTS[4],SLOTS[6]
    dialogs=[dict(turns=[user({}),system,user({r:['A','A'],'other':['Q']},{r:['B']}),
                         user({r:['B','A']}),system,user({r:['B','A'],h:['2']}),user({})]),
             dict(turns=[user({t:['D']}),user({t:['E']}),user({r:['E'],t:['E'],h:['2']}),system]),
             dict(turns=[system,user({r:[]})])]
    latch=[{},{r:'A'},{r:'B',t:'A'},{r:'C',h:'2'},{h:'2'},{t:'D'},{t:'D'},{r:'E',h:'2'},{}]
    edit=[{r:'x'},{r:'C'},{r:'A'},{r:'B',h:'2'},{},{t:'D','other':'x'},{t:'E'},
          {r:'E',h:'2',t:'E'},{}]
    def run(items):
        return _evaluate(_dialogues(dialogs,'synthetic'),_seal(items))
    report=run({'latch':latch,'edit':edit,'same':latch})
    p=report['panels']
    need(report['users']==9 and report['dialogues']==3 and
         [p[k]['n'] for k in PANELS]==[6,2,5,3,6,9,3,4,2,3],'synthetic population')
    need([p[k]['arms']['latch']['exact'] for k in ('nonempty','all',*DOMAINS)]==[2,4,3,2,1] and
         [p[k]['arms']['edit']['exact'] for k in ('nonempty','all',*DOMAINS)]==[4,6,3,2,3],
         'complete and domain scores')
    delta=p['nonempty']['paired']['edit']
    need(delta['improved']==4 and delta['declined']==2 and delta['delta_count']==2 and
         delta['ci95_pp']==[33.333333,33.333333],'paired scores')
    need(p['all']['paired']['same']['ci95_pp']==[0.,0.] and
         p['nonempty']['arms']['latch']['wrong_value_fields']==2 and
         p['nonempty']['arms']['latch']['extra_fields']==1 and
         p['nonempty']['arms']['latch']['missing_fields']==1,'field disagreements')
    need(p['outside']['arms']['latch']['emitted']==p['outside']['arms']['edit']['emitted']==1,
         'outside scope')
    need(report['uids_sha256']==digest(''.join(digest(f'{COMMIT}/synthetic/{di}/{ti}'.encode())
         for di,ti in [(0,0),(0,2),(0,3),(0,5),(0,6),(1,0),(1,1),(1,2),(2,1)]).encode()),'UID')
    need(_intervals([(2,2),(4,-4)],1)==[[-100.,100.]] and _intervals([],1)==[None],'bootstrap')
    need(_reference(user({r:['dontcare','X','x']}))[r]=={'dontcare','X','x'} and
         _measure({r:{'X'}},{r:'x'})['wrong_value_fields']==1,'literal membership')
    blank=_evaluate(_dialogues([dict(turns=[user()])],'synthetic'),_seal({'latch':[{}],'x':[{}]}))
    need(blank['panels']['nonempty']['arms']['x']['accuracy_percent'] is None and
         blank['panels']['nonempty']['paired']['x']['ci95_pp'] is None,'empty denominator')
    fail(lambda:run({'edit':edit}))
    fail(lambda:run({'latch':latch[:-1]}))
    fail(lambda:run({'latch':latch+[{}]}))
    fail(lambda:run({'latch':latch,'edit':edit[:-1]}))
    fail(lambda:_seal({'latch':[None]}))
    fail(lambda:_seal({'latch':[{h:2}]}))
    fail(lambda:_reference(user({r:'X'})))
    fail(lambda:unique([('k',1),('k',2)]))
    fail(lambda:plan('train'))
    return dict(synthetic_users=report['users'],synthetic_dialogues=report['dialogues'],
                synthetic_nonempty=p['nonempty']['n'],passed=True,dialogue_files_read=0)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--specs',type=Path,help='directory containing README.md and schema.json only')
    args=cli.parse_args()
    result=self_test()
    result['inventory_files']={s:len(plan(s)) for s in ('dev','test')}
    if args.specs is not None:
        result['verified_docs']=verify_docs(args.specs)
    print(json.dumps(result,sort_keys=True))
