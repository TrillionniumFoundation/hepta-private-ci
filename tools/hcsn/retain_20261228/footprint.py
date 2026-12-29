"""Independent Linux memory and logical byte counts for the same 80 transactions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import numpy as np

from ..standalone_20261228.hcsn import PINS,hash_array,pinned
from .field import Physical,Table,Accumulator,Stem,query,require
from .protocol import Dictionary,operations
from .storage import Reduced
from .store import Store


def memory():
    stats = {}
    for line in Path('/proc/self/status').read_text().splitlines():
        key,*values = line.split()
        if key in ('VmRSS:','VmHWM:'):
            require(values[1]=='kB','Linux memory units')
            stats[key[:-1]] = 1024*int(values[0])
    require(len(stats)==2,'Linux memory status')
    return stats


def direct_reference(edits):
    # Read only the public program and its digest. No F32 matrix loading, HIA or model calls.
    metadata = json.loads(pinned(edits/'drive'/'0.1B'/'body.json',PINS['0.1B'][1]))
    with np.load(edits/'sem_replay'/'lexicon.npz',allow_pickle=False) as z:
        words = z['edits'].sum(axis=0)
    require(hash_array(words)==metadata['lexicon_sha256'],'symbolic reference')
    return SimpleNamespace(parent=metadata['edited'][0]['post'],lexicon=words)


def probe(path,name,models,edits):
    start = memory()
    if name=='table':
        engine = Table()
        model = direct_reference(edits)
    else:
        model = Stem(models,edits)
        core = Accumulator(path)
        engine = (Reduced if name=='reduced' else Physical)(model,core)
    before = memory()
    cell = Store(path/'active',engine,model)
    cell.initialize()
    oracle = Dictionary()
    log = []
    for number,(_,owner,k,op,v) in zip(range(80),operations()):
        q = query(k,model.lexicon)
        row = cell.apply(owner,owner,oracle.revisions[owner],q,op,v)
        require(oracle.put(owner,k,op,v)==row,'write')
        got = cell.lookup(q)
        require(got==(number+1,oracle.lookup(k)),'merge')
        log.append((row,got))
    final = memory()
    # Header is 8B kind, 32B source, 8B epoch, three 11B undo records and 32B checksum.
    layout = 8+32+8+3*(8+3)+32
    if name=='table':
        payload = 80*3
    else:
        payload = 8*4*1024+(0 if name=='reduced' else 4*1024*1024)
    require(cell.current.stat().st_size==layout+payload,'independent bytes')
    return dict(start=start,ready=before,final=final,transaction_count=len(log),metadata=layout,
                payload=payload,one_snapshot=layout+payload,stage_plus_old=(layout+payload)*2,
                source=hash_array(model.lexicon),log=sha256(json.dumps(log).encode()).hexdigest())


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for item in ['models','edits']:
        p.add_argument(item,type=Path)
    p.add_argument('--work',type=Path)
    tags = ['physical','reduced','table']
    p.add_argument('--worker',choices=tags)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(dir=a.work) as td:
        if a.worker:
            data = probe(Path(td),a.worker,a.models,a.edits)
        else:
            data = {}
            for name in tags:
                cmd = [sys.executable,'-B','-m',__package__+'.footprint',str(a.models),str(a.edits),
                       '--work',td,'--worker',name]
                data[name] = json.loads(subprocess.check_output(cmd))
            for key in ['source','log']:
                require(len({r[key] for r in data.values()})==1,'independent direct reference')
    print(json.dumps(data,indent=2,sort_keys=True))
