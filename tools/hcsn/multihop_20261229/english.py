"""Blind parser composition with physically written HIA object columns."""
from collections import Counter
from pathlib import Path
import json
import tempfile
from time import perf_counter
import sys
import numpy as np

from ..mqtext_20261228.frontend import Parser
from .facts import tables,check,direct,records,number
from .native import Writer
from .physical import Resident

EVIDENCE=Path(__file__).resolve().parents[3]/'research/hcsn_multihop_20261229'


def program(parsed):
    if parsed is None or not 1<=len(parsed[1])<=4:
        return None
    q,rels=parsed
    return number(q,'Q'),tuple(number(p,'P') for p in rels)


def compile_model(kit,rows,writer,receipt):
    m=Resident(kit)
    keys,b,e=tables(rows)
    m.configure(keys)
    m.overwrite(range(len(keys)),[b.get(k,0) for k in keys],writer)
    check(m.digest()==receipt['base_sha256'],'native base')
    idx=[i for i,k in enumerate(keys) if k in e]
    states=[]
    for start in range(0,len(idx),128):
        section=idx[start:start+128]
        log,stats=m.overwrite(section,[e[keys[i]] for i in section],writer)
        states.append((log,stats))
    check(m.digest()==receipt['edited_sha256'],'native successor')
    for log,stats in reversed(states):
        m.undo(log)
    check(m.digest()==receipt['base_sha256'],'native reversal')
    m.overwrite(idx,[e[keys[i]] for i in idx],writer)
    check(m.digest()==receipt['edited_sha256'],'native reinstall')
    return m,dict(batches=len(states),keys=len(keys),changes=len(idx),
                  native_base=True,native_successor=True,bit_reversal=True)


def grade(responses):
    n=len(responses)
    counted=Counter(responses)
    return dict(n=n,correct=counted['correct'],wrong=counted['wrong'],
                declined=n-counted['correct']-counted['wrong'],details=dict(counted))


def run(kit,source,key):
    whole=records(source,key)
    parser=Parser.from_folder(source)
    evidence=json.loads((EVIDENCE/(key+'.json')).read_bytes())
    start=perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        writer=Writer(tmp)
        model,meta=compile_model(kit,whole,writer,evidence)
    loaded=perf_counter()
    # The parser takes only the text string and fixed, unpaired global vocabulary.
    programs=[]
    for item in whole:
        questions=item['questions']
        check(len(questions)==3,'three phrasings')
        programs.append([parser.parse(q) for q in questions]+[parser.consensus(questions)])
    keys=sorted({program(p) for line in programs for p in line if program(p) is not None})
    parsed=perf_counter()
    values,bind=model.evaluate(keys)
    inferred=perf_counter()
    decoded=dict(zip(keys,values))
    # Only after all model outputs are fixed, compare with reference table and final gold IDs.
    _,base,edits=tables(whole)
    table=direct({**base,**edits},keys)
    disagreements=sum(a!=b for a,b in zip(values,table))
    def verdict(p,gold):
        if p is None:return 'parser'
        q=program(p)
        if q is None:return 'depth'
        result=decoded[q]
        if len(result)!=len(q[1]):return 'unresolved'
        return 'correct' if result[-1]==gold else 'wrong'
    labels=[[verdict(p,number(row['orig']['new_triples'][-1][2],'Q')) for p in line]
            for row,line in zip(whole,programs)]
    def segment(out):
        return dict(single=grade([u for v in out for u in v[:3]]),
                    first=grade([v[0] for v in out]),
                    majority=grade([v[3] for v in out]),
                    any_of_three=sum('correct' in v[:3] for v in out),
                    all_three=sum(v[:3]==['correct']*3 for v in out))
    return dict(source=key,compile=meta,hia=writer.report,distinct_inputs=len(keys),
                table_disagrees=disagreements,forward=bind,
                development=segment(labels[:200]) if key=='CF-3k-v2' else None,
                heldout=segment(labels[200:] if key=='CF-3k-v2' else labels),
                times=dict(physical=loaded-start,parse=parsed-loaded,infer=inferred-parsed))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),indent=2))
