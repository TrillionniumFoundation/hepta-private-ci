import gzip,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
P=F(1,1000000)
def load(folder,name):
    return json.loads(gzip.decompress((folder/name).read_bytes()))
def moves(position):
    a,b=divmod(position,5)
    return [5*x+y for x,y in itertools.product(range(5),repeat=2)
            if ((x==a)^(y==b)) and abs(x-a)+abs(y-b) in (1,2)]
def run(folder):
    g=load(folder,"editor-complete-grid.json.gz")
    e=load(folder,"editor-expectations.json.gz")
    results=[]
    for ci,tab in enumerate(g["tables"]):
        row=[tab[str(i)] for i in range(25)]
        work=[x[0]+x[1] for x in row]
        score=[x[2]+1.e-6*w for x,w in zip(row,work)]
        mse=[F.from_float(x[3]) for x in row]
        for si,s in enumerate((14,22)):
            records=[(s,work[s],())]
            no=mse[s]+P*row[s][0]
            for h in (1,2,3):
                nxt=[]
                for curr,paid,path in records:
                    for y in moves(curr):
                        end=y if score[y]<score[curr] else curr
                        nxt.append((end,paid+work[y],path+(y,)))
                records=nxt
                end,paid,path=min(records,key=lambda it:(mse[it[0]]+P*it[1],it[1],it[2]))
                lo=min(mse)+P*(work[s]+h*min(work))
                optimal=mse[end]+P*paid
                assert lo<=optimal
                if h==3:
                    scale=e["cases"][ci]["mse_scale"];D=e["uniform_paths"]
                    for values in e["cases"][ci]["by_editor"]:
                        n,w=values[si]
                        assert optimal<=F(n,scale*D)+P*F(w,D)
                results.append(dict(case=ci,start=s,h=h,legal_leaves=len(records),chosen_path=path,
                  final=end,paid=paid,mse=float(mse[end]),oracle_J=float(optimal),
                  loose_bound=float(lo),no_edit_J=float(no),oracle_minus_no=float(optimal-no),
                  oracle_minus_no_exact=str(optimal-no),loose_minus_no_exact=str(lo-no)))
    assert sum(r["legal_leaves"] for r in results)<=56064
    summary=[]
    for h in (1,2,3):
        group=[r for r in results if r["h"]==h]
        diff=[F(r["oracle_minus_no_exact"]) for r in group]
        loose=[F(r["loose_minus_no_exact"]) for r in group]
        summary.append(dict(h=h,rows=len(group),legal_nodes=sum(r["legal_leaves"] for r in group),
             mean_J=sum(r["oracle_J"] for r in group)/len(group),mean_delta_J=float(sum(diff)/len(group)),
             mean_loose_delta_J=float(sum(loose)/len(group)),better=sum(x<0 for x in diff),tied=sum(x==0 for x in diff)))
    print(json.dumps(dict(summary=summary,rows=results,new_fits=0),indent=2,sort_keys=True))
if __name__=="__main__":run(Path(sys.argv[1]))
