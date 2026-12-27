"""Obtain distinct IEO intensity references using V9's verified decoder on site."""
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LEVELS = ("LO","MD","HI")


def suffixes(e):
    return ("XX",) if e=="NEU" else LEVELS


def main():
    if not __debug__:
        raise RuntimeError("enable checks")
    if len(sys.argv)!=2:
        raise ValueError("supply a new directory")
    src = Path(__file__).resolve().parents[2]/"v9"/"acquire.py"
    spec = importlib.util.spec_from_file_location("decoder",src)
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    decoder.words = ["IEO"]
    keys = [f"{actor}_IEO_{e}_{suffix}" for actor in range(1001,1092)
            for e in decoder.emos for suffix in suffixes(e)]
    listed = [k for k in keys if k in decoder.rows]
    if len(listed)<len(keys)*.9:
        raise ValueError("check IEO suffixes against source")
    with ThreadPoolExecutor(3) as workers:
        result = list(workers.map(decoder.task,listed))
    decoder.collect(listed)
    failed = [key for key,res in zip(listed,result,strict=True) if res!="new"]
    (decoder.D/"missing.json").write_text(json.dumps(failed))
    print(json.dumps(dict(requested=len(keys),listed=len(listed),
                          failed=len(failed),retries=len(decoder.errors))))


if __name__=="__main__":
    main()
