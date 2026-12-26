"""Fit frozen controls on default demonstrations only. No workflow imports here."""
import hashlib
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from ...data import require
from ..parallel import model, schema
from ..parallel.fit import emit
from ..telecom import corpus
from .state import MISSING,Panel

HERE = Path(__file__).resolve().parent


def forest(x,y,seed):
    return ExtraTreesClassifier(n_estimators=128,max_features=.5,min_samples_leaf=2,
                                random_state=seed,n_jobs=1).fit(x,y)


def fitted(panel):
    require(np.all(panel.teacher>=0),"source only")
    known = panel.y>=0
    detail = panel.y==panel.detail
    fits = {}
    for name,x in panel.x.items():
        fits[name] = (forest(x[known],panel.y[known],24122980),
                      forest(x[detail],panel.pointer[detail],24122981))
        if name in ("history","full"):
            design = np.c_[x.astype(float),np.ones(len(x))]
            fits[name+"_ridge"] = model.ridge(design[known],panel.y[known],len(panel.schema.names)+1)
    joint = panel.y*(MISSING+1)+np.where(detail,panel.pointer,0)
    fits["joint"] = forest(panel.x["full"][known],joint[known],24122980)
    return fits


def decode_position(values,possible,default):
    score = np.where(possible,values,-1.)
    return np.where(score.max(1)>0,score.argmax(1),default)


def predict(fits,panel):
    """Reference scores and availability are evaluated for all rows, before judging."""
    out = {}
    for name,net in fits.items():
        if name=="joint":
            p = net.predict_proba(panel.x["full"])
            actions = np.zeros((len(p),len(panel.schema.names)+1))
            positions = np.zeros((len(p),MISSING))
            for j,c in enumerate(net.classes_):
                a,b = divmod(int(c),MISSING+1)
                actions[:,a] += p[:,j]
                if a==panel.detail and b<MISSING:
                    positions[:,b] += p[:,j]
            require(np.allclose(actions.sum(1),1.),"joint marginal")
            chosen = actions.argmax(1)
        elif name.endswith("_ridge"):
            x = panel.x[name[:-6]]
            chosen = (np.c_[x.astype(float),np.ones(len(x))]@net).argmax(1)
            out[name] = chosen,panel.default
            continue
        else:
            actions,head = net
            x = panel.x[name]
            chosen = actions.predict(x)
            positions = np.zeros((len(x),MISSING))
            p = head.predict_proba(x)
            for j,b in enumerate(head.classes_):
                if b<MISSING:
                    positions[:,b] = p[:,j]
        out[name] = chosen,decode_position(positions,panel.possible,panel.default)
    out["first_unread"] = out["full"][0],panel.default
    return out


def hits(panel,decisions):
    method,guess = decisions
    ok = method==panel.y
    ref = (guess==panel.pointer)&(panel.pointer<MISSING)
    return ok,ok&((panel.y!=panel.detail)|ref),ref


def first_errors(panel,prediction):
    method,pointer,_ = hits(panel,prediction)
    wrong = np.flatnonzero(~method)
    _,entries = np.unique(panel.trial[wrong],return_index=True)
    idx = wrong[entries]
    after = idx[idx>0]
    after = after[panel.trial[after]==panel.trial[after-1]]
    return dict(failed=len(idx),first_error_by_step=np.bincount(
                np.minimum(panel.ordinal[idx],7),minlength=8).tolist(),
                after_lookup=int(np.isin(panel.y[after-1],[panel.phone,panel.detail]).sum()),
                unwanted_detail=int(((prediction[0][idx]==panel.detail)&(panel.y[idx]==0)).sum()),
                stop_before_detail=int(((prediction[0][idx]==0)&(panel.y[idx]==panel.detail)).sum()),
                after_user=int((~panel.after_tool[idx]).sum()),
                after_tool=int(panel.after_tool[idx].sum()),
                additional_failures_from_pointer=int(len(np.unique(panel.trial[~pointer]))-len(idx)))


def model_stamp(fits):
    h = hashlib.sha256()
    size = trees = nodes = 0
    for name,obj in fits.items():
        for estimators in (obj if isinstance(obj,tuple) else (obj,)):
            if isinstance(estimators,np.ndarray):
                h.update(estimators.tobytes())
                size += estimators.nbytes
                continue
            h.update(estimators.classes_.tobytes())
            for t in estimators.estimators_:
                tree = t.tree_
                nodes += tree.node_count
                trees += 1
                # Hash fields separately to avoid padding in C structures.
                for a in (tree.children_left,tree.children_right,tree.feature,
                          tree.threshold,tree.value,tree.missing_go_to_left):
                    size += a.nbytes
                    h.update(np.ascontiguousarray(a).tobytes())
    return dict(digest=h.hexdigest(),trees=trees,nodes=nodes,selected_array_bytes=size)


def prepare(repo):
    start = clock()
    definitions,_ = schema.official(repo)
    examples,_,roster = corpus.stage(repo,"fit")
    mapping = corpus.first_map(examples)
    panel = Panel(examples,mapping,definitions)
    del examples
    calibration,_,_ = corpus.stage(repo,"calibrate",roster)
    audit = Panel(calibration,mapping,definitions)
    del calibration
    elapsed = dict(input_ns=clock()-start)
    start = clock()
    fits = fitted(panel)
    elapsed["fit_ns"] = clock()-start
    start = clock()
    predictions = predict(fits,audit)
    calibration_summary = {}
    for k,v in predictions.items():
        method,both,_ = hits(audit,v)
        calibration_summary[k] = dict(method_hits=int(method.sum()),reference_hits=int(both.sum()),
                                      **first_errors(audit,v))
    slices = {}
    for k,j in (("different",1),("same",2)):
        active = ((audit.kind=="line")&(audit.same==j)&audit.after_tool&(audit.ordinal>0)&
            (np.roll(audit.y,1)==audit.detail))
        slices[k] = dict(steps=int(active.sum()),next_detail=int((audit.y[active]==audit.detail).sum()))
    elapsed["audit_ns"] = clock()-start
    manifest = dict(training=panel.counts(),calibration=audit.counts(),
                    outcomes=calibration_summary,line_return=slices,model=model_stamp(fits))
    return manifest,elapsed,(fits,mapping,definitions,roster)


if __name__=="__main__":
    fitted_models,times,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(times,sort_keys=True),file=sys.stderr)
    emit(fitted_models)
