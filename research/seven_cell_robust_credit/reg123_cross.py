"""Independent vote and score calculation. No imports from the development implementation."""
import json
from pathlib import Path

def get(k):
    return json.loads(Path("reg123_"+k+".json").read_bytes())


def require(x):
    if not x:
        raise ValueError("cross check")


def main():
    t=get("frozen")["results"]
    calibration=get("ab")["labels"]
    expected=get("labels")["labels"]
    score=get("score")
    r={**get("route")["actions"],**get("controls")["actions"]}
    require(len(t)==1256 and len(expected)==1064 and len(calibration)==192)
    require(all(row[0]!=row[2] for row in t[:192]))
    ranks=[]
    for row in t:
        ranks.append([sum((row[col]>=z[col])+(row[col]>z[col]) for z in t[:192])//6 for col in (1,3)])
    groups=("amazon_cells","imdb","yelp")
    wins={k:[0,0,0] for k in r}
    calls=0
    cases=[]
    absolute_label_mismatches=0
    for j,raw in enumerate(t[192:]):
        d=(j>=343)+(j>=704)
        value=int(expected[j])
        p,x,q,y,miss,_,_=raw
        require(miss==0)
        if p!=q:
            votes=[0,0]
            absolute=[0,0]
            for i,(u,_,v,*_) in enumerate(t[:192]):
                delta=sum(map(abs,[a-b for a,b in zip(ranks[i],ranks[192+j],strict=True)]))
                use=int(calibration[i])
                z=65-delta-24*(v!=q)-8*(i//64!=d)
                # Votes follow a classifier. Realign old label polarity to the new item's two predictions.
                weight=8+(z*z if z>0 else 0)
                votes[use ^ v ^ q]+=weight
                absolute[use]+=weight
                calls+=1
            absolute_label_mismatches+=int((absolute[q]>absolute[p])!=(votes[q]>votes[p]))
            require(int(r["vote"][j])==int(votes[q]>votes[p]))
            if r["vote"][j]!=r["logistic"][j]:
                cases.append([j,d,int(votes[value]>votes[1-value] or (votes[0]==votes[1] and value==p))])
        for key,actions in r.items():
            wins[key][d]+=int((p if actions[j]=="0" else q)==value)
    for key,w in wins.items():
        require(sum(w)==score["total"]["all_hits"][key])
        require(w==[score["domains"][g]["all_hits"][key] for g in groups])
    require(calls==get("route")["pairs"])
    require(len(cases)==11 and sum(z[-1] for z in cases)==5)
    return dict(negative_control_differences=absolute_label_mismatches,calls=calls,counts=wins,logistic_differences=cases)


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
