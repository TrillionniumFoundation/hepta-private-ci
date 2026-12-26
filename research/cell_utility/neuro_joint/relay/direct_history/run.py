"""Separate replay per method, including every rejected or deferred transmission."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_stream.protocol import schedule
from ..direct_stream.reference import panels
from ..model import check
from .lock import HERE,bind
from .system import COLUMNS,FIELDS,MODES,PRIMARY,evaluate


def panel(waves,reference,control):
    credits = []
    balance = 0
    for blocks,ref in zip(waves,reference["waves"],strict=True):
        bill = schedule(balance,blocks)
        check(bill==ref["bill"],"new rows only")
        balance = bill["balance"]
        credits.append(bill["credit"])
    results,timing = {},{}
    for name,cols in COLUMNS.items():
        for policy in ("all","other"):
            base = name+"_"+policy+"_"
            for fmt,(bits,limit) in MODES.items():
                key = base+fmt
                result,clock = evaluate(waves,credits,cols,policy=="other",bits,limit)
                if fmt.startswith("matched"):
                    original = results[base+"b32"]["ledger"]
                    for a,b in zip(result["ledger"],original,strict=True):
                        check(a[4:]==b[4:] and a[2]<=b[2],"matched budget")
                if policy=="other":
                    check(result["ledger"]==results[name+"_all_"+fmt]["ledger"],"paired policy")
                results[key],timing[key] = result,clock
    controls = {subset:control[subset] for subset in ("all","later")}
    return dict(variants=results,controls=controls),timing


def run(archive,*args):
    begin = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,frozen,old = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        data = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(data.keys()==frozen["panels"].keys()==old["panels"].keys() and len(data)==12,"roster")
        results,timing = {},{}
        for key,waves in data.items():
            results[key],timing[key] = panel(waves,frozen["panels"][key],old["panels"][key])
    clock = dict(total=perf_counter_ns()-begin,binding=bound-begin,projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,fields=FIELDS,primary=PRIMARY,panels=results)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
