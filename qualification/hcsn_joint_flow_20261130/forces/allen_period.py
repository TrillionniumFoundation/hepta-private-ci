"""Interval feasibility of an arbitrary constant period with hidden within-bin times."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog


def interval(k,extra=0.):
    early=0.;late=np.inf
    for gap in range(1,len(k)):
        d=(k[gap:]-k[:-gap])*5.
        width=5.+2*extra
        early=max(early,float(np.max((d-width)/gap)))
        late=min(late,float(np.min((d+width)/gap)))
    return early,late


def evaluate(k):
    first,last=interval(k); ok=first<=last+1e-9
    ix=np.arange(len(k));A=np.vstack([np.c_[np.ones(len(k)),ix,-np.ones(len(k))],
                                      np.c_[-np.ones(len(k)),-ix,-np.ones(len(k))]])
    bound=np.r_[5.*(k+1),-5.*k]
    lp=linprog([0,0,1],A_ub=A,b_ub=bound,bounds=[(None,None),(0,None),(0,None)],method='highs')
    if not lp.success:raise RuntimeError(lp.message)
    eps=float(lp.x[2]);left,right=interval(k,eps+1e-8)
    if left>right+1e-7 or (ok != (eps<1e-8)):
        raise ValueError("LP and admissible period intervals disagree")
    return dict(events=len(k),feasible=bool(ok),lower_ms=first,upper_ms=last,
                extra_slack_ms=eps,events_relative_bin=k.tolist())


def inspect(path,manifest):
    m=json.loads(manifest.read_text());rows=[];hashes={}
    for donor in m['records']:
        src=path/(str(donor['donor'])+'-'+str(donor['specimen'])+'.npz')
        hashes[src.name]=hashlib.sha256(src.read_bytes()).hexdigest()
        with np.load(src) as f:
            for j,s in enumerate(donor['sweeps']):
                if s['stimulus']!='Long Square':continue
                record=dict(donor=donor['donor'],specimen=donor['specimen'],sweep=s['sweep'])
                cur=f['i'+str(j)].astype(float)
                base=np.median(cur[:50]);amp=float(np.percentile(cur-base,98))
                record['amplitude_pA']=amp
                selected=np.flatnonzero(abs(cur-base-amp)<=max(1.,.01*amp))
                if amp<10 or not len(selected):
                    record['status']='insufficient positive amplitude'
                else:
                    longest=max(np.split(selected,np.flatnonzero(np.diff(selected)!=1)+1),key=len)
                    record['plateau_raw_bins']=len(longest)
                    if len(longest)<80:
                        record['status']='short plateau'
                    else:
                        bins=longest[2:-2]
                        record['first_kept_bin']=int(bins[0])
                        record['plateau_current_range_pA']=float(np.ptp(cur[bins]))
                        spikes=np.repeat(np.arange(len(bins)),f['n'+str(j)][bins])
                        record['events']=len(spikes)
                        if len(spikes)<4:record['status']='too few observed spikes'
                        else:
                            record['status']='scored';record.update(evaluate(spikes))
                rows.append(record)
    eligible=[r for r in rows if r['status']=='scored']
    fail=[r for r in eligible if not r['feasible']]
    plateau_exact=[r for r in eligible if r['plateau_current_range_pA']<1e-4]
    return dict(rows=rows,source_sha256=hashes,manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                total_long_square=len(rows),eligible=len(eligible),reject=len(fail),
                eligible_donors=len(set(r['donor'] for r in eligible)),
                reject_donors=len(set(r['donor'] for r in fail)),
                eligible_exact_plateau=len(plateau_exact),reject_exact_plateau=sum(not r['feasible'] for r in plateau_exact),
                extra_slack_median_all=float(np.median([r['extra_slack_ms'] for r in eligible])),
                extra_slack_median_rejected=float(np.median([r['extra_slack_ms'] for r in fail])),
                extra_slack_max=float(max(r['extra_slack_ms'] for r in eligible)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('manifest',type=Path)
    args=p.parse_args();print(json.dumps(inspect(args.data,args.manifest),indent=2))
