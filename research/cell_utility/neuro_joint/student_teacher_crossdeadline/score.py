"""No fitting. Reweight the committed policies against their actual archive successors."""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
from itertools import product
from time import process_time_ns, perf_counter_ns
import json
import sys
import numpy as np

from .actions import MODES, HERE, digest, require
from .pair import ANCHOR, split
from .utility import cell, compact, COLUMNS, EXTRA

TEACHERS = ("gpt","claude","o4")
FIELDS = ("positive", "beats_confirmed", "strict_margin", "per_task", "hard", "recover")
STAGES = (3,5)


def stable(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"), default=str).encode()


def display(v):
    if type(v) is F:
        return round(float(v),10)
    if type(v) is dict:
        return {k:display(x) for k,x in v.items()}
    if type(v) in (tuple,list):
        return [display(x) for x in v]
    return v


def read(path):
    info = json.loads((HERE/"pair.json").read_bytes())
    require(digest(ANCHOR)==info["anchor"] and digest(path)==info["summary"])
    for name, stamp in info["files"].items():
        require(digest(HERE/name)==stamp)
    table = {}
    with path.open("rb") as source:
        require(source.read(4) == b"FEE1")
        for item in info["blocks"]:
            name = (item["mode"],item["teacher"],item["intent"])
            count = item["tasks"]
            raw = np.frombuffer(source.read(count*9*4*7*4),dtype="<u4")
            require(name not in table)
            table[name] = raw.reshape(count,9,4,7).astype(np.int64)
        require(len(table)==18 and not source.read(1))
    return table


def compare(benchmark, row, stage):
    require(row["opportunities"] == benchmark["steps"])
    require(row["target"] == [468*v for v in benchmark["labels"]])
    if stage == 5:
        bank = benchmark["metrics"]["ART/three/pure"]
        ctrl = row["cold"]
        observed = (*ctrl[:2],*[F(x,468) for x in ctrl[2:5]],*ctrl[5:])
        require(display(observed) == [bank[i] for i in (0,2,3,4,5,7,8,10,12,13,14)])


def evaluate(entries):
    # Every d interval starts at zero and excludes zero. Finite intersection
    # of accepted intervals is nonempty exactly when all are nonempty.
    tests = []
    for p in range(64):
        total = [0]*len(FIELDS)
        for record, stage in entries:
            choice = record["choices"][compact(p,stage)]
            checks = (choice[0]>0,choice[0]>record["confirmed"][0],choice[12]>0,
                      choice[8]==0,choice[13],choice[16])
            total = [s+int(v) for s,v in zip(total, checks, strict=True)]
        tests.append(total)
    return tests


def report(path):
    table = read(path)
    anchor = json.loads(ANCHOR.read_bytes())["results"]
    result = {}
    for mode in MODES:
        entries = []
        cells = {}
        for teacher in TEACHERS:
            rows = {intent:table[mode,teacher,intent] for intent in split.INTENTS}
            rows["all"] = np.concatenate(list(rows.values()))
            for (intent, data), stage in product(rows.items(),STAGES):
                record = cell(data,stage)
                compare(anchor[mode]["studies"][teacher][intent], record,stage)
                cells[f"{teacher}/{intent}/{stage}"] = record
                if intent!="all":
                    entries.append((record,stage))
        require(len(entries)==18)
        tests = {str(s):evaluate([(x,q) for x,q in entries if q==s]) for s in STAGES}
        tests["both"] = evaluate(entries)
        result[mode] = dict(cells=cells, tests=tests)
    files = {k:digest(HERE/k) for k in ("pair.json","pair_main.py","utility.py","score.py","test_score.py")}
    return dict(columns=COLUMNS+EXTRA, tests=FIELDS, grants={str(stage):[
                compact(p,stage) for p in range(64)] for stage in STAGES},
                files=files, exact=sha256(stable(result)).hexdigest(), results=display(result))


if __name__ == "__main__":
    require(len(sys.argv)==3)
    cpu,wall = process_time_ns(), perf_counter_ns()
    data = report(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(stable(data).decode())
