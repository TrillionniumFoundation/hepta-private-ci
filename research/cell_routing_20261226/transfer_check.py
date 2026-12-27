"""A no-GPU public check of the 19 outcomes and their alignment, including exact lexical replay."""
from itertools import product
import json

from open_decoder import BASE,body,require
from transfer_fit import compare,labels
from transfer_inputs import data,dictionary,digest,report
from transfer_tools import audit


def read(name):
    return json.loads((BASE/name).read_bytes())


def verify(profiles,tools):
    items = data()
    z = dictionary(items)
    manifest = report(z,items)
    require(manifest==profiles["source"]==read("transfer_catalog.json"),"features")
    reference,checks = compare(z,labels(items[:64]))
    exact = audit(items[64:],reference)
    for key in ("loss","pass_rule"):
        require(exact[key]==tools[key],"decision")
    for k,row in exact["results"].items():
        require(row=={a:b for a,b in tools["results"][k].items() if a!="sdk"} and
                exact["paired"][k]==tools["paired"][k],"unscaled decisions")
    require(checks==profiles["raw"] and profiles["plan"]==tools["plan"],"methods")
    tags = ("text","s_last","q_last","s_span","q_span","both_span","s_plain","q_plain")
    backends = {tag+"_"+method for tag,method in product(tags,("ridge","bp"))}
    require(backends==set(profiles["timing"]) and
            set(tools["results"])==set(tools["paired"])==backends|set(reference),"variant list")
    for name,record in profiles["hidden"].items():
        require(name==record["key"] and record["suite"]==manifest["ordered"] and
                record["width"]=={"q":1024,"s":960}[name] and len(record["spans"])==4,"shapes")
    require(set(profiles["hidden"])=={"s","q"},"both models")
    total = 0
    for key,result in tools["results"].items():
        x = result["overall"]
        require(sum(tools["paired"][key])==512 and x[:3]==result["sdk"] and
                (x[0],x[-1])==(512,2880),"observations")
        by = result["by"]
        require(set(by)==set(manifest["groups"]) and all((v[0],v[7])==(64,360) for v in by.values())
                and [sum(a) for a in zip(*by.values(),strict=True)]==x,"coverage")
        baseline = ("raw_63" if key.startswith("raw_") else "text_"+key.split("_")[-1])
        other = tools["results"][baseline]["overall"]
        wins,losses,tie,neither = tools["paired"][key]
        require(wins+tie==x[1] and losses+tie==other[1],"paired")
        if key.startswith(("raw_","text_")):
            require(x[6]<=manifest["all"][-1] and by["zh"][-2]<=24,"collision bound")
        total += x[0]
    return dict(episodes=total,plan=profiles["plan"],gate=tools["pass_rule"])


if __name__=="__main__":
    print(body(verify(read("transfer_profiles.json"),read("transfer_tools.json"))).decode())
