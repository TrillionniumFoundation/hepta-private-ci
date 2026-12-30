"""Frozen gate, independent parent and transport replay on the same rows."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_edit import audit as A
from context_edit import checks
from context_edit import gate as E
from context_edit.gate import F, C, G, need
from bilingual.lex import LABELS, tokens
from scope_edit import evaluate as S


def transfer(text, op, parents):
    p, child, patch = parents
    pick = (S.active(patch,text) and S.policies(tokens(text),patch)['explicit'])
    selected = child if pick else p
    before,x = S.route(text,selected)
    anchor = E.bind(text,op,before)
    if not anchor:
        return before,before
    edited = G.apply(x,anchor)
    answer = S.choose(edited,S.ExactStream().feed_scores(edited).scores(),selected)
    return before,answer


def routed(text,parents):
    s,x,op = E.frame(text)
    old = C.decide(x)
    target = E.bind(s,op,old)
    field = E.classify(text,'field')['index']
    guard = E.classify(text,'guard')['index']
    selected = C.decide(G.apply(x,target)) if target else old
    request = selected if target and target[0]=='request' else old
    old_t, projected = transfer(s,op,parents)
    return [field,guard,old,request,selected,old_t,projected]


def replay(site,rows,obj,parents,reference):
    labels = list(LABELS) if obj is None else ['alarm','calendar_or_reminder','weather']
    classes = obj or {s:i for i,s in enumerate(labels)}
    tags = [t for _,_,t in rows]
    y = np.array([classes.get(t,-1) for t in tags])
    matrix = np.array([routed(s,parents) for _,s,_ in rows],dtype='i1').T
    if obj is not None:
        matrix = matrix//3
    arms = ['field','guard','spelling','requests_only','child','compact_normalized','compact_projected']
    pred = dict(zip(arms,matrix,strict=True))
    metrics = {k:A.metrics(y,v,pred['field'],labels,tags) for k,v in pred.items()}
    need(metrics['field']==reference['metrics']['field'] and metrics['guard']==reference['metrics']['child'])
    metrics['projection_vs_normalized'] = A.metrics(y,pred['compact_projected'],pred['compact_normalized'],labels,tags)
    metrics['child_vs_guard'] = A.metrics(y,pred['child'],pred['guard'],labels,tags)
    codes=pred['child']
    result=dict(n=len(rows),labels=labels+['reject'],support=reference['support'],
                child_false_tags=dict(A.Counter(t for t,a,b in zip(tags,y,codes) if a<0 and b>=0)),metrics=metrics)
    joint = {str(k):(int(a),int(b),int(c)) for (k,_,_),a,b,c in zip(rows,y,pred['field'],codes,strict=True)}
    return result,joint


def run(folder):
    pin=E.verify()
    source=json.loads((HERE/'GUARD_RESULTS.json').read_bytes())
    parents=A.compact()
    panels={}
    sets={}
    for site,rows,scope in A.panels(folder):
        panels[site],paired=replay(site,rows,scope,parents,source['panels'][site])
        if scope is None:
            sets[site]=paired
    original=A.aligned(sets)
    cases = checks.CASES + [('definition','提醒的定義是什麼',-1)]
    restored = 0
    for _,text,target in cases:
        a = E.classify(text,'field')
        b = E.classify(text,'child')
        need(a==E.classify(text,'field') and b['authority']=='DENY_ALL')
        restored += int(b['index']==target)
    need(E.verify()==pin)
    return dict(lock=pin,panels=panels,aligned=original,synthetic_n=len(cases),
                synthetic_correct=restored,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
