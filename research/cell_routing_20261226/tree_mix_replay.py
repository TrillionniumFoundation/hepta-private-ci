"""Verify all non-timing outputs before pairing replicated scores with a pinned manifest."""
import json
from pathlib import Path
import sys
from suffix_inputs import check,sha,body
from tree_native_trial import PRIOR
from tree_mix_resample import PIN


def stable(obj,old):
    # A timing at a different level is a schema change, not an ignored field.
    if old:
        fields = ("common_cells_graph_ns","pool_graph_ns","fit_ns","verify_ns","score_ns")
        records = obj["records"]
    else:
        fields = ("score_ns",)
        elapsed = obj.pop("elapsed_ns")
        check(type(elapsed) is int and elapsed>0,"elapsed")
        records = obj["stages"]
    for entry in records:
        for k in fields:
            t = entry.pop(k)
            check(type(t) is int and t>=0,k)
    return body(obj)


def main(raw,lock,folder,out):
    raw,lock,folder,out = map(Path,(raw,lock,folder,out))
    data = lock.read_bytes()
    frozen = sha(data)
    check(frozen in (PRIOR,PIN),"manifest pin")
    old = frozen==PRIOR
    name = "run.json" if old else "tree_mixture.json"
    check(raw.resolve()==(folder/name).resolve(),"score directory")
    actual = raw.read_bytes()
    check(body(json.loads(actual))==actual,"canonical replication")
    check(stable(json.loads(data),old)==stable(json.loads(actual),old),"non-timing fields")
    manifest = json.loads(data)
    if old:
        pairs = [(v["size"],v["arm"],v["score_digest"]) for v in manifest["records"]]
    else:
        pairs = [(v["size"],a,d[0]) for v in manifest["stages"] for a,d in v["outputs"].items()]
    scores = {}
    for size,arm,digest in pairs:
        label = f"{size}-{arm}.bin"
        rec = (folder/label).read_bytes()
        check(sha(rec)==digest and label not in scores,"mismatched score")
        scores[label] = rec
    out.mkdir()
    for label,rec in scores.items():
        with (out/label).open("xb") as f:
            f.write(rec)
    with (out/name).open("xb") as f:
        f.write(data)
    with (out/"replication.json").open("xb") as f:
        f.write(actual)
    print(frozen,sha(actual),len(scores))


if __name__=="__main__":
    main(*sys.argv[1:])
