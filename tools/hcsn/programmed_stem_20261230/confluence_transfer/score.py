"""Verify frozen streams before opening references. Publish only aggregate diagnostics."""
import re, sys
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import (E, N, PROTOCOL, VERSIONS, ARMS, PARENT, CHILD, EDITS, threads,
                      need, pack, parse, save, show, h, open_view)
from gateway import extract, rows
threads()
sys.path.insert(0,str(E/'frames_transfer'))
import numpy as np
import domain as d
import risk

# Upstream string evaluator searches for this marker and removes commas.
PATTERN = re.compile(r'#### (\-?[0-9\.\,]+)')
NUMBER = re.compile(r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)')
EPS = F(1,2048)

def label(text):
    if type(text) is not str:
        return None, None
    m = PATTERN.search(text)
    if not m:
        return None, None
    literal = m.group(1).replace(',','')
    # Do not turn a prefix of a fraction, exponent or trailing prose into a reference.
    if (not NUMBER.fullmatch(literal) or text[m.end():].strip() or
            text.count('####') != 1 or len(literal)>1024):
        return None, literal
    return F(literal), literal

def state(answer, target, string=False):
    if answer is None:
        return 0
    need(type(answer) is str and NUMBER.fullmatch(answer))
    actual = answer if string else F(answer)
    return 1 if target is not None and target == actual else -4

def stats(v):
    out = d.score(v)
    answered = out['right'] + out['wrong']
    out.update(answered=answered, coverage=str(F(answered,len(v))),
               accuracy=str(F(out['right'],len(v))),
               precision=str(F(out['right'],answered)) if answered else None)
    return out

def absolute(v):
    count = int(np.count_nonzero(v))
    n = len(v)
    passed = n>0 and int(v.sum())>0 and count*20>=3*n
    return dict(positive=bool(v.sum()>0), coverage_ge_15pct=count*20>=3*n and n>0, passed=passed)

def compare(a,b):
    # Same empirical records and uniform original probability mass.
    z = risk.describe(a,b)
    hist = risk.hist(b-a)
    m = risk.lower(hist, EPS)
    dual = max(sum(F(c,len(a))*min(v,u) for v,c in hist)-EPS*(u-hist[0][0]) for u,_ in hist)
    need(m == dual)
    preserve = not z['lost_correct'] and not z['new_wrong']
    z.update(transitions=d.flows(a,b), empirical_pointwise=preserve, tv_lower=str(m),
             tv_positive=m>0, strict_improvement=preserve and m>0,
             adversarial_new_mass_limit=str(m/(5+m)) if m>=0 else None)
    need(preserve == bool((a<=b).all()))
    return z

def locked(folder, digest):
    ticket, texts = open_view(folder)
    raw = (folder/'SEALED.json').read_bytes()
    need(h(raw) == digest, 'register prediction seal before judging')
    seal = parse(raw)
    need(seal['ticket'] == h(pack(ticket)) and seal['questions'] == h(pack(texts)))
    need(seal['lock'] == ticket['lock'] and seal['protocol'] == PROTOCOL and seal['n'] == N)
    payload = (folder/'events.json').read_bytes()
    need(h(payload) == seal['response'] and seal['primary_agreement'] is True)
    data = parse(payload)
    names = {v+'_'+a for v in VERSIONS for a in ARMS}
    need(set(seal['arms']) == set(data['streams']) == names)
    need(len(data['plans']) == N and h(pack(data['plans'])) == seal['plans'])
    for key,entry in data['streams'].items():
        info = seal['arms'][key]
        need(info['field'] == (PARENT if key.startswith('parent_') else CHILD))
        need(len(entry['events']) == len(entry['reasons']) == N)
        need(h(pack(entry['events'])) == info['stream'])
        need(h(pack(entry['reasons'])) == info['reject_stream'])
        need(dict(Counter(entry['reasons'])) == info['reasons'])
        need(all((r=='answered') == (a[0] is not None)
                 for a,r in zip(entry['events'],entry['reasons'],strict=True)))
    return ticket, texts, data, seal

def score_subset(events, targets, flags, subset):
    chosen = [i for i,flag in enumerate(flags) if subset == 'all' or flag == subset]
    if not chosen:
        return dict(n=0)
    streams = events['streams']
    def values(name, string=False):
        log = streams[name]['events']
        return np.array([state(log[i][0],targets[i][int(string)],string) for i in chosen], dtype='i1')
    vectors = {key:values(key) for key in streams}
    a,b = vectors['parent_main'],vectors['child_main']
    stat = {v:stats(vectors[v+'_main']) for v in VERSIONS}
    diagnostic = {k:stats(v) for k,v in vectors.items() if not k.endswith('_main')}
    primary = {v:absolute(vectors[v+'_main']) for v in VERSIONS}
    change = compare(a,b)
    benchmark = all(v['passed'] for v in primary.values())
    official = {key:stats(values(key,True)) for key in streams}
    formats = {key:int(np.sum(v!=values(key,True))) for key,v in vectors.items()}
    def flow(v,other):
        return d.flows(vectors[v+'_'+other],vectors[v+'_main'])
    by = {v:{other:flow(v,other) for other in ('single','revised')} for v in VERSIONS}
    p,q = [streams[v+'_main']['events'] for v in VERSIONS]
    seen = Counter()
    reached = Counter()
    touched, divergent, answers = [], [], []
    for i in chosen:
        effect = set(map(tuple,events['plans'][i][1])) & EDITS.keys()
        if effect:
            touched.append(i)
            seen.update(effect)
        if p[i][2] != q[i][2]:
            divergent.append(i)
            reached.update({(r,j) for left,right in zip(p[i][2],q[i][2])
                            for r,j,_ in [left] if left[:2]==right[:2] and left[2]!=right[2]})
        if p[i][0] != q[i][0]:
            answers.append(i)
    need(set(answers) <= set(divergent) <= set(touched))
    slots = [dict(row=r,col=j,planned=seen[r,j],action_changed=reached[r,j]) for r,j in EDITS]
    def summary(idx):
        return dict(n=len(idx), transitions=d.flows(
            np.array([state(p[i][0],targets[i][0]) for i in idx],dtype='i1'),
            np.array([state(q[i][0],targets[i][0]) for i in idx],dtype='i1')))
    return dict(n=len(chosen), metrics=stat, absolute=primary, paired=change,
                joint=benchmark and change['strict_improvement'],
                unreadable=sum(targets[i][0] is None for i in chosen),
                diagnostic=diagnostic, diagnostics_to_main=by, upstream_string=official,
                upstream_disagreements=formats,
                exposure=dict(slots=slots, planned=summary(touched), actions=summary(divergent),
                              outputs=summary(answers)),
                refusals={k:dict(Counter(v['reasons'][i] for i in chosen if v['reasons'][i]!='answered'))
                          for k,v in streams.items()})

def evaluate(raw, locked_input, prior):
    ticket, texts, events, seal = locked_input
    source = ticket['source']
    other, xs = extract(raw,source['revision'],source['expected'])
    need(other == ticket and xs == texts)
    flags = d.ag.split(prior,texts)
    # The numeric reference field is interpreted only after both main streams and diagnostics are fixed.
    targets = [label(x.get('answer')) for x in rows(raw)]
    groups = {s:score_subset(events,targets,flags,s) for s in ('all','far','near','exact')}
    whole = groups['all']
    need(whole['exposure']['planned']['n'] == seal['touched'])
    need(whole['exposure']['actions']['n'] == seal['changed_actions'])
    need(sum(groups[k]['n'] for k in ('far','near','exact')) == N)
    return dict(protocol=PROTOCOL, lock=ticket['lock'], raw=source, questions=ticket['questions'],
                seal=h(pack(seal)), controls=dict(n=len(prior),history=h(pack(prior)),split=h(pack(flags))),
                primary=dict(absolute=whole['absolute'],strict=whole['paired']['strict_improvement'],
                             combined=whole['joint']), panels=groups)

def judge(work, raw, folder, digest):
    ready = locked(folder, digest)
    _,_,views = d.inputs(work)
    prior = [x for name in d.NAMES for x in views[name]]
    need(len(prior)==4797)
    result = evaluate(raw.read_bytes(), ready, prior)
    save(folder/'RESULTS.json', result)
    return result

if __name__ == '__main__':
    _, work, raw, folder, digest = sys.argv
    show(judge(Path(work), Path(raw), Path(folder), digest))
