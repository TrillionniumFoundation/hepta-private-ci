"""Validate the real executable's two synthetic communication checks independently."""
from pathlib import Path
import json
import sys
from sample_calendar import check,wire
from sample_contract import synthetic
from sample_review import audit


def read(file,ix):
    payload=json.loads(Path(file).read_bytes())
    rec=payload["controller"]
    check(rec["ix"]==ix and rec["program"]=="codex_hepta_agentd-4fea2822e538115e")
    result=audit(rec,payload["actor"].encode(),payload["scorer"].encode(),synthetic(ix))
    check(len(result["rows"])==len(synthetic(ix)))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire([read(p,ix) for p,ix in zip(sys.argv[1:],(4,3),strict=True)]))
