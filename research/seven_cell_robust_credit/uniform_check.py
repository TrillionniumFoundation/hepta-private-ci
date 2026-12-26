"""Run both distinct f0 functions in one process; compare the new paths to their standalone results."""
from collections import Counter
from pathlib import Path
import json
import shutil
import sys
import tempfile

from candidate_image import Streams
import dialogue_native
import fused_step
import month_native
import signed_learn
import signed_recovery
import temporal_recheck
from replay import HERE,digest,read,same
from uniform_image import Distribution,check,lock


class Adapter:
    def __init__(self,dist):
        self.f=self.api=dist.ops
        self.calls=Counter()
    use=signed_learn.Learner.use
    step=month_native.Month.step
    call=dialogue_native.Native.call
    identify=dialogue_native.Native.identify
    add=dialogue_native.Native.add


def wrong_manifest(folder):
    data=lock()
    rejected=[]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"sample"
        shutil.copytree(folder,d)
        reg=d/"register_live.so"
        clock=d/"temporal_credit.so"
        descriptor=d/"manifest.json"
        original=reg.read_bytes(),clock.read_bytes(),descriptor.read_bytes()
        for kind in ("exchanged","missing","changed","wrong_manifest","alias","extra"):
            if kind=="exchanged":
                reg.write_bytes(original[1])
                clock.write_bytes(original[0])
            if kind=="missing":
                reg.unlink()
            if kind=="changed":
                clock.write_bytes(original[1][:-1]+bytes([original[1][-1]^1]))
            if kind=="wrong_manifest":
                descriptor.write_bytes(original[2]+b"\n")
            if kind=="alias":
                reg.unlink()
                reg.symlink_to(folder/"register_live.so")
            if kind=="extra":
                (d/"unlisted.so").touch()
            try:
                check(d,data)
            except ValueError:
                rejected.append(kind)
            else:
                raise ValueError("missed wrong inventory")
            reg.unlink(missing_ok=True)
            (d/"unlisted.so").unlink(missing_ok=True)
            for path,raw in zip((reg,clock,descriptor),original,strict=True):
                path.write_bytes(raw)
        same(check(folder,data),check(d,data),"reconstituted")
    return rejected


def run(folder):
    bad=wrong_manifest(folder)
    api=Distribution(folder)
    try:
        proxy=Streams(api)
        separate=fused_step.run(proxy,[5,-3,0,1,-1,1<<24,15,-7],("event",2,7),False)
        clock=temporal_recheck.measure(api.clock)
        same(clock,read("temporal_recheck.json"),"mapped Q24 entry")
        combined=fused_step.run(proxy,[5,-3,0,1,-1,1<<24,15,-7],("event",2,7),True)
        same([x[:4] for x in separate[0]],[x[:4] for x in combined[0]],"same register decisions")
        same(separate[1],combined[1],"independent f0 returns")
        thresholds=fused_step.boundaries(proxy)
        dialogue=dialogue_native.exercise(Adapter(api))
        same(dialogue,read("dialogue_native.json"),"dialogue kernels")
        month=month_native.test(Adapter(api))
        same(month,read("month_native.json"),"monthly kernels")
        model=Adapter(api)
        signed=dict(calls=signed_recovery.scan(model),stages=signed_recovery.causal(model),
                    faults=signed_recovery.faults(model),source=digest(HERE/"signed_recovery.py"),
                    core=digest(HERE/"signed_learn.py"))
        same(signed,read("signed_recovery.json"),"economic receipt and cold replay")
        return dict(package=api.info,inventory_refusals=bad,temporal=clock["proof"],event=combined[1],
                    register_calls=proxy.count[2],event_bounds=thresholds,verified_in_same_process=True,
                    borrowed_entries=sorted(api.borrowed),scalars=len(api.ops),source=digest(Path(__file__)),
                    programs={name:digest(HERE/name) for name in ("dialogue_native.json","signed_recovery.json",
                          "month_native.json","temporal_recheck.json","uniform_image.py","temporal_image.py")},
                    production=False)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
