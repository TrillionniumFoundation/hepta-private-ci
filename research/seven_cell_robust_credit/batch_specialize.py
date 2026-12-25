"""Produce the twelve-lane HIA path. Short tails keep the checked loop."""
from pathlib import Path
import sys


def render():
    src = Path(__file__).with_name("read_batch.hepta").read_text()
    target = "  branch valid scan(policy,groups,width,remaining,n,initial,nil) reject()"
    if src.count(target) != 1:
        raise ValueError("header changed")
    lines = [
        "  branch valid dispatch(policy,groups,width,remaining,n,initial,nil) reject()",
        "block dispatch(pol0:u64,list0:u64,cost0:u64,budget0:u64,len0:u64,bit0:u64,acc0:u64)",
        '  allrows:u64 = const() {"value":12}',
        '  wide:bool = compare.eq(len0,allrows)',
        '  branch wide bulk(pol0,list0,cost0,budget0) scan(pol0,list0,cost0,budget0,len0,bit0,acc0)',
        'block bulk(rule:u64,keys:u64,unit0:u64,funds:u64)',
        '  lsb:u64 = const() {"value":1}',
        '  step5:u64 = const() {"value":5}',
        '  low4:u64 = const() {"value":4}',
        '  low5:u64 = const() {"value":31}',
        '  len12:u64 = const() {"value":12}',
        '  low12:u64 = const() {"value":4095}',
    ]
    tail = "keys"
    for i in range(12):
        lines.extend([
            f'  coeff{i}:u64 = const() {{"value":{4096+(1 << i)}}}',
            f'  key{i}:u64 = bit.and({tail},low5)',
            f'  ok{i}:bool = compare.ge(key{i},low4)',
            f'  rule{i}:u64 = int.shr.checked(rule,key{i})',
            f'  ask{i}:u64 = bit.and(rule{i},lsb)',
            f'  weight{i}:u64 = int.mul.checked(ask{i},coeff{i})',
        ])
        if i < 11:
            lines.append(f'  tail{i}:u64 = int.shr.checked({tail},step5)')
            tail = f'tail{i}'
    # Reduce pairs in parallel. All partial weighted sums stay below 13*4096.
    ids = list(range(12))
    total, valid = "weight", "ok"
    stage = 0
    while len(ids) > 1:
        new = []
        for i in range(0, len(ids), 2):
            if i+1 == len(ids):
                new.append(ids[i])
                continue
            a, b = ids[i:i+2]
            n = 12+stage
            lines.extend([f'  weight{n}:u64 = int.add.checked({total}{a},{total}{b})',
                          f'  ok{n}:bool = bool.and({valid}{a},{valid}{b})'])
            new.append(n)
            stage += 1
        ids = new
    lines.extend([
        f'  purchases:u64 = int.shr.checked(weight{ids[0]},len12)',
        f'  chosen:u64 = bit.and(weight{ids[0]},low12)',
        '  bill:u64 = int.mul.checked(purchases,unit0)',
        '  allowed:bool = compare.le(bill,funds)',
        f'  accept:bool = bool.and(ok{ids[0]},allowed)',
        '  branch accept done(chosen) reject()',
    ])
    return src.replace(target, "\n".join(lines))


if __name__ == "__main__":
    sys.stdout.write(render())
