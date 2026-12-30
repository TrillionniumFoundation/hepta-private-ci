"""Repeat all 126 live probe programs and recheck the empirical bound."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import validate
from isolate import launch,check,HERE
from minimal import audit

if __name__=="__main__":
    validate()
    trial=launch("probe")
    check(json.loads((HERE/"SEARCH.json").read_bytes())==trial,"probe corpus changed")
    print(json.dumps(audit(),indent=2,sort_keys=True))
