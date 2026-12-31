"""Check real arithmetic and role weights on the already used panels."""
from pathlib import Path
import json,sys
from collections import Counter
from fractions import Fraction
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from predict_frames import infer,DecimalCell
import develop
def main(root):
    sets=develop.data(root)
    report={}
    with DecimalCell(root/'deps') as cell:
        for k,rows in sets.items():
            texts=[x[0] for x in rows]
            z=infer(texts,cell,root/'tiers/S10.f32')
            stats={}
            for name,events in z['events'].items():
                c=Counter()
                for (ans,_,_),(_,y) in zip(events,rows,strict=True):
                    c['-' if ans==None else 'Y' if Fraction(ans)==y else 'X']+=1
                stats[name]=develop.report(c)
            report[k]=dict(scores=stats,report=z['report'])
    print(json.dumps(report,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]))
