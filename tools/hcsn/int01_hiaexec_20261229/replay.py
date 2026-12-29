"""Exact v9 reassembly, unchanged official interpreter and per-op observational checks."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridge import NAME,Validation,encode,OUT
from observe import Lockstep

ARCHIVE={
    'v2':(96,'0455fd7f1810e61d8fe84a23d4cfeee73dc488b2e38def099c46ea29ea91f473'),
    'native':(608,'649430af2f0b124ecabc7626ec15ba144e4270282129c20a50093e0f7aa37f72')}


def cases(v,repo):
    for family,(n,pin) in ARCHIVE.items():
        raw=(repo/('research/hcsn_int01_'+family+'_20261229/ABI.jsonl')).read_bytes()
        v.s.need(v.s.sha(raw)==pin and len(raw.splitlines())==n,'archive pin')
        for row in map(json.loads,raw.splitlines()):
            yield family+'/'+row['size'],bytes.fromhex(row['input_hex']),24,bytes.fromhex(row['output_hex'])
    M,H,T=v.s.M,v.s.H,v.s.T
    for x,d,t,e in product([-M-1,-M,-1,0,1,M,M+1],[-H-1,-H,0,H,H+1],[0,1,T,T+1],[0,1,M-1]):
        yield 'limits',v.e.pack(x,d,t,e),24,None
    for a,b in product(range(41),repeat=2):
        if (a,b)!=(40,24):
            yield 'lengths',bytes(a),b,None


def checked(v,src,n,archived=None):
    with Lockstep(v,src,n).monitor() as hook:
        report=v.run(src,n)
    hook.finish()
    s=hook.status
    whole=report['values']
    v.s.need(report['program_sha256']==v.wrapper.sha256 and report['status']=='returned' and
             report['steps']==v.ticks[str(s)]['total'] and s==whole[0],'public report')
    if s!=1:
        v.s.need(len(whole)==65 and bytes(whole[1:41])==src and bytes(whole[41:])==hook.sink,
                 'byte load/echo or output')
    else:
        v.s.need(len(whole)==1 and hook.sink==bytes([165])*n,'length rejection')
    if archived is not None:
        v.s.need(s==0 and bytes(whole[41:])==archived,'Rust archive mismatch')
    r=report['resources']
    v.s.need(r['owners_created']==r['owners_dropped']==2 and r['peak_bytes']==len(src)+n and
             r['allocations']==r['frees']==int(bool(src))+int(bool(n)) and
             r['loans_started']==r['loans_ended']==(2 if s==1 else 3) and not any(
                 r[k] for k in r if k.startswith('live_')),'unbalanced execution')
    return hook


def sweep(v,repo):
    families={}
    lines=Counter()
    edges=Counter()
    maxima=Counter()
    seen=set()
    h=sha256()
    stores=set()
    total=Counter()
    for family,src,n,out in cases(v,repo):
        hook=checked(v,src,n,out)
        st=hook.status
        if out is not None:
            v.s.need(src not in seen,'duplicate real archive input')
            seen.add(src)
        families.setdefault(family,Counter())[str(st)]+=1
        h.update(bytes([len(src),n,st])+src+bytes(hook.sink))
        total.update(invocations=1,operations=hook.steps,terminators=sum(hook.edges.values()),
                     division_rounds=hook.rounds,stores=hook.stores,ticks=v.ticks[str(st)]['total'])
        lines.update(hook.lines)
        edges.update(hook.edges)
        maxima|=Counter(hook.max_left)
        if not st:
            stores.add(tuple(hook.store_ticks))
    static={i.line:i.op for block in v.p.code.values() for i in block}
    static.update({r[0]:v.p.ends[k].split('(')[0].split()[0] for k,r in v.p.control.items()})
    v.s.need(lines.keys()==static.keys() and len(static)==308 and len(stores)==1,'instruction coverage')
    v.s.need(set(edges)=={k+'->'+(q or 'ret') for k,(_,targets) in v.p.edges.items()
                          for q,names in targets},'edge coverage')
    return dict(invocations=families,archived_unique=len(seen),aggregate=total,stream_sha256=h.hexdigest(),
                max_left_bits=maxima,store_ticks=list(stores.pop()),edges=edges,
                instructions=[dict(line=i,op=static[i],dynamic=lines[i]) for i in sorted(lines)])


def stops(v,ticks):
    src=v.e.pack(-v.s.M,v.s.H,123456789,1234)
    before=bytes([165])*24
    good=v.e.specification(src,24)[1]
    checks=[('steps',dict(max_steps=cap)) for cap in [ticks[0]-1,*ticks,v.ticks['0']['total']-1]]
    checks+=[('calls',dict(max_call_depth=1)),('heap',dict(max_heap_bytes=63)),
             ('allocation',dict(allocation_fail_at=1)),('allocation',dict(allocation_fail_at=2))]
    results=[]
    for reason,params in checks:
        try:
            with Lockstep(v,src,24).monitor() as hook:
                v.run(src,**params)
        except (v.rt.HIAProgramBudgetExceeded,v.rt.HIAProgramTrap) as exc:
            report=exc.report
            v.s.need(exc.code==reason and 'values' not in report and
                     report['status']==('trapped' if reason=='allocation' else 'budget_exceeded'),'stop')
            resources=report['resources']
            completed=sum(t<=params['max_steps'] for t in ticks) if reason=='steps' else 0
            n=8*completed
            v.s.need(hook.stores==completed and hook.sink==good[:n]+before[n:],'prefix of stores')
            if reason=='steps' and params['max_steps']<=ticks[-1]:
                v.s.need(hook.bound[True].data==hook.sink,'observed VM bytes on interrupt')
            results.append(dict(limits=params,reason=reason,observed=report['status'],ticks=report['steps'],
                                live_bytes=resources['live_bytes'],live_loans=resources['live_local_loans'],
                                stores_completed=completed))
        else:
            raise ValueError('fault unexpectedly returned')
    checked(v,src,24)
    return dict(input_hex=src.hex(),expected_hex=good.hex(),interruptions=results,fresh_retry=True)


def tamper(v):
    results={}
    for kind in ('length','endianness','shift','arm','loop_values','packed_word'):
        doc=json.loads(encode(v.copy))
        blocks=doc['functions'][0]['blocks']
        ops=[i for b in blocks for i in b['ops']]
        named={i['out'][0]['name']:i for i in ops if i['out']}
        if kind=='length':named['v3']['attrs']['value']=39
        if kind=='endianness':named['v12']['op']='buffer.load.u64.le'
        if kind=='shift':named['v326']['op']='int.shr.checked'
        if kind=='arm':
            term=blocks[6]['term']
            term['then'],term['else']=term['else'],term['then']
        if kind=='loop_values':
            names=blocks[6]['term']['else']['args']
            names[10],names[11]=names[11],names[10]
        if kind=='packed_word':
            words=[i for i in ops if i['op']=='buffer.store.u64.be']
            words[2]['args'][2]=words[0]['args'][2]
        checked=v.verify(encode(doc))
        try:
            v.match(checked)
        except ValueError as exc:
            v.s.need(str(exc)=='canonical mismatch','translation diagnostic')
            results[kind]=dict(core_admitted=True,exact_match=False,changed_sha256=checked.sha256)
        else:
            raise ValueError('mutant accepted')
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('hepta',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    v=Validation(args.repo,args.hepta)
    mutations=tamper(v)
    rows=sweep(v,args.repo)
    failures=stops(v,rows['store_ticks'])
    evidence=dict(source=v.s.HIA,core=v.core.sha256,core_bytes=len(v.core.canonical_bytes),shape=v.p.counts(),
                  scalar_rejected=v.denied,adapter_core=v.wrapper.sha256,
                  host_ticks=v.offsets,paths=v.ticks,mutation=mutations,completed=rows,stopped=failures,
                  modules=v.modules(),claims=dict(official_service=False,native_refinement=False,
                                                  universal_interpreter_equivalence=False))
    payload=json.dumps(evidence,sort_keys=True,indent=2).encode()+b'\n'
    if args.output:
        args.output.write_bytes(payload)
    else:
        v.s.need((OUT/'REPLAY.json').read_bytes()==payload,'archived replay mismatch')
    print(v.s.sha(payload),rows['aggregate'])


if __name__=='__main__':
    main()
