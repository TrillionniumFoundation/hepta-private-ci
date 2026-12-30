"""Separate wall-time observations from deterministic equality records."""
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
import json
import sys
import numpy as np
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loop_field import Network, Interval
from loop_field.project import CAPACITIES, Projection, bucket
from loop_field.network import pack,tags
from loop_field.bridge import candidates
from loop_field.verify import host
from clock_spans.sensor import decode
from clock_spans.evaluate import read, check_lock, require


def execute(net,small,rows,elapsed):
    signals = pack(rows)
    full, projected = None,None
    for name,block in [('full',net),('bank',small)]:
        start = perf_counter()
        pulses, state, _ = block.run(*signals)
        y = tags(pulses)
        elapsed[name] += perf_counter()-start
        if name == 'full':
            full = pulses,state,y
        else:
            projected = pulses,state,y
    require(np.array_equal(full[0],projected[0]), 'pulse mismatch')
    require(np.array_equal(full[1][small.state_ids],projected[1]), 'state mismatch')
    start = perf_counter()
    ref = [host(n,h,decode) for n,h in rows]
    elapsed['host'] += perf_counter()-start
    require(ref == full[2] == projected[2], 'output mismatch')
    return signals[1].shape[0]*len(rows)


def run(folder):
    check_lock()
    model = Network().block
    banks = {size:Projection(model,size) for size in CAPACITIES}
    groups = defaultdict(list)
    for _,task,text,_,_ in read(folder):
        n,h,_ = candidates(task,text)
        groups[bucket(n)].append((n,h))
    elapsed = Counter()
    out = {}
    for size in CAPACITIES:
        bank = banks[size]
        arm = bank._block.info()
        group = sorted(groups[size], key=lambda row:2*row[0]+len(row[1]))
        steps = 0
        for off in range(0,len(group),16):
            steps += execute(model,bank,group[off:off+16],elapsed)
        # Hit the highest address in every bank. Inputs are synthetic and not timed.
        h = [Interval(0,size,14), Interval(0,size-1,15), Interval(size-1,size,16)]
        execute(model,bank,[(size,h)],Counter())
        try:
            bank.decode(size+1,[])
        except ValueError:
            pass
        else:
            raise ValueError('oversize tape accepted')
        out[size] = dict(rows=len(group),padded_steps=steps,nnz=arm['nnz'],state=arm['state'],
                         csr_digest=arm['csr_digest'],highest_address_checked=True)
    full_entries = model.info()['nnz']
    original = sum(row['padded_steps']*full_entries for row in out.values())
    projected = sum(row['padded_steps']*row['nnz'] for row in out.values())
    return dict(rows=sum(len(g) for g in groups.values()),banks=out,full_mac_slots=original,
                projected_mac_slots=projected,raw_pulses_and_final_state_equal=True),elapsed


if __name__ == '__main__':
    obj,times = run(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'))
    print(json.dumps(obj,indent=1,sort_keys=True))
    print(json.dumps(dict(seconds=times),indent=1,sort_keys=True),file=sys.stderr)
