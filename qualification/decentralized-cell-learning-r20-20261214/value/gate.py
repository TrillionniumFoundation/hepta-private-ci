"""Evaluate an accounting hypothesis in exact fractions. Never authorizes payment."""
import argparse
from fractions import Fraction as Q
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def price(report, case, theta, write, extra, read, replacement, fixed, ongoing, volume):
    if not (0<=theta<=1 and 0<=replacement<=1 and min(write,extra,read,fixed,ongoing)>=0):
        raise ValueError('nonnegative charges, theta and replacement in [0,1]')
    if type(volume) is not int or volume<1:
        raise ValueError('positive integer task count')
    if case not in report['transfer']:
        raise ValueError('unknown comparison')
    margins = {}
    before,after = case.split('__')
    for k,row in report['panels'].items():
        v = row['metrics']
        def total(model):
            s,c,w,e,r = v[model]
            return s-theta*(s-c)-write*w-extra*e-read*r
        margins[k] = Q(total(after)-total(before),row['total'])
    # Scores are in [0,1], all deployment arms use <=12 writes. The lower
    # bound on adverse tasks intentionally ignores savings from fewer reads.
    extra_reads = max(0,(156 if after=='feedback' else 10 if after.startswith('staged') else 13)
                       -(0 if before=='none' else 13))
    loss = 1+12*(write+extra)+extra_reads*read
    m = min(margins.values())
    covered = (1-replacement)*m-replacement*loss
    gap = covered-ongoing
    remaining = gap*volume-fixed
    ceiling = Q(ongoing)+Q(fixed,volume)
    critical = (m-ceiling)/(m+loss) if m>ceiling else None
    return dict(case=case,old_panel_gain_per_task=margins,adverse_loss_limit=loss,
                conservative_per_task_before_overheads=covered,
                total_lower_bound=remaining,strictly_positive_bound=remaining>0,
                break_even_fixed_charge=gap*volume,
                min_volume_to_exceed_zero=fixed//gap+1 if gap>0 else None,
                max_replacement_exclusive=critical,
                staged_clean_at_upper_assumed=(after=='staged_high'),
                historical_arithmetic_only=True,adoption_authorized=False,payment_authorized=False)


if __name__=='__main__':
    report = json.loads((HERE/'values.json').read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=sorted(report['transfer']))
    for k,v in [('theta','1/2'),('write','1/100'),('extra','1/20'),('read','1/1000')]:
        parser.add_argument('--'+k,type=Q,default=Q(v))
    for k in ('replacement','fixed','ongoing'):
        parser.add_argument('--'+k,type=Q,required=True)
    parser.add_argument('--volume',type=int,required=True)
    print(json.dumps(price(report,**vars(parser.parse_args())),indent=2,sort_keys=True,default=str))
