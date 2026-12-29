"""No upstream scorer calls. All original texts and labels stay on the local host."""
import argparse
from collections import Counter,defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import numpy as np
if __package__:
    from .focus import focus
    from .stress import generate
else:
    from focus import focus
    from stress import generate


PINS = dict(requests='af682e3856dc182f8b9c4858536ae30bfd0824f7ada7fe082a5ff9f00d74de5b',
            source='90710afc881a5318b0dbc55f57a1a1fbb07248cbbd43307932bdff60dd82db98',
            gold='08d08bc7b0ac1d206bbf9914ea34c24d3a586a0713b06f535ebd108e4b8d51c1')
SIZES = ('0.1B','0.5B','1B')
PHASES = ('normalized','locations','ordered_hits','timed_set','sums','signal')


def require(check,msg):
    if not check:
        raise ValueError(msg)


def take(root,name):
    data = (root/(name+'.json')).read_bytes()
    require(sha256(data).hexdigest()==PINS[name],name+' identity')
    return json.loads(data)


def tokens(text):
    return tuple(re.findall('[a-z0-9]+',text.casefold()))


class Phrases:
    def __init__(self,vocab,matrix):
        self.lookup = {tuple(t.split()):i for i,t in enumerate(vocab)}
        self.maxlen = max(map(len,self.lookup))
        self.matrix = matrix

    def locate(self,words):
        found = []
        for left in range(len(words)):
            for stop in range(left+1,min(left+self.maxlen,len(words))+1):
                phrase = self.lookup.get(words[left:stop])
                if phrase is not None:
                    found.append((left,stop,phrase))
        return found

    def encode(self,texts,reduce=False,retain=False):
        sig = defaultdict(list)
        tags = defaultdict(list)
        raw = np.zeros((len(texts),4,4),np.float32)
        for i,text in enumerate(texts):
            words = tokens(text)
            hits = self.locate(words)
            if reduce:
                hits = longest(hits)
            ordered = tuple((k,3*left//len(words)) for left,stop,k in hits)
            selected = tuple(sorted(set(ordered)))
            for k,b in selected:
                raw[i,b] += self.matrix[k]
            if retain:
                positions = [(l1,r1,l2,r2) for j,(l1,r1,_) in enumerate(hits)
                             for l2,r2,_ in hits[j+1:] if l2<r1]
                vals = np.array([self.matrix[k] for k,b in selected]+[np.zeros(4)])
                positive = (vals>0).any(axis=0)
                negative = (vals<0).any(axis=0)
                flags = dict(unmatched=not hits, overlapping=bool(positions),
                    nested=any(a==c or d<=b for a,b,c,d in positions),
                    crossing=any(a<c<b<d for a,b,c,d in positions),
                    same_bin_repeated=len(ordered)>len(selected),
                    cross_bin_repeated=len({k for k,b in selected})<len(selected),
                    conflicting_sign=bool((positive & negative).any()),
                    multiple_positive=bool(positive.sum()>1),clipped=bool((abs(raw[i])>1).any()))
                for name,cond in flags.items():
                    tags[name].append(cond)
                sig['normalized'].append(words)
                sig['locations'].append((len(words),tuple(hits)))
                sig['ordered_hits'].append(ordered)
                sig['timed_set'].append(selected)
                sig['untimed_set'].append(tuple(sorted(set(k for k,b in selected))))
                sig['sums'].append(raw[i].tobytes())
                sig['signal'].append(np.clip(raw[i],-1,1).tobytes())
        return raw,sig,{k:np.array(v) for k,v in tags.items()}


def longest(hits):
    """Auxiliary ablation. Keep the longest phrase at the next available start."""
    out = []
    stop = 0
    for l,r,k in sorted(hits,key=lambda x:(x[0],-x[1])):
        if l>=stop:
            out.append((l,r,k))
            stop = r
    return out


@lru_cache(maxsize=32)
def update(dt,level):
    drive = .4*level
    if not level:
        dt = .05+.95/(1+math.exp(4)*(1-dt)/(dt-.05))
    z = .825-drive
    h = math.exp(-z)
    call = ((1-h)**2*(469/2474*(2+h)+2944/11133*(3+2*h+h*h))+
            640/3711*(z*h**4-(1-h)))
    put = (1+3*z)*h**3
    hit = (.625+.5*z)*h*h
    rate = .5+hit
    db,da = math.exp(-.75*dt),math.exp(-rate*dt)
    cross = .1875*hit*(db-da)/(rate-.75)
    ready = .5/rate
    boundary = (3*max(0,min(call,1))+9*put+4*ready*hit)/16
    return db,da,cross,boundary,ready


@lru_cache(maxsize=1024)
def response(trace):
    value = 0.
    for dt,mass in ((.91,.36),(.135,.64)):
        for sign in (1,-1):
            b = a = .5
            for x in trace:
                db,da,cross,u,v = update(dt,x*sign)
                b,a = u+db*(b-u)+cross*(a-v),v+da*(a-v)
            value += sign*mass*3*b/.7285917876150405
    return value


def clock(raw):
    y = np.clip(raw,-1,1)
    return np.array([[response(tuple(c.tolist())) for c in t.T] for t in y])


def decision(v,floor=.143,gap=.032):
    sorted_v = np.sort(v,axis=1)
    high = sorted_v[:,-1]
    margin = high-sorted_v[:,-2]
    return np.where((high>=floor)&(margin>=gap)&(margin>0)&(high>0),1+v.argmax(axis=1),0)


def metrics(y,a):
    matrix = np.bincount(5*y+a,minlength=25).reshape(5,5)
    tot = len(y)
    n = matrix.sum(axis=1)
    recalls = np.divide(matrix.diagonal(),n,out=np.zeros(5),where=n>0)
    return dict(total=tot,hits=int((y==a).sum()),wrong=int((y!=a).sum()),
            false_accept=int(((y==0)&(a!=0)).sum()),
            false_reject=int(((y!=0)&(a==0)).sum()),
            other_class=int(((y!=0)&(a!=0)&(a!=y)).sum()),
            macro_recall=float(np.mean(recalls)) if (n>0).all() else None,confusion=matrix.tolist())


def compare(y,a,b):
    lost = (a==y)&(b!=y)
    gained = (a!=y)&(b==y)
    support_cost = int(np.sum((b!=y)&(y!=0)))-int(np.sum((a!=y)&(y!=0)))
    reject_cost = int(np.sum((b!=0)&(y==0)))-int(np.sum((a!=0)&(y==0)))
    return dict(changed=int(np.sum(a!=b)),regressions=int(lost.sum()),recoveries=int(gained.sum()),
                delta_supported_errors=support_cost,delta_false_accepts=reject_cost,
                metrics=metrics(y,b))


def ceiling(keys,y,a):
    groups = defaultdict(list)
    for i,k in enumerate(keys):
        groups[k].append(i)
    bad = np.zeros(len(y),bool)
    counts = np.array([np.bincount(y[ids],minlength=5) for ids in groups.values()])
    for ids,labels in zip(groups.values(),counts,strict=True):
        if np.count_nonzero(labels)>1:
            bad[ids] = True
    lower = len(y)-int(counts.max(axis=1).sum())
    n = counts.sum(axis=0)
    macro = math.fsum((counts/n).max(axis=1))/5 if (n>0).all() else None
    return dict(keys=len(keys),patterns=len(groups),mixed_groups=int(((counts>0).sum(1)>1).sum()),
        mixed_rows=int(bad.sum()),actual_errors_in_mixed=int(((a!=y)&bad).sum()),
        forced_errors=lower,optimistic_accuracy=(len(y)-lower)/len(y),
        optimistic_macro_recall=macro),bad


def attribution(y,a,raw,signals,signatures,flags):
    wrong = y!=a
    no_hits = flags['unmatched']
    labels = {}
    baselines = {}
    accounted = no_hits.copy()
    labels['unmatched'] = int((no_hits&wrong).sum())
    last_floor = 0
    for item in PHASES+('untimed_set',):
        summary,mixed = ceiling(signatures[item],y,a)
        if item in PHASES:
            require(summary['forced_errors']>=last_floor, 'nonnested lower bounds')
            labels[item] = int((wrong & mixed & ~accounted).sum())
            summary['additional_forced_errors'] = summary['forced_errors']-last_floor
            last_floor = summary['forced_errors']
            accounted |= mixed
        baselines[item] = summary
    labels['hit_and_not_mixed'] = int((wrong&~accounted).sum())
    require(sum(labels.values())==int(wrong.sum()),'error partition')
    by_flag = {}
    for k,v in flags.items():
        by_flag[k] = dict(n=int(v.sum()),errors=int((v&wrong).sum()),
            accepted_unsupported=int((v&wrong&(y==0)).sum()),
            rejected_known=int((v&wrong&(a==0)).sum()),
            wrong_supported=int((v&wrong&(a!=0)&(y!=0)).sum()))
    terms = raw.sum(axis=1)
    lexical = decision(terms,1.,.5)
    strict = (lexical==y)&(y!=0)
    no_competition = (y!=0)&(terms[np.arange(len(y)),np.maximum(0,y-1)]>=1)
    matched = ~no_hits
    qualifiers = dict(hit_with_any_evidence=matched & (y!=0),
        hit_with_positive_target=matched & no_competition,
        lexical_margin_correct=matched & strict,
        accepted_unsupported_with_positive_lexical_signal=matched & (y==0)&(lexical!=0))
    proof = {k:dict(n=int(v.sum()),errors=int((v&wrong).sum()),
             errors_without_mixed_signal=int((v&wrong&~accounted).sum()))
             for k,v in qualifiers.items()}
    top,second = np.sort(signals,axis=1)[:,[-1,-2]].T
    miss = (y!=0)&(a==0)
    low,small = top<.143,(top-second)<.032
    cuts = dict(no_match=int((miss&no_hits).sum()),both=int((miss&matched&low&small).sum()),
            low=int((miss&matched&low&~small).sum()),gap=int((miss&matched&~low&small).sum()))
    require(sum(cuts.values())==int(miss.sum()),'rejection accounting')
    return dict(patterns=baselines,first_collision_for_errors=labels,
        flags=by_flag,positive=proof,known_rejection_reason=cuts,
        final_excess_over_forced=int(wrong.sum())-last_floor,
        no_match_errors=int((no_hits&wrong).sum()),n_match_zero_signal=int(
            ((raw==0).all(axis=(1,2))&matched).sum()))


def reformulate(texts,table):
    changed = [focus(t) for t in texts]
    revised = [s for s,_ in changed]
    data,_,_ = table.encode(revised)
    return decision(clock(data)),Counter(name for _,name in changed)


def suite(table,originals):
    examples = list(generate())
    grouped = defaultdict(list)
    known = {tokens(s) for s in originals}
    for group,template,txt,answer in examples:
        grouped[group].append((txt,answer))
    report = {}
    for group,items in grouped.items():
        texts,answers = zip(*items)
        y = np.array(answers)
        raw,_,_ = table.encode(texts)
        base = decision(clock(raw))
        revised,names = reformulate(texts,table)
        report[group] = dict(rules=dict(names),base=metrics(y,base),updated=compare(y,base,revised),
            token_matches_against_history=sum(tokens(t) in known for t in texts),
            distinct_normalized=len(set(map(tokens,texts))))
    return report


def run(prepared,replay):
    with np.load(replay/'lexicon.npz',allow_pickle=False) as z:
        stamped = z['edits'].sum(axis=0)
        require(sha256(stamped.tobytes()).hexdigest()==
            'b755248cbefc4e8481c27b4962bcb06585f1c10919b999ef94cc16cee498e88e','vocabulary field')
        table = Phrases(z['vocab'].tolist(),stamped)
    texts = take(prepared,'requests')
    raw,sig,flags = table.encode(texts,retain=True)
    signal = clock(raw)
    base = decision(signal)
    trimmed = decision(clock(table.encode(texts,reduce=True)[0]))
    focused,hits = reformulate(texts,table)
    references,archived_scores = {},{}
    for size in SIZES:
        with np.load(replay/(size+'.npz'),allow_pickle=False) as z:
            v = z['scores'][z['indices'][-1]]
            expected = z['predictions'][-1]
            archived_scores[size] = v
            require(np.array_equal(base,expected) and np.array_equal(base,decision(v)),
                    'archived model mismatch')
            references[size] = dict(samples=len(base),flips=int((base!=expected).sum()),
                score_difference=float(abs(v-signal).max()),decision_sha256=sha256(expected.tobytes()).hexdigest())
    y = np.array(take(prepared,'gold'),int)
    require(len(y)==len(base)==5500 and np.bincount(y).tolist()==[3700,450,450,450,450],'targets')
    blocks = np.array(take(prepared,'source'))
    require(Counter(blocks)==dict(known=1800,other=2700,oos=1000)
            and np.array_equal(blocks=='known',y!=0),'source blocks')
    by_source = {}
    for block in ('known','other','oos'):
        ids = blocks==block
        by_source[block] = dict(original=metrics(y[ids],base[ids]),
            focus=compare(y[ids],base[ids],focused[ids]),
            unmatched=int((ids&flags['unmatched']).sum()))
    simple = raw.sum(axis=1)
    variants = dict(longest=trimmed,weak_sum=decision(simple,.5,.5),sum=decision(simple,1.,.5),
        positive_no_floor=decision(signal,0.,.032),unique_no_gap=decision(signal,.143,0.),
        positive_unique=decision(signal,0.,0.))
    changes = {name:compare(y,base,z) for name,z in variants.items()}
    dense_sensitivity = {}
    for size,score in archived_scores.items():
        tests = {'positive_no_floor':decision(score,0.,.032),
                 'unique_no_gap':decision(score,.143,0.),
                 'positive_unique':decision(score,0.,0.)}
        dense_sensitivity[size] = {}
        for name,pred in tests.items():
            dense_sensitivity[size][name] = dict(
                mismatch_with_compact=int((pred!=variants[name]).sum()),
                accepted_without_hit=int(((pred>0)&flags['unmatched']).sum()),
                **compare(y,base,pred))
    touched = np.array([focus(s)[1]!='unchanged' for s in texts])
    post = table.encode([focus(s)[0] for s in texts],retain=True)[2]
    changed_focus = dict(class_counts=np.bincount(y[touched],minlength=5).tolist(),
        no_hit_before=int((touched&flags['unmatched']).sum()),
        no_hit_after=int((touched&post['unmatched']).sum()),
        lost_and_empty=int((touched&post['unmatched']&(base==y)&(focused!=y)).sum()))
    return dict(original=metrics(y,base),references=references,by_source=by_source,
        attribution=attribution(y,base,raw,signal,sig,flags),diagnostics=changes,
        dense_sensitivity=dense_sensitivity,
        focus=dict(rules=dict(hits),subset=changed_focus,**compare(y,base,focused)),
        stress=suite(table,texts),
        original_sha256=PINS,freeze='97ff335e26b1cb5aa9adbbe57e88fa2e1aa28a06')


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('prepared',type=Path)
    ap.add_argument('replay',type=Path)
    args = ap.parse_args()
    print(json.dumps(run(args.prepared,args.replay),indent=2,sort_keys=True,allow_nan=False))
