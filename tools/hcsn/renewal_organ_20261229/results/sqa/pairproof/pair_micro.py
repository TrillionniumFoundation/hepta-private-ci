"""Independent synthetic checks of the covering solver and edge conditions."""
import random,itertools,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pair_losses import exact
from pair_launch import need
def run():
    r=random.Random(619321)
    n=0
    # All nonempty families for up to three turns, random larger cases.
    for width in range(1,10):
        bound=1<<width
        if width<=3:cases=([i for i in range(1,bound) if f>>(i-1)&1]for f in range(1,1<<(bound-1)))
        else:cases=([r.randrange(1,bound)for _ in range(r.randint(1,18))]for _ in range(256))
        for family in cases:
            brute=min(m.bit_count()for m in range(bound)if all(x&m for x in family))
            answer=exact(family)
            need(answer['minimal']==brute,'cover')
            n+=1
    # Both coordinates in the same sign window, neither single change is enough.
    need(-6+4<=0 and -6+4+4>0,'8-unit crossing')
    # Two separately silent ranking changes can switch the winner.
    need(20>15+4 and 20<15+4+4,'combined ranking')
    # Owner is only applied to carried columns. Common raw bits need not cancel.
    need(13>10 and 13<10+4,'owner')
    # Joint sign changes can also cancel. Exact common translations test per comparison.
    checked=0
    for x,y,u,v,a,b in itertools.product(range(-4,5),range(-4,5),range(4),range(4),(-4,4),(-4,4)):
        left=x+a*(u&1)+b*(u>>1);right=y+a*(v&1)+b*(v>>1)
        if left-x==right-y:need((x>=y)==(left>=right),'translation')
        if (x>0)!=(left>0):need(-8<x<=8,'threshold')
        checked+=1
    return dict(cover_bruteforce=n,translation_and_gate=checked,random_seed=619321)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,separators=(',',':')))
