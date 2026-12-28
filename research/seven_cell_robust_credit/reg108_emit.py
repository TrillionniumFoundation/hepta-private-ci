"""Run only after publishing and re-reading all the frozen prediction files."""
from reg108_split import split
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire

def emit():
    clock=json.loads(Path("reg108_clock.json").read_bytes())
    check(digest(clock)=="3e509a5f20656ab8329974edbf502a16e7a927ebb208b83152b92c4d4dbc30d5")
    check(len(clock)==12)
    for k,v in clock.items():
        raw=Path("reg108_"+k+".json").read_bytes()
        check(v["exit"]==0 and len(raw)==v["size"] and digest(json.loads(raw))==v["sha"])
    masked,labels=split()
    check(wire(masked)==Path("reg108_mask.json").read_bytes())
    check(digest(labels)==masked["seal"])
    sys.stdout.buffer.write(wire(labels))


if __name__=="__main__":
    emit()
