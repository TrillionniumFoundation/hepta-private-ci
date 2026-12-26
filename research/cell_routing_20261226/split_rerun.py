"""Build fresh private development tables and validate the public decision commitments."""
from pathlib import Path
from subprocess import run
import json
import os
import sys

from prefix import DOMAINS, HERE
from split_lock import documents, lock
from split_device import verify
from split_eval import evaluate
from split_check import check


def main(folder, work, driver):
    os.umask(0o077)
    work.mkdir(mode=0o700)
    results = {}
    for i in range(2):
        with (work/str(i)).open("xb") as out:
            run([sys.executable,"-B",str(HERE/"split_fit.py"),str(folder),str(work/f"fit{i}"),
                 str(i)],stdout=out,check=True)
    for name,body in documents(work/"0",work/"1"):
        with (work/name).open("x") as f:
            f.write(body)
    fixed = json.loads((HERE/"split_device.json").read_bytes())
    record = lock(work)
    for d in DOMAINS:
        v = record[d]
        evidence = [row for path in v["pruning"]["pages"] for row in json.loads((work/path).read_bytes())]
        verify(v,fixed["policy"][d],evidence)
    for d in DOMAINS:
        results[d] = evaluate(folder,d,record[d],work/"fit0",work)
        with (work/(d+".json")).open("rb") as src, (work/(d+".out")).open("xb") as dst:
            run([str(driver)],stdin=src,stdout=dst,check=True)
    target = work/"evaluation.json"
    target.write_text(json.dumps(results))
    return check(replay=(target,work))


if __name__ == "__main__":
    print(main(*(Path(p).resolve() for p in sys.argv[1:])))
