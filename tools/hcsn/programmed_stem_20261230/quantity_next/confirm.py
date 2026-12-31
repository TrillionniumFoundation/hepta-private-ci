"""Recompute scores from the original fixed items, with an independent DP oracle bound."""
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from score import safe_read,submitted,verify_list,PHASE2,panel,P,need
from audit import en_check,zh_check,independent_value,ORIGINS


def best(sets,m):
    # A wrong reply is allowed even where a correct one exists.
    dp={0:0}
    for row in sets:
        updated=dp.copy()
        for delta in row:
            if delta==0:continue
            for k,v in dp.items():
                updated[k+1]=max(updated.get(k+1,-10**9),v+delta)
        dp=updated
    return max((v for k,v in dp.items() if k>=m),default=None)


def confirm(folder,directory,expected,results):
    verify_list(D/"PANEL.sha256",PHASE2)
    meta=panel()
    submitted(directory,expected,meta)
    report=json.loads(results.read_bytes())
    need(report["sealed"]==expected and report["primary"]==P["primary"])
    source={}
    for lang,info in ORIGINS.items():
        for f in info["blobs"]:
            key=f["sha"]
            data=safe_read(folder/(key+".src"),meta["source_data"][key]["sha256"])
            if lang=="en":
                need(not any(s in data.upper() for s in (b"<!DOCTYPE",b"<!ENTITY")))
                rows=ET.fromstring(data).findall(".//{*}exercise")
            else:rows=json.loads(data)["example"]
            source[key]=(lang,f["path"].endswith("_MCQs.json"),rows)
    text=json.loads(safe_read(folder/"questions.json",meta["projection"]["questions.json"]))
    labels=json.loads(safe_read(folder/"labels.json",meta["projection"]["labels.json"]))
    targets=[]
    index={"en":[],"zh":[]}
    for j,(q,r) in enumerate(zip(text,labels,strict=True)):
        lang,choice,raw=source[r["source"]]
        entry=raw[r["ordinal"]]
        body,y=en_check(entry) if lang=="en" else zh_check(entry,choice)
        need(q==body and str(y)==r["target"])
        index[lang].append(j)
        targets.append(y)
    seal=json.loads(safe_read(directory/"SEALED.json",expected))
    possible=[{0} for _ in targets]
    for arm in P["arms"]:
        pred=json.loads(safe_read(directory/(arm+".json"),seal["runs"][arm]["answer"]))
        outcomes=[0 if s is None else (1 if independent_value(s)==y else -4)
                  for s,y in zip(pred,targets,strict=True)]
        for row,delta in zip(possible,outcomes,strict=True):row.add(delta)
        for lang,ids in index.items():
            scores=[outcomes[i] for i in ids]
            attempts=len(ids)-scores.count(0)
            gate=len(ids)>=30 and 100*attempts>=15*len(ids) and sum(scores)>0
            r=report["scores"][arm]["by_language"][lang]
            need([r[k] for k in ("n","right","wrong","abstentions","issued","net","passed")]==
                 [len(ids),scores.count(1),scores.count(-4),scores.count(0),attempts,sum(scores),gate])
    bounds={}
    for lang,ids in index.items():
        k=0
        while k*100<15*len(ids):k+=1
        bounds[lang]=best([possible[i] for i in ids],k)
        need(bounds[lang]==report["hindsight_bounds_only"][lang]["upper_net_at_coverage"])
    return dict(rows=len(targets),single_predictions=len(P["arms"])*len(targets),
                by_language_checks=len(index)*len(P["arms"]),verified=True,
                best_net_with_optional_abstention_at_required_coverage=bounds)


if __name__=="__main__":
    if len(sys.argv)==1:
        need(best([{0,1,-4},{0,-4},{0}],2)==-3)
        need(best([{0,1,-4},{0,-4},{0}],3) is None)
        need(best([{0,1,-4},{0,-4},{0}],0)==1)
        out=dict(self_test=True)
    else:
        _,folder,directory,record,results=sys.argv
        out=confirm(Path(folder),Path(directory),record,Path(results))
    print(json.dumps(out,indent=2,sort_keys=True))
