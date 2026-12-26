"""Export an A-only sample prefix and three action trees for the isolated host replay."""
import json
from pathlib import Path
import sys
from forest_live import encode
from sense_prepare import HERE,check,digest,dump,pin,put
from year_clock import read_past

B = "e49e3765f3422c44e79b438cf212fe7f738a78c1c8e5f88c70313b5e16762865"


def export(train,dest):
    file = HERE/"year_validate.json"
    check(digest(file)==B,"B")
    groups = json.loads(file.read_bytes())
    source = HERE/"year_data.json"
    check(digest(source)==groups["data"],"data")
    spec = json.loads(source.read_bytes())
    check(digest(train/"past")==spec["files"]["past"],"input")
    dest.mkdir(mode=0o700)
    ids = sorted(j for layer in spec["samples"] for j in layer)
    samples = [entry for entry in read_past(train/"past") if entry[0] in ids]
    check([s[0] for s in samples]==ids and len(ids)==6,"sample")
    put(dest/"year_prefix",dump(samples))
    models = {}
    for group in groups["decisions"]:
        key = group["selected"]
        receipt = HERE/("year_fit_"+key+".json")
        check(digest(receipt)==groups["report"][key]["ticket"],"binding")
        report = json.loads(receipt.read_bytes())
        image = train/"fit"/key
        check(digest(image)==report["checkpoint"],"training")
        data = encode(json.loads(image.read_bytes())["packed"])
        check(pin(data)==report["pack"]["code"],"tree")
        if key not in models:
            put(dest/("year_tree_"+key),data)
            models[key] = pin(data)
    return dict(code=digest(Path(__file__)),ids=ids,prefix=digest(dest/"year_prefix"),B=B,
                stack=groups["stack"],models=models)


if __name__=="__main__":
    print(json.dumps(export(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
