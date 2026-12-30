"""Strict multisets, matched candidates, forced false positives and register replay."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import gzip
import json
import re
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

from bilingual_slots import TASKS
from clock_spans.sensor import decode,greedy
from loop_field.bridge import as_spans
from loop_field.network import Network, pack, tags
from loop_field.project import bucket, Projection
from loop_action.model import candidates
from loop_action.fixtures import Case, all_cases

HERE = Path(__file__).resolve().parent
PINS = {'massive-view.gz':'2ebbcc0af2b044982df80487e07a7f3d2d0ae3b39803d296b4d50a39fc968071',
        'anno.gz':'48b669ca4046dd2d90169c87ab4e26f169d28869527cc32c2c726c80b9903af7'}
LOCK = 'b29413c8cc3920d825cf4ed6371d9fd5ba5252c83800a3b4d7543b2ea8e55edb'
GENERATED = '5fbf24eef985157c03868256c100a09e6b2acf08a40806a3a82f2b74ee67de9f'
TAG = re.compile(r'\[([a-zA-Z_0-9]+)\s*:\s*([^\[\]]*?)\s*\]')
ARMS = ('old','old_greedy','tie','grammar','full','greedy','local','flat','cold')


def require(ok,label):
    if not ok:
        raise ValueError(label)


def check():
    digest = lambda p:sha256(p.read_bytes()).hexdigest()
    require(digest(HERE/'LOCK.json') == LOCK and digest(HERE/'fixtures.py') == GENERATED,'lock')
    info = json.loads((HERE/'LOCK.json').read_bytes())
    for name,h in info['hashes'].items():
        require(digest(HERE/name)==h,name)
    for folder,field in [('loop_field','source_hashes'),('clock_spans','sources')]:
        root = HERE.parent/folder
        for name,h in json.loads((root/'LOCK.json').read_bytes())[field].items():
            if name.startswith('../calendar_eval/'):
                continue  # not used by this replay
            require(digest(root/name)==h,name)


def visible(x):
    return ''.join(x.split())


def annotated(text,annot):
    ref,clean,at = [],'',0
    source = [i for i,c in enumerate(text) if not c.isspace()]
    for m in TAG.finditer(annot):
        clean += visible(annot[at:m.start()])
        begin = len(clean)
        clean += visible(m[2])
        if m[1] in ('time','date'):
            ref.append((m[1],source[begin],source[len(clean)-1]+1))
        at = m.end()
    require(clean+visible(annot[at:])==visible(text),'unaligned markup')
    return tuple(ref)


def development(folder):
    data = []
    for f,h in PINS.items():
        src = gzip.decompress((folder/f).read_bytes())
        require(sha256(src).hexdigest()==h,'unexpected projection')
        data.append(json.loads(src))
    view,markup = data
    for loc in ('en-US','zh-CN'):
        records = dict(markup[loc])
        require(len(records)==len(markup[loc])==498,'annotation count')
        for key,text,task in view[loc]:
            if task in TASKS:
                yield Case('seen_'+loc[:2],loc[:2],task,text,annotated(text,records.pop(key)))
        require(not records,'unused labels')


def packed(text,labels):
    return Counter((f,len(visible(text[:a])),len(visible(text[:b]))) for f,a,b in labels)


def fields(case,pos,hits):
    rows = as_spans(case.text,pos,hits)
    for r in rows:
        require(r['value']==case.text[r['start']:r['end']],'offset drift')
    return packed(case.text,[(r['slot'],r['start'],r['end']) for r in rows])


def counts(g,y):
    return Counter(n=1,tagged=int(bool(g)),gold=g.total(),predicted=y.total(),hits=(g&y).total(),
                   exact=int(g==y),exact_tagged=int(bool(g) and g==y),
                   spurious_on_empty=int(not g and bool(y)))


def report(c):
    total = c['gold']+c['predicted']
    return dict(**c, f1=2*c['hits']/total if total else None)


def bound(g,h,pos,case):
    # Positive utility forces at least one selection in each overlap component.
    available = fields(case,pos,h)
    u = (g & available).total()
    empty_components, components,edge = 0,0,-1
    active = False
    for item in sorted(h):
        if item.left>=edge:
            empty_components += int(components>0 and not active)
            active = False
            components += 1
        active |= bool(g & fields(case,pos,[item]))
        edge = max(edge,item.right)
    empty_components += int(components>0 and not active)
    return Counter(gold=g.total(),edges=len(h),present=u,absent=g.total()-u,
                   forced_fp=empty_components,components=components,
                   exact_impossible=int(empty_components>0 or u<g.total()))


def ceiling(c):
    u = c['present']
    return dict(**c, f1_cap_positive=2*u/(c['gold']+u+c['forced_fp']) if c['gold'] else None,
                f1_cap_allow_deletion=2*u/(c['gold']+u) if c['gold'] else None)


class Engine:
    def __init__(self):
        self.net = {name:Network(name).block for name in ('loop','local','flat')}
        self.banks = {}
        self.steps = Counter()

    def score(self,rows,name):
        # Both main arms run the complete original 1024-address circuit.
        # Optional comparison arms project away addresses above the length bucket.
        estimator = self.net[name if name in ('local','flat') else 'loop']
        lengths, x = pack(rows)
        self.steps[name] += x.shape[0]*x.shape[2]
        if name in ('old','full','cold'):
            pulses,_,_ = estimator.run(lengths,x,recurrent=name!='cold')
        else:
            size = bucket(int(lengths.max()))
            key = name,size
            if key not in self.banks:
                self.banks[key] = Projection(estimator,size)
            pulses,_,_ = self.banks[key].run(lengths,x)
        ret = []
        for (n,h),ids in zip(rows,tags(pulses)):
            selected = [h[i] for i in ids]
            require(all(a.right<=b.left for a,b in zip(selected,selected[1:])),'overlap')
            ret.append(selected)
        return ret


def pair_test(pairs):
    totals = defaultdict(Counter)
    for (family,_),pair in pairs.items():
        require(len(pair)==2,'pair size')
        (c,x,y,a),(d,xx,yy,b) = pair
        require((c.task,len(c.text),x)==(d.task,len(d.text),xx),'not an equal table')
        require(len(c.reference)==1 and len(d.reference)==2 and
                c.reference[0][1]==d.reference[0][1] and
                c.reference[0][2]==d.reference[1][2],'non-contradictory pair')
        require(a['old']==b['old'],'non-deterministic baseline')
        if family=='hidden_policy':
            require(c.text==d.text and y==yy and a['full']==b['full'],'policy changed')
        totals[family].update(pairs=1,same_input=int(c.text==d.text),
                              same_old=int(x==xx),same_edited=int(y==yy),
                              same_untagged_edited=int([t[:3] for t in y]==[t[:3] for t in yy]),
                              distinct_decisions=int(a['full']!=b['full']))
    return totals


def run(folder):
    check()
    system = Engine()
    corpus = list(all_cases())+list(development(folder))
    # Group by length only, with no label-based grouping or filtering.
    corpus.sort(key=lambda c: len(c.text))
    pairs = defaultdict(list)
    all_stats = defaultdict(lambda:defaultdict(Counter))
    bounds = defaultdict(lambda:defaultdict(Counter))
    differences = defaultdict(Counter)
    for offset in range(0,len(corpus),12):
        chunk = corpus[offset:offset+12]
        arms = {}
        for arm,stage in [('old','prior'),('tie','tie'),('grammar','grammar'),('full','full')]:
            arms[arm] = [candidates(c.task,c.text,stage) for c in chunk]
        choices = {}
        for name in ('old','tie','grammar','full','local','flat','cold'):
            table = arms[name] if name in arms else arms['full']
            choices[name] = system.score([(n,h) for n,h,pos in table],name)
        for j,case in enumerate(chunk):
            ref = packed(case.text,case.reference)
            n,h,pos = arms['full'][j]
            prior = arms['old'][j][1]
            selected = {a:outputs[j] for a,outputs in choices.items()}
            for arm in arms:
                require(selected[arm] == decode(n,arms[arm][j][1]),'neural reproduction')
            require(selected['cold']==[],'memory cut')
            selected['greedy'] = greedy(n,h)
            selected['old_greedy'] = greedy(n,prior)
            pred = {a:fields(case,pos,hits) for a,hits in selected.items()}
            if case.pair:
                # True original coordinates for the indistinguishability construction.
                def signature(z):
                    return tuple((t.left,t.right,t.slot,t.weight,t.row) for t in z)
                answers = {a:tuple((t.left,t.right,t.slot) for t in hits) for a,hits in selected.items()}
                pairs[case.family,case.pair].append((case,signature(prior),signature(h),answers))
            groups = [case.family]
            if case.family in ('context_pairs','month_position','same_day','mixed','long','outside'):
                groups.extend(['generated','generated_'+case.lang])
            if case.family=='long':
                groups.append('length_'+str(len(case.text)))
            for g in groups:
                for a in ARMS:
                    all_stats[g][a].update(counts(ref,pred[a]))
                for a in ('old','full'):
                    bounds[g][a].update(bound(ref,arms[a][j][1],pos,case))
                old,new = pred['old'],pred['full']
                differences[g].update(changed=int(old!=new),
                    gained=int(old!=ref and new==ref),lost=int(old==ref and new!=ref),
                    old_hit_lost=((old&ref)-(new&ref)).total(),
                    new_hit_gained=((new&ref)-(old&ref)).total())
    for g in bounds:
        for a,c in bounds[g].items():
            r = all_stats[g][a]
            require(r['hits']<=c['present'] and r['predicted']-r['hits']>=c['forced_fp']
                    and r['exact']<=r['n']-c['exact_impossible'],'wrong bound')
    return dict(scope='known en-US and zh-CN test and constructed semantic contracts',
                pins=PINS,lock=LOCK,request_generator=GENERATED,
                corpus_size=len(corpus),steps_including_padding=system.steps,
                scores={g:{a:report(c) for a,c in z.items()} for g,z in all_stats.items()},
                limits={g:{a:ceiling(c) for a,c in z.items()} for g,z in bounds.items()},
                full_vs_prior=differences,collisions=pair_test(pairs))


if __name__=='__main__':
    obj = run(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'))
    print(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False))
