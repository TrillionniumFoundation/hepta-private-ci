"""Use the previously frozen programs and compare paths with their recorded digests."""
import argparse
import json
from pathlib import Path
import tempfile

from ..multihop_20261229.facts import PINS,records,check,decode
from ..multihop_20261229.native import Writer
from ..mqtext_20261228.frontend import Parser
from ..mqfast_20261229.exercise import english_queries
from .common import digest
from .plateau import Fixed
from .scan import sparse


def run(kit,source,evidence,key):
    dense=evidence/'hcsn_multihop_20261229'/f'E_{key}.json'
    indexed=evidence/'hcsn_mqfast_20261229'/f'{key}.json'
    expected=json.loads(indexed.read_bytes())['sizes']['0.1B']['english']
    q,heldout,stats=english_queries(Parser.from_folder(source),records(source,key),
                                    key,json.loads(dense.read_bytes()))
    with tempfile.TemporaryDirectory() as work:
        graph=Fixed(kit,source,key,Writer(work))
        graph.set_layout('shared')
        graph.set_clock('wide')
        z,seconds=sparse(graph,q)
        paths=decode(z[:,None],q)
        answers=dict(zip(q,paths,strict=True))
        ordered=[answers[k] for k in heldout]
        return dict(world=key,sha256=graph.m.digest(),seconds=seconds,queries=stats,
                    distinct_sha256=digest(paths),distinct_exact=digest(paths)==expected['distinct_sha256'],
                    admitted_sha256=digest(ordered),admitted_exact=digest(ordered)==expected['admitted_sha256'],
                    admitted_completed=sum(len(p)==len(u[1]) for p,u in zip(ordered,heldout)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','source','evidence'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps([run(a.kit,a.source,a.evidence,key) for key in PINS],sort_keys=True,indent=2))
