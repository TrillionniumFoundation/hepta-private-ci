"""Exhaustive finite-grid check of the integer mixing rule including ties."""
from itertools import product
from pathlib import Path
import json
def winner(z):
    return max(range(len(z)),key=z.__getitem__)
def mix(x,y,q,Q):
    return tuple((Q-q)*a+q*b for a,b in zip(x,y))
def cap(x,y,Q):
    w=winner(x)
    upper=Q
    for j in range(len(x)):
        if j==w:continue
        p=x[w]-x[j]
        d=y[w]-y[j]
        if d>0 or (d==0 and j>w):continue
        drift=p-d
        assert drift>0
        upper=min(upper,(Q*p-int(j<w))//drift)
    return upper
def weights(q,Q=1<<24):
    assert 0<=q<=Q
    rows=[[int(i==j)*(Q-q) for j in range(10)]+[int(i==j)*q for j in range(10)] for i in range(10)]
    assert all(sum(row)==Q and min(row)>=0 for row in rows)
    return rows
def verify():
    points=list(product(range(-2,3),repeat=3))
    steps=0
    for x in points:
        for y in points:
            bound=cap(x,y,16)
            for j in range(17):
                unchanged=winner(mix(x,y,j,16))==winner(x)
                assert unchanged==(j<=bound)
                steps+=1
    records=json.loads(Path(__file__).with_name("history_finite.json").read_text())["effects"]["aggregate"]
    count=0
    for z in records.values():
        for q in z["q"]:
            W=weights(q)
            assert W[0][0]+W[0][10]==1<<24
            count+=1
    assert count==162
    return {"pairs":len(points)**2,"decisions":steps,"readouts":count}
if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
