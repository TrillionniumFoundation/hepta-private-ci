"""Reproduce the baseline mix-up and verify all unaffected comparisons separately."""
from pathlib import Path
import sys,json
import numpy as np
import grade_fresh as first
import score_anchors as revised
from waveform import need


def witness(folder):
    idx,a,digest=first.load(folder)
    try:
        first.grade(folder)
    except ValueError as exc:
        trace=[]
        tb=exc.__traceback__
        while tb:
            frame=tb.tb_frame
            path=Path(frame.f_code.co_filename)
            if path.name=='grade_fresh.py':trace.append([frame.f_code.co_name,tb.tb_lineno])
            tb=tb.tb_next
        need(trace)
        status=dict(result='ValueError',code=trace)
    else:status=dict(result='no exception')
    current=revised.grade(folder)
    need(current['prediction_digest']==digest)
    report=dict(digest=digest,first_score=status)
    for name,mask in [('main',idx<480),('extra',idx>=480)]:
        i=idx[mask]
        y=(i%10)if name=='main'else np.where(i%2==0,6,8)
        g=i//10 if name=='main' else (i-480)//2
        out={}
        for head in ('native','small'):
            clean=a['clean_'+head+'_prior'][mask]
            padded=a['padding_'+head+'_prior'][mask]
            fixed=a['padding_'+head+'_fixed'][mask]
            detail=dict(padded_reject_diff=int(np.sum((padded[:,1]<0)!=(fixed[:,1]<0))),
                        clean_reject_diff=int(np.sum((clean[:,1]<0)!=(fixed[:,1]<0))))
            need(detail['clean_reject_diff']==0)
            tested=0
            for task,t in current[name]['runs'].items():
                for variant,value in t[head].items():
                    if variant in ('contrast','replay'):continue
                    prior=a[task+'_'+head+'_prior'][mask]
                    trial=a[task+'_'+head+'_'+variant][mask]
                    if variant=='fixed':
                        need(first.counts(y,clean,trial)==value)
                        continue
                    need(first.counts(y,prior,trial)==value)
                    tested+=1
                for j,label in enumerate(('top','candidate')):
                    before=a[task+'_'+head+'_prior'][mask,j]
                    after=a[task+'_'+head+'_main'][mask,j]
                    need(first.resample(y,g,before,after)==t[head]['contrast'][label])
            detail['original_tables_matched']=tested
            out[head]=detail
        report[name]=out
    return report


if __name__=='__main__':
    print(json.dumps(witness(Path(sys.argv[1])),sort_keys=True,indent=1))
