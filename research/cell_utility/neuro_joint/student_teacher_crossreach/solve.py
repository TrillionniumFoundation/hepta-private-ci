"""Certificate pipeline. Do not serialize or deploy the post hoc gates."""
from collections import Counter
from hashlib import sha256
from time import process_time_ns, perf_counter_ns
from pathlib import Path
from fractions import Fraction
import sys
import json

from .ledger import OLD, SEALED, HERE, source, digest, require
from .optimal import certificate, weighted

FIELDS = ("full", "macro_max", "safe", "lower", "upper", "method",
          "remaining", "op_hits", "handoff_hits", "false_alerts")


def pack(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),default=str).encode()


def fmt(value):
    return round(float(value),10) if type(value) is Fraction else value


def prior(old,tag,values):
    if tag.startswith("hard"):
        compared = old["choices"][int(tag[4:])]
    elif tag in ("cold","confirmed","unrestricted"):
        compared = old["always" if tag=="unrestricted" else tag]
    else:
        return
    require(values[0]==compared[0] and values[7:]==compared[2:5])


def run(repo, ledger, support, proof):
    data = source(repo,ledger,support)
    controls = json.loads(OLD.read_bytes())["results"]
    count = {m:Counter() for m in controls}
    tables = {m:{} for m in controls}
    exact = sha256()
    with proof.open("xb") as witness:
        for mode,key,case,bank in data:
            weights = weighted(case)
            cells = {}
            for rule,cap in bank.items():
                score,record = certificate(case,weights,cap)
                line = pack([mode,key,rule,score,record])+b"\n"
                exact.update(line)
                witness.write(line)
                cells[rule] = [fmt(v) for v in score]
                if not key.startswith("shared/"):
                    prior(controls[mode]["cells"][key],rule,cells[rule])
                count[mode][score[5]]+=1
            tables[mode][key] = cells
    require(digest(proof)==exact.hexdigest())
    return dict(inputs={"support":digest(SEALED),"previous":digest(OLD)},
                files={f:digest(HERE/f) for f in ("ledger.py","optimal.py","solve.py","test_optimal.py")},
                exact=exact.hexdigest(),fields=FIELDS,counters=count,tables=tables)


if __name__=="__main__":
    require(len(sys.argv)==6)
    start = process_time_ns(),perf_counter_ns()
    result=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])),file=out)
    print(pack(result).decode())
