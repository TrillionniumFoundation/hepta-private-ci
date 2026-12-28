"""Match the operator's acknowledgements to the worker's cost files and entire protocol streams."""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import json,sys
from lineage_source import check,digest,wire


def collect(folder,owner,start,end):
    messages=[json.loads(x) for x in owner.read_bytes().splitlines()]
    check(b"".join(map(wire,messages))==owner.read_bytes())
    ready,key,domain,slots,version=messages[0]
    check(ready=="ready" and version=="c372b70c277eb956569103bcfbb284ba2d1fc4ff240283de72322240c9caa6e5")
    check(slots==list(range(len(slots))) and end<=len(slots) and start<end)
    check(messages[-1][:2]==["done",key] and len(messages)==2+len(slots))
    check(folder.name==key)
    groups=[]
    for slot in range(start,end):
        msg,score,reference,elapsed=messages[slot+1]
        check(msg=="panel" and score["slot"]==slot)
        root=folder/str(slot)
        recorded=(root/"events.jsonl").read_bytes()
        events=[json.loads(x) for x in recorded.splitlines()]
        check(len(events)==30 and recorded==b"".join(map(wire,events)))
        cost=json.loads((root/"cost.json").read_bytes())
        check(reference==digest(cost) and (root/"cost.json").read_bytes()==wire(cost))
        check(cost["events"]==score["journal"]==sha256(recorded).hexdigest())
        log=(root/"panel.txt").read_bytes()
        xml=(root/"panel.xml").read_bytes()
        check(sha256(log).hexdigest()==cost["log"] and sha256(xml).hexdigest()==cost["xml"])
        [trial]=list(ET.fromstring(xml).iter("testcase"))
        name="learning_fit::cache::calendar_refresh_with_external_questions"
        check(trial.get("classname")=="codex-hepta-agentd::learning_runtime" and trial.get("name")==name)
        check(trial.get("time")==cost["time"] and not list(trial.iter("failure")) and not list(trial.iter("error")))
        check(log.count((name+" ... ok").encode())==3 and not list(trial.iter("skipped")))
        groups.append(dict(cost=cost,events=events))
    return dict(groups=groups,owner=sha256(owner.read_bytes()).hexdigest(),domain=domain,start=start)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(collect(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))))
