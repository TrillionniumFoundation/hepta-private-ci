"""Rebuild admission with augmented QR, recount outcomes, test row-wise headroom."""
from pathlib import Path
from itertools import product
import json
import sys
import numpy as np

from extend_source import panel as official
from ladder_predict import read
from massive_data import checked
from massive_panel import body, digest, require
from reserve_source import prepare
from support_ladder import select

SCORES = "e2628647c198b90c71d4bf75942f39727f366e49fedef7d5c90119eaab0466df"
COMMIT = "a5bc93dccaa23df0675cbf6d071a6a7666ba3b52aa989fa139280234cbf272fc"


def qr(x,y,z,n):
    # [X Y] with I regularization, response columns last
    center = x.sum(0)/len(x)
    def normalized(q):
        r = q-center
        return r / np.sqrt((r*r).sum(1))[:,None]
    k = x.shape[1]
    left = np.vstack([normalized(x),np.eye(k)])
    right = np.vstack([np.eye(n)[y],np.zeros((k,n))])
    r = np.linalg.qr(np.hstack([left,right]), mode="r")
    w = np.linalg.solve(r[:k,:k],r[:k,k:])
    return normalized(z)@w


def assess(table, labels, menu, threshold, reference, tag):
    raw = []
    for row,y,m in zip(table,labels,menu,strict=True):
        old = np.array(row["old"])
        ids = row["ids"]
        acts = m[np.array(row["answers"])]
        known = y>=0
        local = np.isin(y,m)
        require(len(ids)==len(y) and len(set(ids))==len(ids), "dimensions")
        selected = np.zeros_like(old)
        selected[np.array(row["take"][:threshold],dtype=int)] = True
        require(not np.any(old & selected), "overlap")
        hits = acts==y[:,None]
        require(np.array_equal(acts[:,3],np.where(acts[:,1]==acts[:,2],acts[:,2],acts[:,0])),
                "head tie")
        hits = np.column_stack((hits,hits.any(1)))
        group = []
        for hit in hits.T:
            outcomes = np.column_stack([hit,local & ~hit,known & ~local,~known])
            require(np.all(outcomes.sum(1)==1),"partition")
            group.append([outcomes[old|selected].sum(0),outcomes[selected].sum(0),
                          outcomes[old].sum(0)])
        raw.append(group)
    totals = np.asarray(raw)
    base_now = totals[:,0:2,2,:]
    base = base_now if reference is None else reference
    if tag is not None:
        for h in range(5):
            r = tag[str(h)+"_"+str(threshold)]
            actual = totals[:,h,0,:]
            added = totals[:,h,1,:]
            require(r["domains"]==actual.tolist() and r["additions"]==added.tolist() and
                    r["total"]==actual.sum(0).tolist() and r["gains"]==added.sum(0).tolist(),
                    "scores")
            for i,ref in enumerate((base,base_now)):
                good = ((actual[:,None,0] > ref[:,:,0]) &
                        (actual[:,None,1:] <= ref[:,:,1:]).all(axis=2)).all(axis=1)
                require(good.tolist()==r["passed"][i] and int(good.sum())==r["joint"][i],
                        "joint")
    return base_now


def run(src, location, results, *args):
    record = checked(Path(results), SCORES)
    plan = checked(Path(location) / "ladder_actions.json", COMMIT)
    q, extra, labels, panels, gates = read(*map(Path,args))
    _, support = select(Path(src))
    meta = checked(Path(args[-1]) / "support_ladder.json", plan["source"])
    require(all(meta[k]==v for k,v in support.items()),"additional rows")
    _, ground, _ = prepare(Path(src))
    _, large, _ = official(Path(src))
    y_all = [ground["val"],ground["test"],large]
    require(np.array_equal(q["menu"],ground["menu"]) and
            np.array_equal(q["y"],ground["y"]),"support order")
    reference = {}
    count = offers = comparisons = 0
    profile = {}
    for level in plan["levels"]:
        key = str(level)
        tables = json.loads((Path(location)/(key+".json")).read_bytes())
        require(digest(tables)==plan["masks"][key],"predictions")
        k = 150*(level-12)
        x,y = np.vstack((q["x"],extra[:k])),np.r_[q["y"],labels[:k]]
        all_z = np.vstack(panels)
        scores = qr(x,y,all_z,150)
        profile[key] = {}
        for j,m in enumerate(q["menu"]):
            idx = np.flatnonzero(np.isin(y,m))
            target = (y[idx,None]==m).argmax(1)
            local = qr(x[idx],target,all_z,15).argmax(1)
            count += 1
            offset = 0
            for nm,panel,gate in zip(plan["panels"],panels,gates,strict=True):
                row = tables[nm][j]
                ids,old = gate[j]
                require(row["ids"]==ids.tolist() and row["old"]==old.tolist(),"gates")
                rank = []
                for i,rid in enumerate(ids):
                    answers = row["answers"][i]
                    require(answers[2]==int(local[offset+rid]),"domain QR")
                    if not old[i]:
                        col = scores[offset+rid]
                        u,v = sorted(range(150),key=lambda a:-col[a])[:2]
                        if u == int(m[answers[3]]):
                            rank.append((col[v]-col[u],int(rid),i))
                    offers += 1
                require(row["take"]==[i for v,r,i in sorted(rank)[:3]] and
                        len(rank)==row["eligible"],"global QR")
                offset += len(panel)
        for nm,truth in zip(plan["panels"],y_all,strict=True):
            g = tables[nm]
            labels_by_group = [truth[r["ids"]] for r in g]
            for c in (0,1,3):
                b = assess(g,labels_by_group,q["menu"],c,reference.get(nm),record["panels"][nm][key])
                if level==12:
                    reference[nm] = b
                comparisons += 10*5*2
            current = record["panels"][nm][key]
            profile[key][nm] = [current[f"{i}_1"]["joint"] for i in (3,4)]
    return dict(scores=SCORES,outputs=COMMIT,qr=count+4,row_actions=offers,
                domain_decisions=comparisons,majority_and_ceiling=profile)


if __name__ == "__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
