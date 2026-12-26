"""Read only purchased packets; first-turn and zero-order consumers never receive a write."""
import json
from pathlib import Path
import sys
from dialogue_text import router,load_readout,predict
from dialogue_credit import model
from dialogue_source import check,digest,dump,put,read


def answer(models,free,orders,folder,route,packet,dest):
    manifest=json.loads(route.read_bytes())
    invoice=json.loads(packet.read_bytes())
    name=invoice["arm"]
    path=folder/"packets"
    command=orders/(name+".bin")
    check(invoice["ticket"]==digest(route) and digest(command)==manifest["orders"][name],"issued before delivery")
    check(invoice["payload"]==digest(path) and invoice["bytes"]==path.stat().st_size,"payload")
    check(digest(free/"turns")==manifest["free"] and digest(free/"schema.json")==manifest["schema"],"same free data")
    check(digest(orders/"proposals")==manifest["sha"],"frozen free proposals")
    metadata=model()
    lookup,_=router(models,metadata)
    schema=json.loads((free/"schema.json").read_bytes())
    actions=[]
    queries=[]
    contexts=[]
    vector=command.read_bytes()
    with path.open("rb") as f:
        for take,user,base in zip(vector,read(free/"turns"),read(orders/"proposals"),strict=True):
            check(take in (0,1) and user[0]==base[0],"event")
            if not take:
                actions.append(base[1])
                continue
            context=json.loads(f.readline())
            check(0<len(context)==min(3,user[3]*2),"history time")
            queries.append(user)
            contexts.append(context)
            actions.append(None)
        check(not f.read(1) and len(queries)==invoice["orders"],"scope")
    if queries:
        _,proposals=predict(load_readout(models,"paid",metadata),queries,contexts,schema,lookup)
        for row,p in zip(queries,proposals,strict=True):
            actions[row[0]]=p
    check(None not in actions,"complete")
    put(dest,b"".join(dump([i,m]) for i,m in enumerate(actions)))
    return dict(arm=name,invoices=digest(packet),answers=digest(dest),positions=len(actions),source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(answer(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
