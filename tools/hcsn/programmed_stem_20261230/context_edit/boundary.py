"""Optional post-gate protection for reported, quoted and conjoined acts."""
from hashlib import sha256
from functools import lru_cache
from pathlib import Path
import sys, json, unicodedata
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_edit import gate as E
from context_edit.gate import F,C,G,need
from bilingual.lex import TOKEN,tokens


@lru_cache(maxsize=1)
def weights():
    w=json.loads((HERE/'BOUNDARY_WEIGHTS.json').read_bytes())
    need(w['schema']=='hepta.context.boundaries.v1' and w['parent']==E.verify())
    return w


def verify():
    raw=(HERE/'BOUNDARY_LOCK.json').read_bytes()
    for name,h in json.loads(raw)['sha256'].items():
        need(sha256((HERE/name).read_bytes()).hexdigest()==h)
    need(weights()['parent']==E.verify())
    return sha256(raw).hexdigest()


def inside_quotes(text,w):
    # Preserve offsets before tokenization discards punctuation.
    pairs=dict(w['quotes'])
    stack=[]
    out=set()
    i=0
    for match in TOKEN.finditer(text):
        for c in text[i:match.start()]:
            if stack and c==stack[-1]:
                stack.pop()
            elif c in pairs:
                stack.append(pairs[c])
        if stack:
            out.add(match.start())
        i=match.end()
    return {i for i,m in enumerate(TOKEN.finditer(text)) if m.start() in out}


def evidence(s):
    w=weights()
    text=unicodedata.normalize('NFKC',s.translate(F.assets()[0])).casefold()
    ts=TOKEN.findall(text)
    _,found=F.features(s)
    def role(groups):
        return set().union(*(found.get(g,()) for g in groups))
    def ends(group):
        units=[tokens(k) for k in w[group]]
        return {i for i in range(len(ts)) for x in units if i+1>=len(x)
                and ts[i-len(x)+1:i+1]==x}
    acts=role(w['act'])
    quoted=inside_quotes(text,w)
    public=acts-quoted
    obj=[role(g)-quoted for g in w['objects']]
    result={}
    if acts and not public:
        result['quoted']=min(acts)
    if public:
        first=min(public)
        for i in sorted(ends('report')-quoted):
            if i<first and any(0<i-j<=w['speaker_gap'] for j in ends('person')-quoted):
                result['report']=i
                break
    # One event on either side must have its own frame. A second noun alone
    # must not turn a single calendar update into two actions.
    for i in sorted(ends('join')-quoted):
        if public and min(public)<i<max(public):
            left={k for k,x in enumerate(obj) if x and min(x)<i}
            right={k for k,x in enumerate(obj) if x and max(x)>i}
            if left and right and left.isdisjoint(right):
                result['coordination']=i
                break
    return result


def predict(text):
    if type(text) is not str or len(text)>16384:
        raise ValueError('expected bounded string')
    s,x,op=E.frame(text)
    z=G.apply(x,E.bind(s,op,C.decide(x)))
    before=C.decide(z)
    marks=evidence(s) if before>=0 else {}
    after=before
    if marks:
        y=z.copy()
        i=min(marks.values())
        y[i]=np.maximum(y[i],weights()['inject'])
        after=C.decide(y)
        need(after==-1 and np.array_equal(z[:,:6],y[:,:6]))
    return before,after,marks


def classify(text):
    _,i,m=predict(text)
    return dict(index=i,reason=sorted(m),authority='DENY_ALL')
