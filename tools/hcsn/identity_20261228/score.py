"""Posterior ceilings on private pattern counts. Outputs are aggregates only."""
import argparse
from hashlib import sha256
import math
import json
from pathlib import Path
import numpy as np
from .predict import NAMES,WIDTHS,CODECS,require

COUNT_DIGEST = '324f59a2abb0b9c1326452c55d519d094f1e24ae6581f52839e4f16b6e422a47'
FROZEN = '72970971f45331409e20671d3a38692bb5a002a3'


def clusters(code):
    ids = {}
    return np.array([ids.setdefault(r.tobytes(),len(ids)) for r in code])


def ceiling(code,counts):
    group = clusters(code)
    n = int(group.max())+1
    joint = np.zeros((n,5),dtype=np.int64)
    np.add.at(joint,group,counts)
    mass = joint.sum(axis=0)
    require((mass>0).all(),'missing label')
    labels = (joint>0).sum(axis=1)>1
    merged = np.bincount(group)>1
    forced = int(mass.sum()-joint.max(axis=1).sum())
    return dict(patterns=n,merged_identity_sets=len(group)-n,
                groups_with_merged_sets=int(merged.sum()),
                requests_with_merged_sets=int(joint[merged].sum()),
                mixed_labels=int(labels.sum()),requests_with_mixed_labels=int(joint[labels].sum()),
                forced_errors=forced,optimistic_accuracy=1-forced/int(mass.sum()),
                optimistic_macro_recall=math.fsum((joint/mass).max(axis=1))/5)


def metrics(a,counts):
    mat = np.zeros((5,5),dtype=np.int64)
    np.add.at(mat,a,counts)
    mat = mat.T
    correct = int(np.trace(mat))
    return dict(total=int(mat.sum()),correct=correct,errors=int(mat.sum())-correct,
                false_accept=int(mat[0,1:].sum()),false_reject=int(mat[1:,0].sum()),
                wrong_supported=int(mat[1:,1:].sum()-np.trace(mat[1:,1:])),
                macro_recall=math.fsum(mat.diagonal()/mat.sum(1))/5,confusion=mat.tolist())


def paired(a,b,counts):
    i = np.arange(len(a))
    changed = a!=b
    recovered = int(counts[i,b][changed].sum())
    lost = int(counts[i,a][changed].sum())
    total = int(counts[changed].sum())
    return dict(changed=total,recovered=recovered,lost=lost,
                changed_still_wrong=total-recovered-lost,net=recovered-lost)


def split(groups,a,counts,base=None):
    joint = np.zeros((int(groups.max())+1,5),dtype=np.int64)
    np.add.at(joint,(groups,a),counts.sum(1))
    divided = (joint>0).sum(1)>1
    result = dict(split_groups=int(divided.sum()),requests_in_split_groups=int(joint[divided].sum()))
    if base is not None:
        # Supplemental accounting after obtaining predictions. No threshold changes.
        mass = np.zeros((len(joint),5,5),dtype=np.int64)
        np.add.at(mass,(groups,a),counts)
        success = int(mass.max(axis=2).sum())
        gain = success-int(mass.sum(axis=1).max(axis=1).sum())
        idx = divided[groups]
        result['posterior_diagnostic'] = dict(
            forced_errors_with_proposal=int(counts.sum())-success,
            relaxed_by_proposal=gain,among_split_groups=paired(base[idx],a[idx],counts[idx]))
    return result


def summarize(data,counts):
    raw = data['original']
    sums,signals = clusters(raw),clusters(np.clip(raw,-1,1))
    full = ceiling(np.arange(len(raw)),counts)
    by_type = dict(timed_identity=full,sums=ceiling(raw,counts),
                   clipped=ceiling(np.clip(raw,-1,1),counts))
    floor = full['forced_errors']
    require([u['forced_errors'] for u in by_type.values()]==[163,465,498],'historical limits')
    widths,all_routes = {},{}
    base = data['base40']
    require(metrics(base,counts)['confusion']==[[3241,127,74,100,158],[33,404,7,2,4],
            [41,1,406,0,2],[47,2,6,388,7],[67,17,3,3,360]],'historical confusion')
    for d in WIDTHS:
        tag = str(d)
        widths[d] = {}
        for method in CODECS:
            words = data[method+tag]
            stats = ceiling(words,counts)
            required = stats['forced_errors']
            require(floor<=required<=by_type['sums']['forced_errors'],'ceiling nesting')
            extra = dict(q24_words=d,bytes_per_request=d*8,identity_capacity=d-12,
                         additional_vs_identity=required-floor,
                         constraints_relaxed_vs_sums=by_type['sums']['forced_errors']-required)
            if method=='sparse':
                extra['overflow_requests'] = int(counts[words[:,12]==4095*4096].sum())
            widths[d][method] = dict(**stats,**extra)
        route = {}
        for name in NAMES:
            key = name+tag
            v = data[key]
            require(v.shape==base.shape and np.isin(v,range(5)).all(),'bad decision')
            if name=='base':
                require(np.array_equal(v,base),'sum control')
            route[name] = dict(scores=metrics(v,counts),against_base=paired(base,v,counts),
                compact_disagreement=int(counts[v!=data['compact_'+key]].sum()),
                evidence_changes=int(counts[data['changed_input_'+key]].sum()),
                signal_changes=int(counts[data['changed_signal_'+key]].sum()),
                same_sum=split(sums,v,counts,base),same_signal=split(signals,v,counts,base))
        route['routed_vs_static'] = paired(data['static'+tag],data['routed'+tag],counts)
        route['routed_vs_aggregate'] = paired(data['aggregate'+tag],data['routed'+tag],counts)
        all_routes[d] = route
    return dict(baselines=by_type,widths=widths),all_routes


def evaluate(counts_path,run_dir):
    src = counts_path.read_bytes()
    require(sha256(src).hexdigest()==COUNT_DIGEST,'group cache')
    counts = np.asarray(json.loads(src),dtype=np.int64)
    require(counts.shape==(1598,5) and (counts>=0).all() and (counts.sum(1)>0).all()
            and counts.sum(0).tolist()==[3700,450,450,450,450],'bad counts')
    summary = None
    routes,receipts,cross = {},[],{}
    for size in ('0.1B','0.5B','1B'):
        with np.load(run_dir/(size+'.npz'),allow_pickle=False) as z:
            info = json.loads(str(z['receipt']))
            require(info['size']==size,'model size')
            panel,row = summarize(z,counts)
            if summary is None:
                summary = panel
                reference = {k:z[k] for k in z.files if k!='receipt'}
            else:
                require(panel==summary,'different representations')
                for k,v in reference.items():
                    if k.startswith(NAMES):
                        cross[(size,k)] = int(counts[v!=z[k]].sum())
                    else:
                        require(np.array_equal(v,z[k]),'field or compact mismatch')
            receipts.append(info)
            if all(r==row[40] for r in row.values()):
                routes[size] = dict(identical_widths=list(WIDTHS),metrics=row[40])
            else:
                routes[size] = dict(widths=row)
    shared = all(r==routes['0.1B'] for r in routes.values())
    return dict(freeze=FROZEN,model_receipts=receipts,representations=summary,
                maximum_cross_scale_disagreement_per_variant=max(cross.values()),
                route_metrics={'all_sizes':routes['0.1B']} if shared else routes)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('counts',type=Path)
    p.add_argument('runs',type=Path)
    a = p.parse_args()
    print(json.dumps(evaluate(a.counts,a.runs),sort_keys=True,indent=2,allow_nan=False))
