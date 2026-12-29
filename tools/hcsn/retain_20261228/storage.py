"""Post-protocol byte-matched controls and reversible lazy materialization."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np
from .field import Accumulator,Physical,Table,Stem,query,D,NUM,EMPTY,require
from .store import Store,OVERHEAD
from .protocol import operations,Dictionary


class Reduced(Physical):
    kind = b'REDUCE01'
    width = D*4*8

    def materialize(self,field):
        return field.tobytes()

    def expand(self,body):
        field = np.frombuffer(body,dtype='<i8').reshape(4,D)
        return Physical.materialize(self,field)

    def select(self,body):
        require(len(body)==self.width,'reduced size')
        self.model.selected = np.frombuffer(self.expand(body),offset=self.width,dtype='<f4').reshape(D,D)


class Padded(Table):
    kind = b'PADDED01'

    def __init__(self,width):
        require(width>=NUM,'padding')
        self.width = width

    def initial(self):
        return bytes([EMPTY])*NUM+bytes(self.width-NUM)


def additional(path,engine,model,report):
    cell = Store(path,engine,model)
    cell.initialize()
    oracle = Dictionary()
    controls = {s['generation']:s['body'] for s in report['physical' if isinstance(engine,Reduced)
                 else 'table']['checkpoint_trace']}
    checks = 0
    write_seconds,paired_seconds = 0.,0.
    ledger = []
    keys = [query(i,model.lexicon) for i in range(NUM//3)]
    for gen,(_,actor,k,op,v) in enumerate(operations(),1):
        old_rev = oracle.revisions[actor]
        expected = oracle.put(actor,k,op,v)
        begin = perf_counter()
        actual = cell.apply(actor,actor,old_rev,keys[k],op,v)
        middle = perf_counter()
        own,shared = cell.lookup(keys[k],actor),cell.lookup(keys[k])
        end = perf_counter()
        write_seconds += middle-begin
        paired_seconds += end-middle
        require(actual==expected and own==(gen,old_rev+1,expected[-1]) and
                shared==(gen,oracle.lookup(k)),'semantic mismatch')
        ledger.append([*actual,actor,k,op,shared])
        if gen in controls:
            body = cell.snapshot()[2]
            if isinstance(engine,Reduced):
                full = engine.expand(body)
            else:
                require(not any(body[NUM:]),'padding')
                full = body[:NUM]
            require(sha256(full).hexdigest()==controls[gen],'image mismatch')
            checks += 1
    digest = sha256(json.dumps(ledger).encode()).hexdigest()
    require(digest==report['table']['ledger']==report['physical']['ledger'],'paired mismatch')
    return dict(bytes_per_image=engine.width+OVERHEAD,operations=len(ledger),ledger=digest,
                mutate_seconds=write_seconds,paired_read_seconds=paired_seconds,
                compared_checkpoints=checks,unused_bytes=0 if isinstance(engine,Reduced) else engine.width-NUM)


def run(work,models,edits,report):
    model = Stem(models,edits)
    core = Accumulator(work)
    data = {}
    for name,engine in [('padded_dense',Padded(Physical.width)),('reduced',Reduced(model,core)),
                        ('padded_reduced',Padded(Reduced.width))]:
        data[name] = additional(work/name,engine,model,report)
    require(core.calls==len(list(operations())),'HIA count')
    return data


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ('models','edits','report'):
        p.add_argument(name,type=Path)
    p.add_argument('--work',type=Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(dir=a.work) as td:
        response = run(Path(td),a.models,a.edits,json.loads(a.report.read_bytes()))
    print(json.dumps(response,sort_keys=True,indent=2))
