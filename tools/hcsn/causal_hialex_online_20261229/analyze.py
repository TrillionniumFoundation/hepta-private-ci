"""Aggregate only the later chronological windows. All files are previously exposed."""
from collections import Counter
from pathlib import Path
import argparse,json,math
import numpy as np
from corpus import streams,GROUP_NAMES
from editor import METHODS,REGRET,score
from local import HERE,TRANSFER,frozen,ROLES,need
from trial import signature


def compare(rows):
    x=np.stack(rows)
    candidate=x[:,METHODS.index('online')]
    out={}
    for i,arm in enumerate(METHODS):
        delta=x[:,i]-candidate
        lo=[float(np.delete(delta,k).mean()) for k in range(len(delta))]
        out[arm]=dict(nats=float(x[:,i].mean()),arm_minus_online=float(delta.mean()),
                      wins=int((delta>1e-10).sum()),losses=int((delta< -1e-10).sum()),
                      minimum_loo=min(lo),maximum_loo=max(lo))
    return out


def run(dev,cache,temp):
    cohort=frozen()['groups']
    dev_old=json.loads((TRANSFER.parent/'causal_hialex_20261229/RESULT.json').read_bytes())
    with np.load(TRANSFER/'results/panel.npz',allow_pickle=False) as x:
        old={k:x[k] for k in cohort}
    baseline_error=0.
    output={name:[] for name in GROUP_NAMES}
    history={name:set() for name in GROUP_NAMES}
    role_n={name:np.zeros(len(ROLES),np.int64) for name in GROUP_NAMES}
    role_scores={name:np.zeros((len(ROLES),len(METHODS))) for name in GROUP_NAMES}
    for i,(group,blob,blocks) in enumerate(streams(dev,cache)):
        with np.load(temp/f'{i:02}.npz',allow_pickle=False) as pack:
            need(str(pack['group'])==group and str(pack['blob'])==blob,'file alignment')
            roles=pack['roles']
            p=pack['p']
        rank=len(output[group])
        need(len(p)==len(blocks),'trajectory count')
        # Compare all five shared arms to the original physical snapshots in time order.
        v=-np.log(p[:,:,0,:5])
        if group=='development':
            prior=dev_old['files'][rank]
            for a,b in zip(('mix','struct','ppm_c','ppm_d','half'),v.mean(1).mean(0),strict=True):
                baseline_error=max(baseline_error,abs(prior['whole'][a]-b))
        else:
            roster=cohort[group]['files'][rank]
            need(blob==roster['blob'],'registered order')
            expected=old[group][rank,np.argsort(roster['positions'])]
            fresh=np.stack([v[:,a:b].mean(1) for a,b in ((0,64),(32,96),(128,192),(256,320),(0,320))],1)
            baseline_error=max(baseline_error,float(abs(fresh-expected[:,:,[0,1,3,4,7]]).max()))
        loss,info=score(roles,p)
        k=info['pilot_windows']
        pilot={signature(b)[1] for b in blocks[:k]}
        previous=history[group]
        selected=[]
        for b in blocks[k:]:
            h=signature(b)[1]
            selected.append(h not in pilot and h not in previous)
            previous.add(h)
        previous.update(pilot)
        need(any(selected),'all test windows duplicated')
        for j in range(len(ROLES)):
            mask=roles[k:]==j
            role_n[group][j]+=int(mask.sum())
            role_scores[group][j]+=loss[mask].sum(0)
        output[group].append(dict(blob=blob,**info,duplicate_exclusions=selected.count(False),
                     whole=loss.mean((0,1)).tolist(),tail=loss[:,256:].mean((0,1)).tolist(),
                     trimmed=loss[selected].mean((0,1)).tolist()))
    need([len(output[k]) for k in GROUP_NAMES]==[5,14,32] and baseline_error<1e-11,'baseline match')
    report={}
    for group,files in output.items():
        totals=role_n[group]
        byrole={ROLES[j]:dict(positions=int(n),nats=dict(zip(METHODS,(role_scores[group][j]/n).tolist())))
                for j,n in enumerate(totals) if n}
        report[group]=dict(files=files,whole=compare([f['whole'] for f in files]),
              tail=compare([f['tail'] for f in files]),trimmed=compare([f['trimmed'] for f in files]),
              role_weighted_by_positions=byrole,pilot_winners=dict(Counter(f['pilot_winner'] for f in files)),
              pilot=sum(f['pilot_windows'] for f in files),test=sum(f['test_windows'] for f in files),
              removed=sum(f['duplicate_exclusions'] for f in files),
              max_prefix_gap=max(f['max_prefix_gap'] for f in files),
              max_controller_gap=max(f['max_controller_gap'] for f in files))
    return dict(groups=report,methods=METHODS,prior_baseline_max_difference=baseline_error,
                bound_per_window_nats=REGRET,scope='post hoc only, already disclosed outcomes',
                authority='DENY_ALL',actions=0)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dev',type=Path)
    ap.add_argument('cache',type=Path)
    ap.add_argument('temporary',type=Path)
    a=ap.parse_args()
    print(json.dumps(run(a.dev,a.cache,a.temporary),indent=2,sort_keys=True,allow_nan=False))
