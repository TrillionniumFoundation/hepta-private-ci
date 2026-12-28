"""Secondary description. Count how many disputed answers would erase the observed gap."""
import sys
from lineage_source import wire,check
from reg123_freeze import file


def describe():
    report=file("score")
    truth=file("labels")["labels"]
    preds=file("frozen")["results"][192:]
    actions={**file("route")["actions"],**file("controls")["actions"]}
    a=actions["vote"]
    rows={}
    for k,b in actions.items():
        idx=[i for i,(u,v) in enumerate(zip(a,b,strict=True)) if u!=v]
        check(all(preds[i][0]!=preds[i][2] for i in idx))
        wins=sum(str(preds[i][2*int(a[i])])==truth[i] for i in idx)
        losses=len(idx)-wins
        net=wins-losses
        check([wins,losses,net]==report["total"]["pairs"][k])
        # Flipping one label in the winner's set removes two net correct answers.
        critical=(abs(net)+1)//2
        if critical:
            change=[i for i in idx if (str(preds[i][2*int(a[i])])==truth[i])==(net>0)]
            check(len(change)>=critical and abs(net)-2*critical<=0<abs(net)-2*(critical-1))
        rows[k]=[len(idx),wins,losses,net,critical]
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(wire(describe()))
