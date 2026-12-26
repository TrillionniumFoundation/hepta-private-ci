"""Recheck anonymized threshold constraints using the qualified HIA v8 kernel."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory

LIMIT = 23552


def solve(rows, ray, kernel):
    active = [(i,-1,n-1) for i,(n,safe) in enumerate(rows) if not safe]
    fixes = [(i,1,-n) for i,(n,safe) in enumerate(rows) if safe]
    origin = [("origin",0,0)]
    feasible = ray.solve(origin+active,LIMIT,kernel)
    cap = feasible["bounds"][1]
    possible = [row for row in fixes if -row[2] <= cap]
    chosen = ray.solve(origin+active+possible,LIMIT,kernel)
    complete = ray.solve(origin+active+fixes,LIMIT,kernel)
    return dict(rows=len(rows),protected=len(active),safe=len(fixes),cap=cap,
                switchable=len(possible),step=chosen["bounds"][0],chosen=chosen,all_safe=complete)


def main():
    if len(sys.argv)!=4:
        raise SystemExit("bridge.py native_dir thresholds.json hepta_dir")
    base=Path(sys.argv[1]).resolve()
    sys.path.insert(0,str(base))
    import ray
    import qualify
    assert qualify.digest(base/"ray.hia")==qualify.SOURCE
    inputs=Path(sys.argv[2]).read_bytes()
    rows=json.loads(inputs)
    with TemporaryDirectory(prefix="e6-shared-") as tmp:
        library, core = qualify.build(Path(sys.argv[3]),Path(tmp))
        records = []
        def kernel(*args):
            value = library.wsp_intersect(*args)
            records.append([args,value])
            return value
        res = solve(rows,ray,kernel)
        assert res == solve(rows,ray,ray.intersect)
        print(json.dumps(dict(result=res, rows_sha256=sha256(inputs).hexdigest(),
                   calls=len(records), trace_sha256=sha256(qualify.canonical(records)).hexdigest(),
                   core_sha256=core, elf_sha256=qualify.SHARED, consumed_production=False,
                   source_sha256=qualify.digest(Path(__file__))),sort_keys=True))


if __name__=="__main__":
    main()
