"""Two-writer barrier and process interruption. Only touches the caller's sandbox."""
import argparse
import os
from pathlib import Path
import tempfile
from time import monotonic,sleep
from .field import Accumulator,Physical,Table,Stem,query
from .store import Store


def run(a):
    with tempfile.TemporaryDirectory(dir=a.work) as tmp:
        base = Stem(a.models,a.edits)
        engine = Physical(base,Accumulator(tmp)) if a.engine=='physical' else Table()
        cell = Store(a.root,engine,base)
        address = query(a.key,base.lexicon)
        if a.phase=='race':
            (a.work/('ready'+str(a.worker))).touch()
            start = monotonic()
            while not (a.work/'begin').exists():
                if monotonic()-start>60:
                    raise TimeoutError('barrier')
                sleep(.01)
        def stop(phase):
            if phase==a.phase:
                os._exit(81)
        try:
            receipt = cell.apply(a.owner,a.owner,a.revision,address,'put',a.value,hook=stop)
        except ValueError as e:
            if str(e)!='stale revision or generation overflow':
                raise
            print('stale',flush=True)
        else:
            print('committed',*receipt,flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ('models','edits','root','work'):
        p.add_argument(name,type=Path)
    p.add_argument('engine',choices=('physical','table'))
    p.add_argument('phase',choices=('race','partial','staged','replaced','durable'))
    for name in ('worker','owner','revision','key','value'):
        p.add_argument(name,type=int)
    run(p.parse_args())
