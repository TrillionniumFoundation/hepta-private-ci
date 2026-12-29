"""Run in the unpacked bundle with Python and NumPy."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[var]='1'

from tools.hcsn.mqtool_20261229.engine import Parser,lexicon,check,sha
from tools.hcsn.mqtool_20261229.session import Session,initialize
from tools.hcsn.mqtool_20261229.source import EDITED,PINS


def load(file):
    return json.loads(file.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--state',required=True,type=Path)
    commands=p.add_subparsers(required=True,dest='action')
    init=commands.add_parser('init')
    world=init.add_mutually_exclusive_group()
    world.add_argument('--facts',type=Path)
    world.add_argument('--source',type=Path)
    init.add_argument('--world',choices=EDITED)
    init.add_argument('--edited',action='store_true')
    commands.add_parser('status')
    q=commands.add_parser('query')
    q.add_argument('start')
    q.add_argument('relations',nargs='+')
    ask=commands.add_parser('ask')
    ask.add_argument('text')
    table=ask.add_mutually_exclusive_group(required=True)
    table.add_argument('--labels',type=Path)
    table.add_argument('--source',type=Path)
    for name in ('add','replace','delete','undo','apply'):
        c=commands.add_parser(name)
        c.add_argument('--expect',type=int,required=True)
        if name=='apply':
            c.add_argument('file',type=Path)
        elif name!='undo':
            c.add_argument('fields',nargs=2 if name=='delete' else 3)
    a=p.parse_args()
    if a.action=='init':
        rows=load(a.facts) if a.facts else None
        check(a.facts is None or type(rows) is list,'list of facts required')
        return initialize(a.state,rows,source=a.source,world=a.world,edited=a.edited)
    with Session(a.state) as s:
        if a.action=='status':
            return s.status()
        if a.action=='query':
            return s.query(a.start,a.relations)
        if a.action=='ask':
            if a.source:
                for key,(_,digest,_) in PINS.items():
                    check(sha((a.source/('MQuAKE-'+key+'.json')).read_bytes())==digest,'source hash')
                parser=Parser.from_folder(a.source)
            else:
                parser=lexicon(load(a.labels))
            return s.ask(parser,a.text)
        if a.action=='undo':
            return s.undo(a.expect)
        edits=load(a.file) if a.action=='apply' else [[a.action,*a.fields]]
        return s.apply(edits,a.expect)


if __name__=='__main__':
    try:
        print(json.dumps(main(),sort_keys=True,allow_nan=False))
    except (ValueError,OSError,sqlite3.Error) as exc:
        print(json.dumps(dict(error=str(exc))),file=sys.stderr)
        sys.exit(2)
