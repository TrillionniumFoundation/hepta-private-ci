from pathlib import Path
from collections import Counter
import sys,json
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'retention'))
from verify import batches
cs,names,rank,obs,auto,paid=batches(p.parent/'retention')
actual=Counter(t for t,_,_ in obs)
def assess(f):
    answers=[row.split()for row in (p/f).read_text().splitlines()if row.strip()]
    keep={int(i):names.index(label)for i,label in answers}
    assert len(keep)==len(answers)and all(1<=j<=549 and k<150 for j,k in keep.items())
    refuse=auto|{i for j,i in enumerate(paid,1)if j not in keep}
    lost=Counter(obs[i][0]for i in refuse)
    missed=actual[150]-lost[150]
    over={names[i]:lost[i]for i in range(150)if lost[i]*10>actual[i]}
    return dict(retained=len(keep),missed=missed,old=sum(lost[i]for i in range(150)),worst=max(lost[i]for i in range(150)),over=over,pass_both=not over and missed<=248)
print(json.dumps({k:assess(k) for k in ['r1.txt','r2.txt']if (p/k).exists()},indent=2,sort_keys=True))
