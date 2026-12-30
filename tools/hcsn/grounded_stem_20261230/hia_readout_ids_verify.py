"""Standard-library cross-check of the address-only V9 replay against both earlier arms."""
from copy import deepcopy
from pathlib import Path
import json
if __package__:
    from . import hia_readout_verify as prev
else:
    import hia_readout_verify as prev

HERE=Path(__file__).resolve().parent
need=prev.need


def audit(d):
    prior=json.loads((HERE/"hia_readout_results.json").read_bytes())
    controls=json.loads((HERE/"hia_readout_controls.json").read_bytes())
    prev.audit(prior,controls)
    need(d["schema"]=="hepta.local.hia.addresses.v1" and d["production"] is False
         and d["device_actions"]==0 and d["pins"]==prior["pins"],"scope")
    names=("hia_readout_ids.py","hia_readout_ids_eval.py","hia_readout_results.json")
    need(d["code"]=={name:prev.digest(HERE/name) for name in names},"program")
    need(d["seal"]==prior["seals"]["main"] and d["summary"]==prior["summary"]["main"]
         and d["source"]==prior["sources"] and d["groups"]==prior["groups"],"frozen parity")
    need(d["table_extent"]==[982,60] and d["nonzero"]==994 and d["negative"]==24
         and d["unique_rows"]==119,"table")
    c=d["checks"]
    need(c["verified_weights"]==58920 and c["readback"]==d["seal"]["table"]
         and c["trapped"]==[-1,983] and c["empty"]==42 and c["host_rejections"]==3
         and c["mutation_changed_program_and_output"] and prev.valid(c["one"]) and
         prev.valid(c["edited"]) and c["one"]!=c["edited"],"exhaustive readback")
    m=d["main"]
    count=sum(i*n for i,n in enumerate(prior["main"]["event_counts"]))
    need(m["rows"]==46056 and m["input_scalars"]==8*m["rows"]
         and m["real_events"]==count==54346 and m["all_outputs"]==prior["main"]["all_outputs"]
         and prev.valid(m["observations"]),"packet")
    elapsed=ticks=invocations=0
    cores=((256,179,2208320,"74e471ef6cec6a64b448efe3cef10024579850698106a395b5c3852441f1ad7e"),
           (232,1,2119976,"7597e1c5c3e08ea09f789304cd6109a54ebbc782b8158bb871900e2a31804b21"))
    for p,(n,calls,size,seal) in zip(m["programs"],cores,strict=True):
        low,high=2+n*(906+8*(3+3*9+1)),2+n*(906+8*(3+3*10+3))
        need(p["batch"]==n and p["calls"]==calls and p["size"]==size and p["digest"]==seal and
             low*calls<=p["ticks"]<=p["peak_ticks"]*calls and p["peak_ticks"]<=high
             and prev.valid(p["digest"]) and p["vm_ns"]>0,"VM bounds")
        elapsed+=p["vm_ns"]
        ticks+=p["ticks"]
        invocations+=p["calls"]
    need(0<elapsed<=m["wall_ns"],"clock")
    return dict(rows=m["rows"],calls=invocations,ticks=ticks,vm_ns=elapsed,
                supplied_ids=m["input_scalars"],semantic_events=count,weights=c["verified_weights"])


if __name__=="__main__":
    data=json.loads((HERE/"hia_readout_ids_results.json").read_bytes())
    print(audit(data))
    paths=[("checks","verified_weights"),("main","rows"),("main","real_events"),
           ("main","programs",0,"peak_ticks"),("summary","counts","joint"),
           ("seal","positions"),("negative",),("main","programs",0,"digest")]
    for path in paths:
        copy=deepcopy(data)
        node=copy
        for name in path[:-1]:
            node=node[name]
        node[path[-1]]=0
        try:
            audit(copy)
        except ValueError:
            continue
        raise AssertionError("unexpected acceptance")
    print("altered records rejected",len(paths))
