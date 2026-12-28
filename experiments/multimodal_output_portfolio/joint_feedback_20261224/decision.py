"""Stable minimum-loss stopping with an admissible u32 loss for each action."""
from itertools import permutations, product
import json
from pathlib import Path


def assembly():
    names=['stop','text','image','audio','video']
    args=','.join(n+':u32' for n in names)
    source=["hia-asm.v1 hepta.hia.program.v6 ndu_recourse",
            f"fn decide({args}) -> (u32) effects() entry(entry)",f"block entry({args})",
            '  a0:u32 = const() {"value":0}']
    v='stop'
    for i,x in enumerate(names[1:],1):
        source.extend([f'  c{i}:u32 = const() {{"value":{i}}}',
                       f'  b{i}:bool = compare.lt({x},{v})',
                       f'  a{i}:u32 = select(b{i},c{i},a{i-1})'])
        if i!=4:
            source.append(f'  z{i}:u32 = select(b{i},{x},{v})')
            v=f'z{i}'
    return '\n'.join([*source,'  ret(a4)','end',''])


def workload():
    vectors=list(permutations([0,1,2,2**31,2**32-1]))+list(product([0,1,2**32-1],repeat=5))
    cases=[dict(function="decide", arguments=list(z),
                expected=dict(status="returned",values=[z.index(min(z))])) for z in vectors]
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=='__main__':
    Path(__file__).with_name("decide.hia").write_text(assembly())
    print(json.dumps(workload(),separators=(',',':')))
