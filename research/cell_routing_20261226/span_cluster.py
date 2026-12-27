"""Audit the new physical frames and compare with independent projected scores."""
from pathlib import Path
import json
import sys

from collect_audit import combined,review
from collect_stats import ORDER,body,need
from span_inputs import fixtures
from span_study import pack


def publish(root,public,scored,dest):
    records = review(root,*fixtures(public))
    plans,audit = combined(records)
    half = json.loads(scored.read_bytes())
    for view,epoch in ORDER:
        prefix = "p31" if view=="terms" else "unit31"
        key = prefix+"_8_"+epoch
        need(half[key]==pack(plans["2_"+view+"_"+epoch]),"hardware and independent decisions")
    dest.mkdir(mode=0o700)
    for i,k in enumerate(("solo","pair","global")):
        (dest/f"span_{k}.json").write_bytes(body(records[4*i:4*i+4])+b"\n")
    (dest/"span_plans.json").write_bytes(body(plans)+b"\n")
    (dest/"span_cluster.json").write_bytes(body(audit)+b"\n")
    print(audit["clear"],audit["decisions"])


if __name__=="__main__":
    publish(*map(Path,sys.argv[1:]))
