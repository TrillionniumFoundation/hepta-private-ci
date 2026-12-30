"""Replay already-scored public test panels and synthetic controls. No operational authority."""
from collections import Counter
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
tempfile.tempdir = str(HERE)
from context_edit import context as E
from action_stream.stream import predict_twice
from scope_edit import evaluate as S
from bilingual.lex import LABELS, tokens
from bilingual.evaluate import load as read_old


def panels(folder):
    old = read_old(folder/'massive-view.gz')
    for loc in ('en-US', 'zh-CN'):
        yield loc, old[loc], None
    raw = (folder/'zh-TW-test.gz').read_bytes()
    E.need(sha256(raw).hexdigest() == '2fd0415486d29eaad67a41efce6b6cb9228f70710381995a60f7dd2ba2d729dd')
    tw = json.loads(gzip.decompress(raw))
    yield 'zh-TW', [(i, text, label) for i,text,label,_ in tw], None
    for name, rows, obj in [('clinc', S.source(folder,'test'), S.OBJECT),
                            ('mtop', next(S.read(folder/'mtop.zip'))[2], S.MTOBJECT)]:
        yield name, [(i,s,t) for i,(s,t) in enumerate(rows)], obj


def compact():
    doc = json.loads((ENGINE/'veto_repair/EDITS.json').read_bytes())
    p = S.load()
    child = deepcopy(p)
    spec = doc['variants']['twice']
    for k, v in spec['write'].items():
        old = p['lex']['en'].get(k, [0]*7)
        child['lex']['en'][k] = [max(i,j) for i,j in zip(old,v,strict=True)]
    E.need(S.digest(p) == doc['parent'] and S.digest(child) == spec['program'])
    return p, child, spec['write']


def parent_scores(text, parents):
    p,child,patch = parents
    route, _ = S.route(text,p)
    if route == -1 or not S.active(patch,text) or not S.policies(tokens(text),patch)['explicit']:
        return route, route
    edited, _ = S.route(text,child)
    E.need(edited == -1)
    return route, edited


def metrics(y, codes, ref, classes, tags):
    cm = np.zeros((len(classes)+1, len(classes)+1),np.int32)
    np.add.at(cm, (y,codes),1)
    correct = codes==y
    prior = ref==y
    gains = correct & ~prior
    losses = ~correct & prior
    valid = y>=0
    false = (~valid) & (codes>=0)
    tally = lambda mask: [int(np.sum(mask & (y==j))) for j in [*range(len(classes)),-1]]
    return dict(right=np.diag(cm).tolist(), gain=tally(gains), loss=tally(losses),
                known_correct=int(np.sum(valid & correct)), known_wrong=int(np.sum(valid & ~correct & (codes>=0))),
                missed=int(np.sum(valid & (codes<0))), external_accepted=int(false.sum()),
                new_false=int((false & (ref<0)).sum()), fixed_false=int(((~valid) & (ref>=0) & (codes<0)).sum()),
                changed=int((codes!=ref).sum()), decisions=sha256(codes.astype('i1').tobytes()).hexdigest())


def score(name, rows, obj, parents):
    if obj is None:
        classes = list(LABELS)
        obj = {k:i for i,k in enumerate(LABELS)}
        factor = 1
    else:
        classes = ['alarm','calendar_or_reminder','weather']
        factor = 3
    tags = [tag for _,_,tag in rows]
    y = np.array([obj.get(t,-1) for t in tags])
    predictions = []
    counts = Counter()
    for _,text,_ in rows:
        p, scope = parent_scores(text,parents)
        row, marks = E.evaluate(text)
        E.need(predict_twice(text)==row['field'])
        predictions.append([p,scope,*[row[k] for k in E.ARMS]])
        counts.update(marks)
    order = ['compact','twice_explicit',*E.ARMS]
    view = dict(zip(order,np.array(predictions,dtype='i1').T//factor, strict=True))
    ref, new = view['field'], view['child']
    summary = {k:metrics(y,codes,ref,classes,tags) for k,codes in view.items()}
    def changes(base):
        m = metrics(y,new,base,classes,tags)
        return {k:m[k] for k in ('gain','loss','changed','new_false','fixed_false')}
    def fp(codes):
        return dict(sorted(Counter(tags[i] for i in np.flatnonzero((y<0)&(codes>=0))).items()))
    def cm(codes):
        mat = np.zeros((len(classes)+1,len(classes)+1),np.int32)
        np.add.at(mat,(y,codes),1)
        return mat.tolist()
    data = dict(n=len(y),labels=classes+['reject'], support=[int((y==i).sum()) for i in [*range(len(classes)),-1]],
                marks=dict(counts), metrics=summary, field_cm=cm(ref), child_cm=cm(new),
                field_false_tags=fp(ref), child_false_tags=fp(new),
                child_vs_compact=changes(view['compact']), child_vs_twice_explicit=changes(view['twice_explicit']))
    paired = {str(id_):(int(a),int(b),int(c)) for (id_,_,_),a,b,c in zip(rows,y,ref,new,strict=True)}
    E.need(len(paired)==len(rows))
    return data, paired


def aligned(all_rows):
    order = ['en-US','zh-CN','zh-TW']
    keep = set.intersection(*(set(all_rows[k]) for k in order))
    joint = [tuple(all_rows[k][i] for k in order) for i in sorted(keep)]
    E.need(len(joint)==2974 and all(len({r[0] for r in row})==1 for row in joint))
    y = np.array([row[0][0] for row in joint])
    errors = np.array([[b!=a for a,b,c in row] for row in joint])
    errors_new = np.array([[c!=a for a,b,c in row] for row in joint])
    tally=lambda mask: [int(np.sum(mask & (y==k))) for k in [*range(7),-1]]
    return dict(n=len(joint), common_error=tally(errors.all(1)),
                common_error_child=tally(errors_new.all(1)),
                all_right=tally(~errors.any(1)), all_right_child=tally(~errors_new.any(1)),
                repaired_in_all=tally(errors.all(1) & ~errors_new.any(1)),
                harmed_in_any=tally((~errors & errors_new).any(1)))

def run(folder):
    lock = E.verify()
    parents = compact()
    reports, aligned_rows = {}, {}
    for name, rows, scope in panels(folder):
        E.need(len(rows)=={'clinc':5500,'mtop':4386}.get(name,2974))
        reports[name], paired = score(name,rows,scope,parents)
        if scope is None:
            aligned_rows[name] = paired
    paired = aligned(aligned_rows)
    E.need(E.verify()==lock)
    return dict(lock=lock, labels=list(LABELS),panels=reports, aligned=paired,
                authority='DENY_ALL', executed=False, stream_cross_checked=18808)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
