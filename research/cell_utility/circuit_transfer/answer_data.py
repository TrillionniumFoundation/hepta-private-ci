"""Read pinned public counts and retain only categorical evidence in memory."""
import gzip
from hashlib import sha1
import json
from pathlib import Path
from typing import NamedTuple
from answer_ranges import need,possible

HERE = Path(__file__).resolve().parent
RUNS = ("unedited","p10c","p25c","p50c")


class Batch(NamedTuple):
    questions: list
    records: list
    counts: list


def body(root,name,digest):
    p = Path(name)
    need(not p.is_absolute() and ".." not in p.parts)
    raw = (root/p).read_bytes()
    need(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==digest)
    return raw


def present(text):
    need(type(text) is str)
    return "</think>" in text and bool(text.rsplit("</think>",1)[1].strip())


def read(root,google):
    manifest = json.loads((HERE/"answer_sources.json").read_bytes())
    info = manifest["input"]
    data = [json.loads(t) for t in body(google,info["path"],info["sha"]).splitlines()]
    need(len(data)==len({x["key"] for x in data})==541)
    need(all(len(r["instruction_id_list"])==len(r["kwargs"])>0 for r in data))
    files = manifest["objects"].copy()
    def load(name):
        key = "exp8_math/"+name
        return body(root,key,files.pop(key))
    load("code/evaluate.py")  # identity only. No downloaded code runs.
    sampling = None
    batches = []
    for i in range(5):
        items = data[i::5]
        lines = ["ifeval_"+str(r["key"]) for r in items]
        weights = [len(r["instruction_id_list"]) for r in items]
        blocks,stats = [],[]
        for run in RUNS:
            path = f"eval/{run}/parts/ifeval_s{i}of5/"
            score = json.loads(load(path+"scores.json"))
            protocol = score["_protocol"]
            need(protocol["thinking"] is True and protocol["name"]=="think35")
            if sampling is None:
                sampling = protocol["sampling"]
            need(sampling==protocol["sampling"])
            row = score["ifeval"]
            need(row["samples"]==2 and row["shard"]==f"{i}/5")
            need(row["n_problems"]==len(lines) and row["total"]==2*len(lines))
            need(row["inst_total"]==sum(weights)*2)
            grades = json.loads(load(path+"ifeval_per_problem.json"))
            first = gzip.decompress(load(path+"ifeval_first_samples.jsonl.gz"))
            examples = [json.loads(t) for t in first.splitlines()]
            need([g["id"] for g in grades]==lines)
            need([v["id"] for v in examples]==lines[:20])
            visible = [present(v["text"]) for v in examples]+[None]*(len(lines)-20)
            hits = [tuple(g["correct"]) for g in grades]
            need(all(len(t)==2 and all(type(c) is int and c in (0,1) for c in t) for t in hits))
            need(sum(map(sum,hits))==row["ok"])
            facts = list(zip(hits,visible))
            for pair in facts:
                possible(sum(pair[0]),pair[1])
                need(not pair[0][0] or pair[1] is not False)
            blocks.append(facts)
            stats.append({k:row[k] for k in ("cut","ok","total","inst_total","inst_ok")})
        batches.append(Batch(weights,list(zip(*blocks)),stats))
    need(not files)
    return batches
