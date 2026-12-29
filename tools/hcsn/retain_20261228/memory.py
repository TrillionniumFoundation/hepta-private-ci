"""Local memory CLI. Source numbers label a research simulation, not real identities."""
import argparse
import json
from pathlib import Path
import tempfile

from .field import Accumulator,Physical,Table,Stem,query,require
from .store import Store


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for item in ('models','edits','store'):
        p.add_argument(item,type=Path)
    p.add_argument('operation',choices=('init','get','merge','put','delete','undo'))
    p.add_argument('--source',type=int,choices=(0,1,2))
    p.add_argument('--serial',type=int)
    p.add_argument('--key',type=int)
    p.add_argument('--symbol',type=int)
    p.add_argument('--table',action='store_true')
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        model = Stem(a.models,a.edits)
        mutable = a.operation in ('put','delete','undo')
        engine = Table() if a.table else Physical(model,Accumulator(tmp) if mutable else None)
        memory = Store(a.store,engine,model)
        if a.operation=='init':
            memory.initialize()
            return dict(generation=0,source_revision=0)
        k = query(a.key,model.lexicon)
        if a.operation=='merge':
            g,(status,value) = memory.lookup(k)
            return dict(generation=g,status=status,symbol=value)
        require(a.source is not None,'--source needed')
        if a.operation=='get':
            g,s,v = memory.lookup(k,a.source)
            return dict(generation=g,source_revision=s,symbol=None if v==16 else v)
        g,s,b,v = memory.apply(a.source,a.source,a.serial,k,a.operation,a.symbol)
        return dict(generation=g,source_revision=s,old=None if b==16 else b,
                    symbol=None if v==16 else v)


if __name__=='__main__':
    print(json.dumps(main()))
