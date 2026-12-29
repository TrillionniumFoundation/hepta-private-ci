"""Independent restricted translation checks for the already generated temporal_v2_step_be only."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decode import ELF,TEXT,OUT,START,END,sha,need,kernel,decode,cross
from locate import Match
from semantics import relation,foreign,conditions,address_interval,left_exact

PREVIOUS={
    'hcsn_temporal_hia_20261229/NATIVE.json':'0b2fa391d538ea6699c0902a051a641e815f068b499de0bfe674e5e72f38bd2b',
    'hcsn_int01_hiaexec_20261229/REPLAY.json':'136dd9b1506b836247bab850703fecc8a9433b8128d3ac24d36dbcb6b8a9b21c',
    'hcsn_int01_proof_20261229/VC.json':'d05d48c875279646ef5119d6345ff5d5b01c9b4d5e5081f986f6c5afc203d0e4'}
PINS={'ssa':'b3ca26234cbbe2b9bfabf5113f39e821e3a4b1cd6a7f081afdd2b98898571287',
      'solver':'13d0a5353156e6aec299633779789a6824577883c9b40e506ded2892fc9e32a7'}


def imports(repo):
    root=repo.resolve()/'tools/hcsn/int01_proof_20261229'
    for key,pin in PINS.items():
        need(sha((root/(key+'.py')).read_bytes())==pin,'source proof tool pin')
    sys.path.insert(0,str(root))
    import ssa,solver
    need(all(Path(mod.__file__).resolve()==root/(mod.__name__+'.py') for mod in [ssa,solver]),'imports')
    return ssa,solver


def prepare(repo,artifact):
    ssa,solver=imports(repo)
    records=[]
    for k,pin in PREVIOUS.items():
        b=(repo/'research'/k).read_bytes()
        need(sha(b)==pin,'old record '+k)
        records.append(json.loads(b))
    native,replay,proof=records
    build=native['built']
    need(build['assembly']==ssa.HIA==replay['source'] and build['core_sha256']==replay['core'] and
         build['artifact_sha256']==ELF and build['machine_text_bytes']==END-START,'artifact chain')
    need(len(proof)==178 and all((case['premise'],case['counterexample'])==('sat','unsat')
                                 for case in proof.values()),'upstream proof inventory')
    raw,public=kernel(artifact)
    words=decode(raw)
    p=ssa.Program(ssa.load(repo))
    matched=Match(p,words,public).check()
    need(sha(raw)==TEXT and len(words)==1926 and p.counts()==replay['shape'],'known program')
    return matched,solver,dict(source=ssa.HIA,core=build['core_sha256'],elf=ELF,text=TEXT,
                               text_bytes=len(raw),decoded=len(words),forms=sorted(Counter(
                                   w.text.split()[0] for w in words)),prior_source_obligations=len(proof))


def per_op(m):
    for line,(row,lo,hi) in sorted(m.ops.items()):
        name='line_%03d'%line
        yield name,'QF_BV',relation(m,row,lo,hi)
    yield 'range_lift','QF_LIA',address_interval()
    yield 'conditionals','QF_BV',conditions(m)
    yield 'left_fits','QF_BV',left_exact(m)
    yield 'abi','QF_BV',foreign(m)


def controls(m,engine,export=None):
    # Change only the proposed local HIA relation. No object bytes or evaluator are edited.
    cases={'v8':'bool.or','v38':'int.add.checked','v75':'int.shr.checked',
           'v259':'compare.le','v76':'bit.or','v333':'int.add.wrap'}
    results={}
    for name,proposed in cases.items():
        line=m.p.ops[name].line
        original,lo,hi=m.ops[line]
        alternate=replace(original,op=proposed)
        decl,guards,claims=relation(m,alternate,lo,hi)
        query=['(set-option :timeout 5000)','(set-option :smt.threads 1)','(set-logic QF_BV)',*decl,
               *(f'(assert {g})' for g in guards),'(check-sat)','(assert (not (and',*claims,')))','(check-sat)']
        payload='\n'.join(query)+'\n'
        result=engine.solve(payload)
        need(result==['sat','sat'],('missed negative control',name,result))
        if export:
            (export/('negative_'+name+'.smt2')).write_text(payload)
        results[name]=dict(line=line,source=original.op,alternate=proposed,counterexample=result[1],
                           smt2=sha(payload.encode()))
    return results


def coverage(m,records):
    counts=Counter()
    ranges=[]
    for line,(row,lo,hi) in sorted(m.ops.items()):
        name='line_%03d'%line
        counts[row.op]+=1
        records[name].update(op=row.op,start=m.words[lo].address,end=m.words[hi].address)
        ranges.append((lo,hi))
    need(dict(counts)==m.p.counts()['opcodes'],'all operations')
    returns={}
    for line,(block,lo,hi) in m.control.items():
        cond,edges=m.p.edges[block]
        if edges[0][0] is None:
            code=m.p.ops[edges[0][1][0]]
            need(code.op=='const' and code.sort=='u32','status literal')
            returns[block]=code.imm
    need(sorted(returns.values())==list(range(6)),'complete status domain')
    return dict(per_opcode=counts,status=returns,parallel_moves=m.moves,
                control={str(line):dict(block=k,start=m.words[a].address,end=m.words[b].address)
                         for line,(k,a,b) in m.control.items()})


def run(repo,artifact,export=None):
    m,solver,profile=prepare(repo,artifact)
    version=cross(artifact,m.words)
    vc=solver.Obligations(export)
    for key,logic,(decl,guards,claims) in per_op(m):
        vc.check(key,logic,decl,guards,claims)
    results=vc.results
    meta=coverage(m,results)
    need(len(results)==299,'all obligations')
    counter=controls(m,vc.engine,export)
    proof=dict(profile=profile,layout=m.summary(),coverage=meta,source_records=PREVIOUS,
          solver=dict(groups=len(results),premises_sat=sum(x['premise']=='sat' for x in results.values()),
                      claims=sum(x['claims'] for x in results.values()),
                      counterexamples_unsat=sum(x['counterexample']=='unsat' for x in results.values())),
          negative_controls=counter,vc=results,assurance=dict(whole_isa_verified=False,
                  arbitrary_backend_verified=False,official_lowering_qualification=False))
    print('Cross-check',version,'Z3',vc.engine.version,flush=True)
    return proof


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=Path)
    a.add_argument('fixed_elf',type=Path)
    a.add_argument('--export',type=Path)
    a.add_argument('--output',type=Path)
    args=a.parse_args()
    proof=run(args.repo,args.fixed_elf,args.export)
    raw=json.dumps(proof,sort_keys=True,indent=2).encode()+b'\n'
    if args.output:
        args.output.write_bytes(raw)
    else:
        need(raw==(OUT/'CHECK.json').read_bytes(),'proof record mismatch')
    print(sha(raw),proof['solver'])
