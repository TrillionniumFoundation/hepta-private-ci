"""Post-design analytical control. The threshold is one input quantum on every observed coordinate."""
import argparse,json
from pathlib import Path
import reader as H
import sensor as S
import score as V
import reference as R
from calendar_form.contract import require,envelope


def stable(scores,n):
    # sqrt(second) > sqrt(first) + 2*sqrt(n), evaluated exactly.
    first,second=sorted(scores)[:2]
    gap=second-first-4*n
    return gap>0 and gap*gap>16*n*first


def seal(write=False):
    spec=envelope(external_actions=0,program=S.h(Path(__file__).read_bytes()),
        host=H.lock(),condition='one-level L-infinity, both last prefixes, role 0 through 8',
        evaluation='all original rows, no new ticks or modified weights')
    return H.save('ROBUST_LOCK',spec,write)


def apply(home,write=False):
    stamp=seal()
    domain=json.loads((S.ROOT/'DOMAIN.json').read_bytes())
    require(domain['wrong_sign']==domain['low_margin']==0)
    summary=json.loads((S.ROOT/'RESULTS.json').read_bytes())
    report={}
    for source in S.SOURCES:
        decisions=[]
        for row in S.features(source,home):
            pairs=S.observe(source,row,True)
            before,after=pairs[-2:]
            prev,vote=R.bit_word(before[1]),R.bit_word(after[1])
            n=2 if source==S.PEN else 8
            ok=stable(before[0],7*n) and stable(after[0],8*n)
            role=vote if vote==prev and vote<9 else -1
            decisions.append((role,role if ok else -1))
        truth=V.labels(source,home)
        stats=[]
        for column in (0,1):
            pred=[row[column] for row in decisions]
            hit=sum(y==p for y,p in zip(truth,pred,strict=True))
            lost=pred.count(-1)
            stats.append(dict(correct=hit,refused=lost,error=len(pred)-lost-hit))
        require(all(summary['sources'][source]['all_rows']['complete']['forecast'][k]==v for k,v in stats[0].items()))
        report[source]=dict(stable_read=stats[0],both_certified=stats[1],
          correct_withheld=stats[0]['correct']-stats[1]['correct'],
          errors_withheld=stats[0]['error']-stats[1]['error'])
    H.save('ROBUST',envelope(lock=stamp,external_actions=0,runtime_ticks=0,summary=report),write)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--data',type=Path,required=True)
    print(apply(parser.parse_args().data))
