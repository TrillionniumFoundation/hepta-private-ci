"""Write with the published preimage and reopen with the candidate in a new process."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from hepta_cells.component_types import Budget, Partition, digest
from hepta_cells.lifecycle import CellOwner
from hepta_cells.numeric_choice import MeasurementDomain,MeasurementInterval,REQUEST_SCHEMA
from hepta_cells.priced_choice import PricedIntervalChoiceCell,ValuePrior,ReadPrice

mode, place = sys.argv[1], Path(sys.argv[2])
domain=MeasurementDomain(digest("compat-data"),"counter","ticks",1)
points=tuple((v,1+v%17) for v in range(64))
prior=ValuePrior(domain,digest("original-training-source"),points)
cell=PricedIntervalChoiceCell(domain,digest("common-operator"),prior,ReadPrice(1,5))
partition=Partition("principal","agent","priced","cold")
req={"schema":REQUEST_SCHEMA,"direction":"higher","observations":[MeasurementInterval("a",30,30).record(domain),MeasurementInterval("b",0,63).record(domain)]}
o=CellOwner(place/"owner.sqlite")
try:
    if mode=="before":
        o.create(partition,cell,budget=Budget(max_work_units=100),total_work_units=500)
        r=o.step(partition,cell,"request",req)
        assert r["status"]=="committed" and r["state_applied"] and r["work_units"]==66
        record={"pid":os.getpid(),"prior_record":asdict(prior),"identity":cell.identity.digest,"receipt":r,"frontier":o.status(partition)}
    elif mode=="after":
        prev=json.loads((place/"before.json").read_text())
        assert prev["pid"]!=os.getpid() and cell.identity.digest==prev["identity"]
        assert json.loads(json.dumps(asdict(prior)))==prev["prior_record"]
        assert o.status(partition)==prev["frontier"]
        replay=o.step(partition,cell,"request",req)
        assert replay==prev["receipt"] and o.status(partition)==prev["frontier"]
        fresh=o.step(partition,cell,"fresh",req)
        assert fresh["status"]=="committed" and fresh["state_applied"] and fresh["output"]==replay["output"] and fresh["work_units"]==66
        now=o.status(partition)
        assert now["sequence"]==prev["frontier"]["sequence"]+1 and now["remaining_work_units"]==prev["frontier"]["remaining_work_units"]-66
        record={"pid":os.getpid(),"prior_record_unchanged":True,"identity":cell.identity.digest,"receipt_replayed_byte_values":replay,
                "fresh_receipt":fresh,"frontier":now}
    else:raise ValueError(mode)
finally:o.close()
(place/(mode+".json")).write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
