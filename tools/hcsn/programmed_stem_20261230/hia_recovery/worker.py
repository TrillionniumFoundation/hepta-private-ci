"""One fresh Python interpreter per local test command. Fault hooks exist only here."""
import json
import os
from pathlib import Path
import sys
import time
import package
from package import Refused,need
from runtime import Plan


def work(root,q):
    modules = package.load(root)
    plan = Plan(modules,q['task'],q['text'],q['generation'])
    home = root/'job'
    op = q['op']
    if op=='reference':
        b = plan.engine.Batch()
        run, = b.run([(plan.n,plan.hits)],collect=True)
        return dict(binding=plan.binding,n=plan.n,m=plan.m,trace=run.trace.tolist(),
                    pulses=run.pulses.tolist(),ids=list(run.ids()),calls=[b.gates,b.masses],
                    spans=plan.project(plan.text,plan.positions,[plan.hits[i] for i in run.ids()]))
    if op=='create':
        return plan.create(home)
    if op=='status':
        return plan.status(home)
    need(op=='advance','command')

    def hook(point):
        # Exit the current isolated worker only, never a sibling process.
        exits = {'object_durable':70,'before_commit':71,'after_commit':72}
        if point in exits and q.get('cut')==point:
            os._exit(exits[point])
        side = q.get('race')
        if point=='candidate_ready' and side is not None:
            need(side in ('left','right'),'side')
            (root/side).touch(exist_ok=False)
            peer = root/('right' if side=='left' else 'left')
            until = time.monotonic()+20
            while not peer.exists():
                need(time.monotonic()<until,'timeout')
                time.sleep(0.01)

    return plan.advance(home,q['ticket'],q['plan'],q['start'],q['stop'],
                        q.get('budget'),hook=hook,trace=True)


if __name__=='__main__':
    root = Path(sys.argv[1]).resolve()
    try:
        response = work(root,json.load(sys.stdin))
    except Refused as failure:
        response = dict(error=failure.code,**failure.detail)
    print(json.dumps(response,separators=(',',':')))
