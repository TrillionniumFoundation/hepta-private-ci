"""Compare the compact program to its pinned predecessor, then change only the optical field."""
from pathlib import Path
import sys
import json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run_stem import Offline, check, tag, opt, p, ENGINE, demo, PACK, unpack
from digit_pipeline.panel import panel, placement, CONTROLS, record_at
from digit_pipeline.check import metric, proposal_check, guards
from standalone.pack import pack


def run(data):
    compressed=pack(data/'optdigits.tra')
    check(tag(compressed)==PACK)
    try:
        unpack(compressed[:-1])
    except ValueError:
        pass
    else:
        raise AssertionError('short keypack')
    source=p.Pipeline(data)
    a=Offline()
    b=Offline('balanced')
    check(all(np.array_equal(x,y) for x,y in zip(a.optical,source.optical,strict=True)))
    raw=(data/'optdigits.tes').read_bytes()
    ref=json.loads((ENGINE/'optical/RESULTS.json').read_text())
    check(tag(raw)==ref['data_sha256'][1])
    rows=opt.sensor(raw,1797)
    results={}
    for model in [a,b]:
        s=np.vstack([model.scores(x) for x in np.array_split(rows,5)])
        h=tag(s.argmax(1).astype('u1').tobytes())
        if model is a:
            check(h==ref['arms']['inherited_clock_graph']['predictions'])
        else:
            check(h==json.loads((ENGINE/'optical_balance/RESTORED.json').read_text())['prediction_digest'])
        results[model.variant]=dict(replay_digest=h,demo=demo(model))
    records,meta=panel(data)
    baseline=source.observe(records)
    left=a.observe(records)
    right=b.observe(records)
    check(baseline==left)
    check(all(x['pen']==y['pen'] and x['voice']==y['voice'] for x,y in zip(left,right,strict=True)))
    comparisons={}
    for k in CONTROLS:
        perm=placement(meta,k)
        targets=[{j:meta[perm[j][i]][0] for j in p.MODES} for i in range(len(records))]
        entries={}
        for model,raw_obs in [(a,left),(b,right)]:
            reports=[p.combine({j:raw_obs[perm[j][i]][j] for j in p.MODES}) for i in range(len(records))]
            for r in reports:
                proposal_check(r)
            for i in (0,16,249,250,499):
                check(model.verify(record_at(records,perm,i),reports[i]))
            if k=='aligned':
                i=next(i for i,r in enumerate(reports) if r['hcu1'] is not None)
                results[model.variant]['guards']=guards(model,records[i],reports[i])
                results[model.variant]['optical']=metric(reports,targets,'optical')
            entries[model.variant]=[r['views'][r['selected']]['accepted_digit'] for r in reports]
            results[model.variant][k]=metric(reports,targets,'pen+optical+voice')
        # Agreement of two versions is diagnostic only. They share all pen and voice evidence.
        a0,b0=entries.values()
        check(not any(i!=j and i!=None and j!=None for i,j in zip(a0,b0,strict=True)))
        comparisons[k]=dict(kept=sum(i is not None and j==i for i,j in zip(a0,b0,strict=True)),
            added=sum(i is None and j is not None for i,j in zip(a0,b0,strict=True)),
            revoked=sum(i is not None and j is None for i,j in zip(a0,b0,strict=True)))
    return dict(known_inputs=True,raw_support_inputs=3823,stored_delta_bytes=len(compressed),test_digits=1797,
      full_evidence_equal_to_original=len(left),by_version=results,intersection=comparisons,
      executed=False,authority='DENY_ALL')

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
