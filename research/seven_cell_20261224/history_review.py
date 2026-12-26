"""Verify source partitions, overlap accounting, locked requirements and frontier bounds."""
import json
from history_fit import HERE,key_inputs,check,digest,read


def run():
    score=read(HERE/"history_scores.json")
    lock=read(HERE/"history_lock.json")
    base=read(HERE/"repeat_scores.json")
    check(lock["inputs"]==key_inputs(lock["inputs"]) and
          score["lock"]==digest((HERE/"history_lock.json").read_bytes()),"fit")
    scopes={}
    for name,panel in score["domains"].items():
        scopes[name]={}
        for k,record in panel.items():
            total=record["total"]
            partition=record["sources"]
            check(set(partition)==({"gpt","claude"} if k=="reference" else {"o4"}),"roster")
            for col in ("steps","multi"):
                check(total[col]==sum(t[col] for t in partition.values()),"sources")
            check(total["owners"]==({"airline":17,"retail":38}[name]),"all held out")
            for a,arm in total["arms"].items():
                for col in ("proposed","hits","errors","false","incorrect_multi","first"):
                    check(arm[col]==sum(t["arms"][a][col] for t in partition.values()),"conservation")
                    if a=="combined":
                        check(arm[col]==sum(total["arms"][j][col] for j in ("existing","additional")),
                              "priority")
                check(arm["proposed"]==arm["hits"]+arm["errors"] and
                      arm["errors"]==arm["false"]+arm["incorrect_multi"] and
                      arm["first"]<=arm["hits"]<=total["multi"],"denominators")
            arms=total["arms"]
            if k=="reference":
                ref=base["domains"][name]["proposals"]["models"]["direct"]["exact"]
                check(arms["existing"]["proposed"]==ref==arms["existing"]["hits"],"old hits retained")
            add=arms["additional"]
            check(add["proposed"]+total["overlap"].get("total",0)==arms["trained"]["proposed"],
                  "overlap")
            check(arms["immediate"]["proposed"]<=arms["live"]["proposed"]<=arms["any_history"]["proposed"],
                  "nested lists")
            for j in ("0","1"):
                edge=total["delta_frontier"][j]
                check(edge["errors"]<=int(j) and (add["errors"]>int(j) or add["hits"]<=edge["hits"]),
                      "frontier")
            scopes[name][k]=dict(won=add["hits"]>0,clean=add["errors"]==0,
                                 positive_examples=total["multi"]>0)
    ref=[r["reference"] for r in scopes.values()]
    ext=[r["transfer"] for r in scopes.values()]
    return dict(reference=all(r["won"] and r["clean"] for r in ref),
                transfer=all(r["clean"] for r in ext) and any(r["won"] for r in ext),by_domain=scopes)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
