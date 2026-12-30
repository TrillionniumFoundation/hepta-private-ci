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
from context_edit import guarded as E
from action_stream.stream import predict_twice
from scope_edit import evaluate as S
from bilingual.lex import LABELS, tokens
from bilingual.evaluate import load as read_old


from context_edit.audit import compact, panels, aligned, metrics, parent_scores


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
    prior=json.loads((HERE/'RESULTS.json').read_bytes())
    for name,r in reports.items():
        for current,old in [('field','field'),('child_v1','child'),('compact','compact'),('twice_explicit','twice_explicit')]:
            E.need(r['metrics'][current] == prior['panels'][name]['metrics'][old])
    paired = aligned(aligned_rows)
    E.need(E.verify()==lock)
    return dict(lock=lock, labels=list(LABELS),panels=reports, aligned=paired,
                authority='DENY_ALL', executed=False, stream_cross_checked=18808)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
