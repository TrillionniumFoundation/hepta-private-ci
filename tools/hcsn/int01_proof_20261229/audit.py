"""Generate guarded obligations from the exact parsed source. No model, compiler or verifier changes."""
import argparse
from pathlib import Path
import json
import time
import resource

from solver import Obligations
from equations import *
from lemmas import compose,bit_lemmas,glue
import mutations
from execute import samples


def analyze(p,export=None):
    vc=Obligations(export)
    categories={}
    assigned=set()
    def record(label,seen,old):
        need(not assigned.intersection(seen),('overlap',label))
        assigned.update(seen)
        ids=sorted(set(vc.results)-old)
        need(ids and seen,'proof accounting')
        categories[label]=dict(lines=sorted(seen),conditions=ids)
    old=set(vc.results)
    initial=verify_guards(p,vc)
    heads=TAGS[:5]+TAGS[-5:]
    initial.update(x.line for key in heads for x in p.code[key])
    initial.update(p.control[key][0] for key in heads)
    record('guard_and_bias',initial,old)
    old=set(vc.results)
    product,algebra=verify_product(p,vc)
    product.add(p.control['product'][0])
    record('multiplication',product,old)
    old=set(vc.results)
    front=verify_front(p,vc)
    front.add(p.control['divide'][0])
    record('counter_and_bit',front,old)
    old=set(vc.results)
    body=verify_body(p,vc)
    shared={ins.line for ins in window(p,'divide',219,223)}
    need(body.intersection(front)==shared,'only the five literal constants are shared')
    record('division_body',body-shared,old)
    categories['division_body']['shared_constants']=sorted(shared)
    old=set(vc.results)
    tail=verify_round(p,vc)
    tail.add(p.control['roundout'][0])
    record('rounding_and_output',tail,old)
    expected={ins.line for block in p.code.values() for ins in block}|{row[0] for row in p.control.values()}
    need(assigned==expected and len(expected)==308,'all 295 operations and 13 terminators')
    old=set(vc.results)
    compose(vc)
    bit_lemmas(vc)
    glue(p,vc)
    supplementary=sorted(set(vc.results)-old)
    counts=p.counts()
    need(counts['blocks']==13 and counts['operations']==295 and len(counts['opcodes'])==21,'syntax')
    coverage=dict(source_sha256=HIA,syntax=counts,assigned_lines=len(assigned),categories=categories,
                  composition=supplementary,product=algebra)
    summary=dict(engine=vc.engine.version,obligations=len(vc.results),sat_premises=len(vc.results),
                 unsat_counterexamples=len(vc.results),asserted_properties=sum(x['claims'] for x in vc.results.values()),
                 logic=dict(Counter(x['logic'] for x in vc.results.values())),
                 commands_sha256=sha(json.dumps(vc.results,sort_keys=True,separators=(',',':')).encode()))
    return summary,coverage,vc.results


def complete(repo,export=None):
    source=load(repo)
    program=Program(source)
    summary,coverage,goals=analyze(program,export)
    faults=mutations.run(source)
    execution,examples=samples(repo,program)
    result=dict(program=HIA,scope='admitted HIA subset, mathematical source semantics',
                solver=summary,counterexample_controls=sum(int(x['smt_counterexample']) for x in faults.values()),
                structural_controls=sum(int(not x['smt_counterexample']) for x in faults.values()),
                observed=execution,translation_validation=False,proof_service_qualification=False,
                total_program_formalization=False)
    return dict(CHECK=result,COVERAGE=coverage,VC=goals,MUTATIONS=faults,EXAMPLES=examples)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('repo',type=Path)
    ap.add_argument('--export',type=Path,help='empty output directory for standalone SMT-LIB queries')
    ap.add_argument('--rebuild',type=Path,help='new output directory for JSON')
    a=ap.parse_args()
    if a.export:
        need(not a.export.exists(),'fresh export directory')
    started=time.monotonic()
    report=complete(a.repo,a.export)
    if a.rebuild:
        a.rebuild.mkdir(parents=True,exist_ok=False)
        for k,row in report.items():
            (a.rebuild/(k+'.json')).write_text(json.dumps(row,indent=2,sort_keys=True)+'\n')
    else:
        for k,row in report.items():
            expected=json.loads((OUT/(k+'.json')).read_bytes())
            if k=='CHECK':
                # A new solver revision must still return SAT then UNSAT for every exact query.
                expected['solver']['engine']=row['solver']['engine']
            need(row==expected,'archived '+k)
    print(json.dumps(dict(result=report['CHECK'],elapsed_seconds=round(time.monotonic()-started,3),
                          max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2))
