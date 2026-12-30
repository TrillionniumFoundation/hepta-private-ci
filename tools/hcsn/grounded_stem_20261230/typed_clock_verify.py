"""Verify aggregate evidence against fresh synthetic events. --full repeats timed CPU and HIA paths."""
from hashlib import sha256
from pathlib import Path
import json,sys
import numpy as np
if __package__:
    from . import typed_clock_eval as ev,typed_clock_scan as scan
else:
    import typed_clock_eval as ev,typed_clock_scan as scan

m,c=ev.m,ev.c
need=c.need


def stable(x):
    if type(x) is dict:
        return {k:stable(v) for k,v in x.items() if k not in
                ("python","numpy","cpu_threads","cpu_ns","wall_ns","parser_ns")}
    if type(x) in (list,tuple):
        return [stable(v) for v in x]
    return x


def verify(manifest,data,other,full):
    need(data["pins"]==ev.pin(manifest) and data["vm_manifest"]==ev.VM_SHA,"frozen sources")
    need(data["proof"]==ev.witnesses() and data["limits"]==ev.boundary() and data["counter"]==ev.counter(),
         "limits")
    need(data["weights"]["hcsn"]==ev.parameter_report(m.circuit())
         and data["weights"]["attention"]==ev.parameter_report(m.attention_weights()),"direct assignment")
    need(stable(scan.run())==stable(other),"masked and grammar")
    groups,_=ev.cases.groups()
    totals={}
    for name,seq in groups.items():
        rec=data["groups"][name]
        n,b=len(seq),len(seq[0])
        target=np.asarray([list(c.oracle(x)) for x in seq],np.int64)
        guarded=np.asarray([list(c.oracle(x,True)) for x in seq],np.int64)
        need((rec["sequences"],rec["steps"],rec["length"])==(n,n*b,b)
             and rec["input_sha"]==ev.digest(seq) and rec["target_sha"]==ev.digest(target[:,:,2:])
             and rec["state_sha"]==ev.digest(target[:,:,0]) and rec["guarded_target_sha"]==ev.digest(guarded),
             "event or reference drift")
        need(other["groups"][name]["output_sha"]==rec["target_sha"],"masked retrieval")
        for mode,arm in rec["arms"].items():
            need(0<=arm["wrong_steps"]<=n*b and 0<=arm["exact_sequences"]<=n and
                 arm["wrong_steps"]==arm["wrong_get"]+arm["false_proposals"]+arm["missed"]
                 and min(arm["cpu_ns"],arm["wall_ns"])>0,"metrics")
            if mode in ("direct","hcsn","dual_replace","kv","kv64","hia","hia_guard"):
                truth=guarded if mode=="hia_guard" else target
                need(arm["output_sha"]==ev.digest(truth[:,:,2:]) and arm["exact_sequences"]==n
                     and arm["wrong_steps"]==0 and not arm["wrong_states"],"target")
            if mode in ("hia","hia_guard"):
                guard=mode=="hia_guard"
                core=c.core(guard,arm["block"])
                size=min(32,b)
                need(arm["sha"]==sha256(core.canonical_bytes).hexdigest() and arm["block"]==size
                     and arm["ticks"]==arm["peak_ticks"]*(n*b//size) and arm["pad"]==0
                     and arm["all_sha"]==ev.digest(truth),"HIA receipts")
            s=totals.setdefault(mode,[0,0,0])
            for i,k in enumerate(("exact_sequences","wrong_steps","false_proposals")):
                s[i]+=arm[k]
    need(totals["single_mix"][2]>0 and totals["dual_mix"][2]>0 and totals["alias"][2]>0
         and totals["kv8"][1]>0,"negative controls")
    if full:
        need(stable(data)==stable(ev.main(manifest)),"full CPU replay")
    return dict(full=full,totals=totals)


if __name__=="__main__":
    files=["typed_clock_results.json","typed_clock_scan.json"]
    a,b=(json.loads((ev.ROOT/key).read_bytes()) for key in files)
    print(json.dumps(verify(Path(sys.argv[1]),a,b,"--full" in sys.argv[2:]),sort_keys=True))
