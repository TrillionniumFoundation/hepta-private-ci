"""Separate independent-build replication. Preserve and distinguish original receipts."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from hashlib import sha256


def check(ok, field):
    if not ok:
        raise ValueError(field)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def module(path, expected):
    check(digest(path)==expected, path.name)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def run(src, old, rebuilt_old, new, output):
    check(__debug__, "need Python assertions")
    runner = module(src/"qualify_range_v2.py", "267f40ec861390b44f2019262a3b6952eba4deafcd6a321beaa0771fb0f133e3")
    scalar = module(src/"qualify.py",runner.ORACLE_SHA)
    scalar.PROFILES = runner.PROFILES
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for binary in (old,rebuilt_old):
        states = []
        for i,profile in enumerate(scalar.PROFILES):
            request = " ".join([str(i)]+list(map(repr,profile))+["0.0","1:0.0"])+"\n"
            p = subprocess.run([binary.resolve()], input=request, text=True, timeout=3,
                               capture_output=True,check=False)
            check(p.returncode != 0 and "InvalidProfile" in p.stderr and not p.stdout,"old acceptance")
            states.append(dict(index=i,code=p.returncode,reason="InvalidProfile"))
        records.append(dict(binary=digest(binary),outcomes=states))
    report = scalar.qualify(new.resolve(),output)
    check(report["passed"] is True and len(records[0]["outcomes"])==8,"new admission")
    fingerprint = sha256(json.dumps([report["base_results"],report["derivative_results"]],
                                    sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    summary = {k:v for k,v in report.items() if k not in ("base_results","derivative_results")}
    print(json.dumps(dict(new=summary,old=records,inputs=digest(output/"INPUTS.json"),
                          numbers=fingerprint,source=runner.ORACLE_SHA,
                          protocol="independent rebuild, not frozen binary",training=False),
                     allow_nan=False,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:]))
