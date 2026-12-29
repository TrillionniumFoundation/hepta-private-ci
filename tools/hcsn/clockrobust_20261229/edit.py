"""Post-experiment local two-column replacement and guarded inverse on both physical graphs."""
import argparse
import json
from pathlib import Path
import tempfile
import numpy as np

from ..multihop_20261229.facts import D,L,PAGES,check,records,tables,codes
from ..multihop_20261229.physical import destination
from ..multihop_20261229.native import Writer
from .common import F,digest
from .plateau import Fixed


def replace(graph,index,object_id,writer):
    check(graph.refs==1 and type(index) is int and 0<=index<sum(graph.sizes),'shared slot')
    check(type(object_id) is int and 0<object_id<2**32,'identifier')
    page=index%PAGES
    slot=index//PAGES
    n=graph.sizes[page]
    signs=np.sign(writer.emit([object_id])[0])
    check(np.array_equal(signs,codes([object_id],32)[0]),'native sign parity')
    target=signs*np.float32(graph.constants['gain'])
    log=[]
    for j in range(page,L,PAGES):
        w=graph.tensor(j,'out.weight')[destination(j//PAGES)]
        old=w[:,[slot,D-1]].copy()
        check(not np.array_equal(old[:,0],target),'unchanged object')
        # Recompute the sum from the materialized columns to avoid drift from
        # iteratively subtracting a previously rounded reference.
        total=w[:,:n].sum(axis=1,dtype=np.float64)
        check(np.array_equal(old[:,1],(-total).astype(F)),'stale reference')
        new=np.column_stack([target,(-(total-old[:,0]+target)).astype(F)])
        log.append((j,np.array([slot,D-1]),old,new))
    for j,cols,_,new in log:
        graph.tensor(j,'out.weight')[destination(j//PAGES)][:,cols]=new
    return log


def trial(kit,source,key):
    ks,old,edits=tables(records(source,key))
    active={**old,**edits}
    with tempfile.TemporaryDirectory() as temp:
        writer=Writer(temp)
        graph=Fixed(kit,source,key,writer)
        graph.set_layout('shared')
        graph.set_clock('wide')
        indices=[i*PAGES+page for i in (0,1,2,3) for page in range(PAGES)]
        probes=[(ks[i][0],(ks[i][1],)) for i in indices]
        wanted=[(active[ks[i]],) for i in indices]
        before=graph.m.digest()
        original,summaries=graph.m.evaluate(probes)
        check(original==wanted,'original probes')
        target=2**32-1
        log=replace(graph,indices[0],target,writer)
        changed=graph.m.digest()
        current,_=graph.m.evaluate(probes)
        check(current==[(target,)]+original[1:] and before!=changed,'replacement')
        # A newer edit in the same page must make this older inverse stale.
        second=replace(graph,indices[PAGES],target-1,writer)
        try:
            graph.m.undo(log)
        except ValueError as exc:
            check('stale inverse' in str(exc),'unexpected guard')
        else:
            raise ValueError('stale reversal accepted')
        graph.m.undo(second)
        check(graph.m.digest()==changed,'second undo')
        graph.m.undo(log)
        restored,again=graph.m.evaluate(probes)
        check(graph.m.digest()==before and restored==original and summaries==again,'full restoration')
        return dict(world=key,initial=before,changed=changed,restored=graph.m.digest(),
                    output_sha256=digest(original),after_sha256=digest(current),
                    tested=len(original),untouched=len(original)-1,physical_tensors=len(graph.m.used),
                    fields_written=sum(old.size for _,_,old,_ in log),pages_touched=len(log),
                    changed_fields=sum(int((old!=new).sum()) for _,_,old,new in log),
                    stale_rejected=True,state_heads_hidden_restored=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('kit',type=Path)
    cli.add_argument('source',type=Path)
    a=cli.parse_args()
    print(json.dumps([trial(a.kit,a.source,key) for key in ('CF-3k-v2','T')],
                     indent=2,sort_keys=True))
