"""Verify all 41,376 prior memberships from inert frozen declarations and checkpoint digests.
Never imports, evaluates or runs any retrieved GitHub source.
"""
import argparse,ast,hashlib,json
from collections import Counter
from pathlib import Path

META={
  "history_task_value.json": "35cc49bc24b4631edebc479173241dd5b26068fc9a30b8a620079072a62e9e57",
  "history_clock_replay.json": "ade4d5c3aa5b5ca6b0607c60e704bc13eb302550eac989a342533515fd83b0d3",
  "history_batches_9366.json": "cbccce88979472e8dbfd91b6aa643fca4009c738a41bab6d86c2c6ee84a9296d",
  "history_numeric109.json": "0d5eda631cb9e513ebb1daeed15b7f9d3016088661c385b18ed9b88f3df291fa"
}
PINS={
 'ledger.jsonl':'c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a',
 'history_transfer_index.py':'8ccd091373ea41829e2973cc17b0193f544b74c701409ab5376fdc845afa94fc',
 'history_transfer_gaps.json':'309c11891e3df880965db457126938771f97c92523e7a90de4d5b0f6fdf315cd',
 'history_recovery_map.json':'3549fae74fa2f0290fbb41466a26c4da5fff908e0b36b2eabdc28939db5eb7a4',
 'history_division_map.json':'088303b17a21c6758967d6c7f60c4baea515d78788d8c81a9dbbe80826b36f11'}
def sha(b):
    return hashlib.sha256(b).hexdigest()
def signature(v):
    return sha(json.dumps(sorted(v),separators=(',',':')).encode())
def check(x,msg='membership'):
    if not x:
        raise ValueError(msg)
def locked(path):
    data=path.read_bytes()
    check(sha(data)==(PINS|META)[path.name],path.name)
    return data
def integer_list(node):
    check(isinstance(node,(ast.List,ast.Tuple)))
    verify=[x.value for x in node.elts if isinstance(x,ast.Constant) and type(x.value)==int]
    check(len(verify)==len(node.elts))
    return verify
def parse(source,p,r):
    positions=set()
    for x in ast.walk(ast.parse(source)):
        if isinstance(x,ast.Assign) and len(x.targets)==1 and isinstance(x.targets[0],ast.Name):
            tag=x.targets[0].id
            if tag in ('P','PROBE','CAUSAL'):
                for pair in x.value.elts:
                    lo,hi=integer_list(pair)
                    p.update(range(lo,hi+1))
            if tag in ('cases','exp'):
                r.update(integer_list(x.value))
            if tag in ('CHECKS','TABLES'):
                positions.update(integer_list(x.value))
        if isinstance(x,ast.For) and isinstance(x.iter,ast.List):
            adjust=1 if x.target.id=='pos' else 0
            positions.update(i-adjust for i in integer_list(x.iter))
        if isinstance(x,ast.DictComp) and ast.unparse(x.value) in ('known_p[i]','by[i]'):
            it=x.generators[0].iter
            if isinstance(it,(ast.List,ast.Tuple)):
                p.update(integer_list(it))
            elif isinstance(it,ast.Call) and ast.unparse(it.func)=='range':
                lo,hi=map(lambda node:node.value,it.args)
                p.update(range(lo,hi))
            elif ast.unparse(it)=='[828] + list(range(2951, 3007))':
                p.add(828)
                p.update(range(2951,3007))
            else:
                check(ast.unparse(it)=='sorted(ranks)')
    return positions
def merge(a):
    ledger=list(map(json.loads,locked(a.ledger).splitlines()))
    manifest={n:json.loads(locked(a.meta/n)) for n in META}
    known=manifest['history_batches_9366.json']
    prior={b for b,c,g,i,s,u,v in ledger if s!='unverified'}
    order={b:n for n,(b,*x) in enumerate(ledger)}
    slots={(g,i):b for b,c,g,i,s,u,v in ledger if g!='-'}
    bits=int(known['new_machine_bits'],16)
    r={i for i in range(1,18138) if (bits>>(i-1))&1}
    check(bits.bit_count()==len(r)==9366)
    r.update(map(int,manifest['history_task_value.json']['source_ranks']))
    r.add(manifest['history_clock_replay.json']['R'])
    r.update([10503,10506])
    p=set(map(int,manifest['history_numeric109.json']['payload_rank_to_git_oid_and_bytes']))
    pos=parse(locked(a.transfer/'history_transfer_index.py'),p,r)
    archived=json.loads(locked(a.transfer/'history_transfer_gaps.json'))
    check(len(ledger)==len(order)==44762 and len(prior)==22184)
    used=set(prior)
    used.update(slots['P',i] for i in p)
    used.update(slots['R',i] for i in r)
    used.update(ledger[j][0] for j in pos)
    count=Counter(ledger[order[b]][2] for b in used-prior)
    check(count==Counter({'-':918,'P':8607,'R':9423}),str(count))
    check(archived['covered_ids_sha256']==signature(used) and archived['remaining_ids_sha256']==signature(order.keys()-used),'41,132 original partitions')
    steps=[]
    for stem,n in [('recovery',200),('division',44)]:
        add=json.loads(locked(getattr(a,stem)))
        check(len(set(add.values())-used)==n==len(add))
        check(all(slots[key[0],int(key[1:])]==value for key,value in add.items()))
        used.update(add.values())
        steps.append(dict(batch=stem,add=n,covered=len(used),covered_ids_sha256=signature(used)))
    unmapped=order.keys()-used
    check(len(used)==41376 and len(unmapped)==3386)
    bitset=sum(1<<order[b] for b in unmapped)
    report=dict(ledger=PINS['ledger.jsonl'],ledger_length=len(ledger),baseline=len(prior),
        matched_prior=archived['covered'],matched_prior_ids_sha256=archived['covered_ids_sha256'],steps=steps,
        remaining=len(unmapped),remaining_ids_sha256=signature(unmapped),remaining_zero_based_ledger_hex=format(bitset,'x'),
        by_category=dict(Counter(ledger[order[b]][1] for b in unmapped)),by_queue=dict(Counter(ledger[order[b]][2] for b in unmapped)),
        script_sha256=sha(Path(__file__).read_bytes()))
    with a.out.open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write('\n')
    del report['remaining_zero_based_ledger_hex']
    print(json.dumps(report,sort_keys=True))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['ledger','meta','transfer','recovery','division','out']:
        parser.add_argument(name,type=Path)
    merge(parser.parse_args())
