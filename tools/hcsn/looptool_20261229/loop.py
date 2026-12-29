"""Offline cold-start multi-hop tool. Start with init --file demo.json."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[name]='1'

from tools.hcsn.looptool_20261229.session import Session,initialize


def read(path):
    return json.loads(path.read_bytes())


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--db',type=Path,required=True,help='user SQLite state')
    commands=cli.add_subparsers(required=True,dest='command')
    commands.add_parser('init').add_argument('--file',type=Path,required=True)
    commands.add_parser('status')
    ask=commands.add_parser('query')
    ask.add_argument('namespace')
    ask.add_argument('entity')
    ask.add_argument('relations',nargs='+')
    perturb=ask.add_mutually_exclusive_group()
    perturb.add_argument('--offset',type=float,default=0.)
    perturb.add_argument('--drift-seed',type=int)
    ask.add_argument('--physical',action='store_true',help='also verify full 0.1B checkout')
    for name in ('apply','undo','add','replace','delete'):
        cmd=commands.add_parser(name)
        cmd.add_argument('--expect',type=int,required=True)
        if name=='apply':
            cmd.add_argument('file',type=Path)
        elif name!='undo':
            cmd.add_argument('fields',nargs=3 if name=='delete' else 4)
    a=cli.parse_args()
    if a.command=='init':
        return initialize(a.db,read(a.file))
    with Session(a.db) as session:
        if a.command=='status':
            return session.status()
        if a.command=='query':
            return session.query(a.namespace,a.entity,a.relations,offset=a.offset,seed=a.drift_seed,
                                 physical=a.physical)
        if a.command=='undo':
            return session.undo(a.expect)
        ops=read(a.file) if a.command=='apply' else [[a.command,*a.fields]]
        return session.apply(ops,a.expect)


if __name__=='__main__':
    try:
        print(json.dumps(main(),ensure_ascii=False,allow_nan=False,sort_keys=True))
    except (OSError,ValueError,sqlite3.Error) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False),file=sys.stderr)
        sys.exit(2)
