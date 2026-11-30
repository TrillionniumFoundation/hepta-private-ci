"""One-pass score/label accumulation and isotonic writes for a second held donor cohort."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import expit,logit

from transfer import METHODS,allen,evaluate,probability,sha,summary,intervals


def calibrate(rows,models,source_prevalence):
    groups=sorted(set(g for g,_,_ in rows))
    matrices=[np.concatenate([r for a,_,r in rows if a==g]) for g in groups]
    n=sum(map(len,matrices))
    weights=np.concatenate([np.full(len(m),n/(len(groups)*len(m))) for m in matrices])
    joint=np.concatenate(matrices)
    rate=float(np.average(joint[:,-1],weights=weights))
    offset=float(logit(rate)-logit(source_prevalence))
    maps={}
    for name in METHODS:
        p=np.clip(probability(name,np.array(models[name]['theta']),joint),1e-8,1-1e-8)
        edges=np.unique(np.quantile(p,np.arange(1,12)/12))
        edges=edges[(edges>p.min())&(edges<p.max())]
        bin_id=np.searchsorted(edges,p,side='right')
        counts=np.bincount(bin_id,weights=weights,minlength=len(edges)+1)+20
        successes=np.bincount(bin_id,weights=weights*joint[:,-1],minlength=len(edges)+1)+20*rate
        blocks=[]
        for j,(total,pos) in enumerate(zip(counts,successes)):
            blocks.append([j,j,total,pos])
            while len(blocks)>1 and blocks[-2][3]/blocks[-2][2] > blocks[-1][3]/blocks[-1][2]:
                left,right=blocks[-2:]
                blocks[-2:]=[[left[0],right[1],left[2]+right[2],left[3]+right[3]]]
        fitted=np.empty(len(counts))
        for first,last,total,pos in blocks:
            fitted[first:last+1]=pos/total
        maps[name]=dict(edges=edges.tolist(),fitted=fitted.tolist(),weighted_bin_counts=counts.tolist(),
                        pseudo_count_per_bin=20,merged_blocks=len(blocks))
    return dict(calibration_donors=groups,calibration_windows=n,calibration_rate=rate,source_rate=source_prevalence,
                prior_log_odds_shift=offset,maps=maps)


def predictions(name,model,m,rows,shift):
    p=np.clip(probability(name,np.array(model['theta']),rows),1e-8,1-1e-8)
    ids=np.searchsorted(m['edges'],p,side='right')
    return {'raw':p,'prior':expit(logit(p)+shift),'direct':np.array(m['fitted'])[ids]}


def score(rows,models,artifact):
    groups=sorted(set(g for g,_,_ in rows))
    if set(groups)&set(artifact['calibration_donors']):
        raise ValueError("Overlap between calibration and assessment")
    out={a:[] for a in ('raw','prior','direct')}
    for g in groups:
        matrices=[r for donor,_,r in rows if donor==g]
        rows_g=np.concatenate(matrices)
        arms={a:{} for a in out}
        for k in METHODS:
            ps=predictions(k,models[k],artifact['maps'][k],rows_g,artifact['prior_log_odds_shift'])
            for a,q in ps.items():
                arms[a][k]=evaluate(rows_g,q)
        for a in out:
            out[a].append(dict(group=g,arms=arms[a]))
    pairs={a:intervals(v) for a,v in out.items()}
    macro={a:summary(v) for a,v in out.items()}
    return dict(donors=len(groups),sweeps=len(rows),windows=sum(len(v) for _,_,v in rows),
                positive_windows=sum(int(v[:,-1].sum()) for _,_,v in rows),
                paired=pairs,macro=macro,raw_minus_direct_moving=macro['raw']['moving']['nll']-macro['direct']['moving']['nll'],
                primary_pass=all(pairs['direct'][k]['interval97_5'][1]<0 for k in ('fixed','gamma')),
                by_donor=out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['fit','score'])
    p.add_argument('source_models',type=Path)
    p.add_argument('directory',type=Path);p.add_argument('manifest',type=Path)
    p.add_argument('artifact',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args()
    source=json.loads(a.source_models.read_text())
    rows=allen(a.directory,a.manifest)
    if a.stage=='fit':
        artifact=calibrate(rows,source['models'],source['events_fit']/source['n_fit'])
        artifact.update(source_model_sha=sha(a.source_models),manifest_sha=sha(a.manifest))
        a.artifact.write_text(json.dumps(artifact,indent=2,allow_nan=False)+'\n')
    else:
        if a.output is None:
            p.error("score requires --output")
        artifact=json.loads(a.artifact.read_text())
        if sha(a.source_models)!=artifact['source_model_sha']:
            raise ValueError("Source model identity differs")
        ext=score(rows,source['models'],artifact)
        ext.update(source_model_sha=sha(a.source_models),calibration_sha=sha(a.artifact),manifest_sha=sha(a.manifest))
        a.output.write_text(json.dumps(ext,indent=2,allow_nan=False)+'\n')
