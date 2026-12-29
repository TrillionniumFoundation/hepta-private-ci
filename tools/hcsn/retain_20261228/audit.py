"""Frozen direct-edit replay. Use a private temporary directory on a local POSIX disk."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np
from .field import (D,COUNT,NUM,OFFSET,SOURCES,EMPTY,Q,Physical,Table,Stem,Accumulator,
                    merge,symbols,query,hash_array,require)
from .store import Store,OVERHEAD
from .faults import faults
from .protocol import operations,Dictionary
from ..standalone_20261228.hcsn import HEADS,proposals


def independent_basis():
    # Scalar cos after reduction to one turn, independent of NumPy vectorization.
    scale = .4*Q*math.sqrt(2/D)/math.sqrt(.75*D)
    return np.array([[round(scale*math.cos(math.pi*(((2*i+1)*mode)%(4*D))/(2*D)))
                      for i in range(D)] for mode in range(40+OFFSET,40+OFFSET+NUM)],dtype='<i8')


def independent_image(oracle,directions,origin):
    codes = np.array([[(0 if x==EMPTY else (2*((x>>b)&1)-1)) for x in oracle.full()]
                      for b in range(4)],dtype='<i8')
    field = codes@directions
    expected = origin.copy()
    for i in range(D):
        row = (field[(i//2)%4].astype(float)/Q).astype('<f4')
        expected[i] += (-row if i%2 else row)
    return field.tobytes()+expected.tobytes()


def inspect(cell,oracle,model,basis):
    gen,owners,body = cell.snapshot()
    require(gen==sum(oracle.revisions) and [r[0] for r in owners]==oracle.revisions,'owner counters')
    table = np.array(oracle.full(),dtype='u1')
    if basis is not None:
        require(independent_image(oracle,basis,model.origin)==body,'independent physical image')
        cell.engine.select(body)
        _,all_values = model.decode(np.arange(D-40))
        require(np.array_equal(all_values[:OFFSET],model.lexicon),'old lexicon changed')
        require(not np.any(all_values[OFFSET+NUM:]),'reserved tail')
        values = symbols(all_values[OFFSET:OFFSET+NUM])
    else:
        values = cell.engine.read(body,np.arange(NUM))
        require(bytes(table)==body,'direct payload')
    require(np.array_equal(values,table),'slot readback')
    outcomes = Counter()
    for k in range(COUNT):
        status = merge(values[k::COUNT])
        require(status==oracle.lookup(k),'source merge')
        outcomes[status[0]] += 1
    return dict(generation=gen,body=sha256(body).hexdigest(),outcomes=dict(outcomes))


def events(model,x,baseline):
    _,headers,_ = model.forward(x)
    require(model.modified=={'blocks.0.drive.weight'} and len(model.used)==len(model.tensors),'activity')
    if baseline is None:
        return headers
    legal = x[...,12:16]
    flips = int(np.sum(proposals(headers,legal)!=proposals(baseline,legal)))
    return dict(tensors=len(model.used),proposals=int(legal.size//4),changes=flips,
                max_abs={k:float(np.abs(headers[k]-baseline[k]).max()) for k in HEADS})


def negative(cell,model):
    gen,owners,body = cell.snapshot()
    q = query(0,model.lexicon)
    wrong = q.copy()
    wrong[13] = q[12]
    r = owners[0][0]
    requests = [(0,1,owners[1][0],q,'put',5),(0,0,r-1,q,'put',5),
                (0,0,r,query(1,model.lexicon),'undo',None),(0,0,r,q,'put',10),(0,0,r,wrong,'put',1),
                (0,0,r,q,'put',16),(False,0,r,q,'delete',None)]
    for a in requests:
        try:
            cell.apply(*a)
        except ValueError:
            require(cell.snapshot()==(gen,owners,body),'mutation on failure')
        else:
            raise AssertionError('expected refusal')
    return len(requests)


def replay(cell,model,basis=None,context=None):
    oracle = Dictionary()
    snapshots = {}
    ledger = []
    total = read = 0.
    slots = [query(i,model.lexicon) for i in range(COUNT)]
    event_controls = {}
    initial = inspect(cell,oracle,model,basis)
    checkpoints = [initial]
    conflicts = Counter()
    prior = {}
    for gen,(stage,actor,k,op,v) in enumerate(operations(),1):
        revision = oracle.revisions[actor]
        expected = oracle.put(actor,k,op,v)
        a = perf_counter()
        receipt = cell.apply(actor,actor,revision,slots[k],op,v)
        b = perf_counter()
        single = cell.lookup(slots[k],actor)
        combined = cell.lookup(slots[k])
        c = perf_counter()
        total += b-a
        read += c-b
        require(expected==receipt and single==(gen,revision+1,expected[-1]),'single read')
        require(combined==(gen,oracle.lookup(k)),'combined read')
        conflicts[combined[1][0]] += 1
        ledger.append([*receipt,actor,k,op,combined])
        if gen%20==0 or gen>4*NUM:
            status = inspect(cell,oracle,model,basis)
            checkpoints.append(status)
            if gen%NUM==0:
                snapshots[stage] = status['body']
                if basis is not None:
                    event_controls[stage] = events(model,*context)
                if stage=='fill':
                    prior['image'] = status['body']
                    prior['values'] = oracle.full()
            if gen in (4*NUM+4,4*NUM+6):
                require(oracle.full()==prior['values'] and prior['image']==status['body'],'undo preimage')
    require(snapshots['delete']==initial['body'] and
            snapshots['fill']==snapshots['relearn'],'forget/relearn preimage')
    n = len(checkpoints)
    refused = negative(cell,model)
    width = cell.current.stat().st_size
    require(width==cell.engine.width+OVERHEAD,'snapshot size')
    return dict(operations=len(ledger),ledger=sha256(json.dumps(ledger).encode()).hexdigest(),
                refusals=refused,source_reads=len(ledger),merged=dict(conflicts),
                checks=n,slot_checks=NUM*n,merge_checks=n*COUNT,images=snapshots,
                full_events=event_controls,checkpoint_trace=checkpoints,bytes_per_image=width,
                file_bytes_written_including_initial=(len(ledger)+1)*width,mutate_seconds=total,
                paired_read_seconds=read)


def run(work,models,edits,bundle):
    with np.load(bundle/'corrected/0.1B/predictions.npz',allow_pickle=False) as p:
        x = p['x']
    require(x.shape==(14,128,32) and x.dtype=='<f4','events')
    model = Stem(models,edits)
    baseline = events(model,x,None)
    basis = independent_basis()
    core = Accumulator(work)
    report = dict(parent=model.identity,phrase_drive=model.parent,lexicon=model.lexicon_digest,
                  input=hash_array(x),build=core.meta,active_directions=NUM,reserve=D-40-OFFSET-NUM,
                  counters_and_digest_bytes=OVERHEAD,coefficient_bytes=4*D*8,drive_bytes=D*D*4)
    for tag,engine in [('physical',Physical(model,core)),('table',Table())]:
        cell = Store(work/tag,engine,model)
        cell.initialize()
        stats = replay(cell,model,basis if tag=='physical' else None,(x,baseline))
        if tag=='physical':
            stats['hia_calls'] = core.calls
            stats['old_lexicon_checks'] = OFFSET*stats['checks']
            stats['reserved_checks'] = report['reserve']*stats['checks']
            require(core.calls==stats['operations'],'HIA write count')
        stats['restarts'] = faults(work,engine,model,models,edits,tag)
        report[tag] = stats
    require(report['physical']['ledger']==report['table']['ledger'],'paired paths')
    report['passed'] = all(not row['changes'] and max(row['max_abs'].values())<=1.e-5
                           for row in report['physical']['full_events'].values())
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for arg in ['models','edits','bundle']:
        parser.add_argument(arg,type=Path)
    parser.add_argument('--work',type=Path)
    a = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=a.work) as td:
        result = run(Path(td),a.models,a.edits,a.bundle)
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
