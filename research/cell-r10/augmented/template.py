import sys,re,csv,json
from collections import defaultdict,Counter
from pathlib import Path
p=Path(__file__).resolve().parent;root=p.parent/'retention'
sys.path.insert(0,str(root))
from verify import batches
import feed
def signatures(q):
    a=tuple(re.findall(r"[a-z0-9']+|[^a-z0-9' ]",q))
    for i in range(1,len(a)-1):
        for j in range(1,len(a)-i):
            yield (a[:i],a[-j:])
def build(repo):
    keys=defaultdict(Counter)
    for q,t in feed.read(repo,'train',True)+feed.read(repo,'extra',True):
        for pair in signatures(q):keys[pair][t]+=1
    allowed={k:sum(v.values())for k,v in keys.items()if len(v)==1 and 'oos'not in v}
    x=feed.read(repo,'test')
    route=feed.actions(feed.unpack(feed.vocabulary(repo)))
    with (p/'support.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['position','prefix','suffix','occurrences'])
        for i,q in enumerate(x):
            if route[i]!=1:continue
            for u,v in signatures(q):
                if (u,v) in allowed:w.writerow([i,len(u),len(v),allowed[u,v]])
def check():
    c,n,r,o,a,b=batches(root)
    fixed=[{int(row.split()[0])for row in f.read_text().splitlines()if row.strip()}
           for f in [root/'answers.txt',p.parent/'second/second.txt',p/'r1.txt',p/'r2.txt']]
    ctx=[list(map(int,v))for v in list(csv.reader((p/'support.csv').open()))[1:]]
    assert all(i in a for i,_,_,_ in ctx)
    count=Counter(t for t,_,_ in o);data=[]
    for length,support,left in [(3,1,1),(2,1,1),(4,1,1),(5,1,1),(3,2,1),(3,1,2)]:
        restore={i for i,x,y,w in ctx if x+y>=length and w>=support and x>=left}
        for k,take in enumerate(fixed):
            bad=Counter(o[i][0]for i in (a-restore)|{v for j,v in enumerate(b,1)if j not in take})
            missed=1000-bad[150];viol=sum(10*bad[j]>count[j]for j in range(150))
            data.append([length,support,left,k,len(restore),sum(o[t][0]==150 for t in restore),missed,sum(bad[j]for j in range(150)),viol,int(missed<=248 and not viol)])
    with (p/'templates.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('fixed_words support prefix trial restored unknown_restored missed old_loss violations meets'.split());w.writerows(data)
if __name__=='__main__':
    if len(sys.argv)>1:build(sys.argv[1])
    check()
