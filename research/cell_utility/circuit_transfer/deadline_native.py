"""Replay the compiled deadline controller with original state transitions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import deadline as d
import deadline_hia as h
import deadline_replay as sim


def replay(native,source,archive,folder):
    with tempfile.TemporaryDirectory() as vendor:
        sim.setup.supply(archive,Path(vendor))
        ev,inputs,_,sealed = sim.setup.registration(archive,folder)
        sim.verify(ev.iohelper.runtime()==sealed["runtime"],"runtime")
        codec,bag = sim.snapshots(source,archive)
        model = codec.decode_checkpoint(bag["original_complete_e6"].checkpoint)
        ctx,_,_,_ = ev.context.load_model_context(model)
        table = d.calibrate(model["confusion"])
        sim.verify(table==h.TABLE,"declared channel")
        groups = sim.setup.populations(ev,inputs,True)
        old = sum((groups["block"+str(i)] for i in range(4)),[])
        new = sum((ev.worlds.sample(seed,128,"deadline-probe-"+str(i))
                   for i,seed in enumerate(sim.SEEDS)),[])
        outs = {}
        for phase,worlds in (("exposed",old),("prospective",new)):
            log = sha256()
            c = Counter()
            for p in worlds:
                s = ctx.initial(p)
                code = d.encode(p)
                b = table[d.RATE.index(code[3])]
                k = d.select(code,table)[0]
                def ask(s,msg):
                    wire = h.rec(code,b,s["tick"],msg)
                    a, = h.native(native,wire)
                    sim.verify(a==d.action(k,s) and ctx.legal(p,s)[a],"action mismatch")
                    log.update(wire+bytes([a]))
                    c[str(a)] += 1
                    return a
                for _ in range(6):
                    a = ask(s,0)
                    if a==0:
                        sim.verify(k is None and s["tick"]==0,"stop")
                        break
                    if ctx.due_request(p,s,a) is None:
                        s = ctx.successor(p,s,a)
                    else:
                        for y in (None,0,1):
                            completion = dict(failure=y is None,observation=y,observation_tick=6)
                            z = ctx.successor(p,s,a,completion)
                            last = ask(z,1 if y is None else y+2)
                            sim.verify(ctx.successor(p,z,last)["terminal"],"termination")
                        break
                else:
                    raise ValueError("missing outcome")
            outs[phase] = dict(n=len(worlds),calls=sum(c.values()),actions=dict(c),
                               wire=log.hexdigest(),worlds=sim.pin(ev.iohelper.canonical(worlds)))
        sim.setup.verify_sources(folder,sealed["source_manifest"])
        return outs


def run(hia,cc,source,archive,folder):
    return h.run(hia,cc,lambda c:replay(c,source,archive,folder))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
