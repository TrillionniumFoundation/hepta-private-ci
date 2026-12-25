"""Post-outcome mechanism checks on the exact same stream, never a new test."""
from collections import Counter
import sys

from forecast_audit import ref,U
from forecast_cold import vote
from read_audit import scores
from read_score import D,score
from room_data import check,encode
from site_data import read,HERE


def replay(rows,held,initial):
    loss=[0]*9
    for f,w,y,_,live,_,action,_ in rows:
        experts=scores(rows[0][0]*U if held else w,rows[0][1] if initial else w,w)
        q=vote(loss,experts)
        if held and initial:
            check(q==live and int(2*q>=U)==action,"actual route")
        if not held and not initial:
            check(q==(w+2)//4,"collapsed")
        yield q*4
        if y is not None:
            loss=[ref("update",a,p,y) for a,p in zip(loss,experts,strict=True)]


def stats(rows):
    arms={(i,j):list(replay(rows,i,j)) for i in (0,1) for j in (0,1)}
    for t,(f,w,y,_,live,c,b,reads) in enumerate(rows):
        r=Counter()
        for (i,j),qs in arms.items():
            code=f"{i}{j}"
            r["reads"+code]=1+int(int(2*qs[t]>=D)!=y)
            r["loss"+code]=(qs[t]-y*D)**2 if y is not None else 0
        r["verified"]=int(y is not None)
        r["latest_reads"]=1+int(int(2*w>=D)!=y)
        r["attempts"]=1
        if y is not None:
            gap=live*4-w
            r["squared"]=gap**2
            r["cross"]=2*gap*(w-y*D)
            r["latest_loss"]=(w-y*D)**2
            r["overrides"]=int(int(2*w>=D)!=b)
            r["good"]=int(int(2*w>=D)!=b and b==y)
            check(r["loss11"]-r["latest_loss"]==r["squared"]+r["cross"],"quadratic identity")
        partition="changed" if (rows[0][1]*2>=D)!=(w*2>=D) else "same"
        yield partition,r


def table(sub):
    # Counter.__add__ drops negative values, including a beneficial cross term.
    r=Counter()
    for item in sub:
        r.update(item)
    n=r["verified"]
    check(n>0,"empty group")
    result={k:r[k] for k in ("attempts","verified","overrides","good","latest_reads")}
    result["latest_brier"]=r["latest_loss"]/(D*D*n)
    result["decomposition"]={k:r[k]/(D*D*n) for k in ("squared","cross")}
    for kind,scale in [("reads",1),("loss",D*D*n)]:
        a,b,c,d=[r[kind+t] for t in ("00","10","01","11")]
        result[kind]={"replace_both":a/scale,"keep_sparse":b/scale,
                      "keep_first":c/scale,"keep_both":d/scale,
                      "sparse":(b-a+d-c)/(2*scale),"first":(c-a+d-b)/(2*scale),
                      "interaction":(d-b-c+a)/scale}
    return result


def diagnostic(doc):
    result=score(doc)
    rows=[item for record in doc["records"] for item in stats(record["rows"])]
    tables={k:table([r for tag,r in rows if tag==k or k=="all"]) for k in ("same","changed","all")}
    check(tables["all"]["loss"]["keep_both"]==result["methods"]["live"]["brier"] and
          tables["all"]["reads"]["keep_both"]==result["methods"]["live"]["reads"],"base")
    return dict(log=result["log"],posthoc=True,groups=tables)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnostic(read(HERE/"read_log.json"))))
