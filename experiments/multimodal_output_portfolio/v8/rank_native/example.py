"""Read a compiled policy in observation order. Uses only the Python standard library."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def flatten(value):
    if isinstance(value,list):
        for child in value:
            yield from flatten(child)
    else:
        yield str(float(value))


def code(bits,length):
    values=list(bits)
    if len(values)!=length or any(x not in (0,1) for x in values):
        raise ValueError('unexpected observation')
    return sum(int(x)<<k for k,x in enumerate(values))


def serve(policy,observe_middle,observe_last):
    if not policy['finished']:
        raise ValueError('bounded search without full optimality')
    first=tuple(policy['S'])
    b=code(observe_middle(first),len(first))
    mask=policy['T'][b]
    second=tuple(i for i in first if mask&(1<<i))
    if len(second)!=4:
        raise ValueError('invalid late set')
    c=code(observe_last(second),4)
    joint=policy['actions'][16*b+c]
    return first,second,tuple(2*((joint>>shift)&7)+1 for shift in (9,6,3,0))


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    data=json.loads((here.parent/'recursive/certify_input.json').read_text())
    req='SOLVE 16 8 772 12870 3 0 .0001 .001 '+' '.join(flatten(data))+'\n'
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/'solver'
        subprocess.run(['rustc','--edition=2024','-O',str(here/'main.rs'),'-o',str(exe)],check=True)
        policy=json.loads(subprocess.check_output([exe],input=req,text=True))
    # Illustrative branches only. No labels, source media or empirical outcomes are consumed.
    print(policy['value'],serve(policy,lambda ids:[i%2 for i in ids],lambda ids:[0]*len(ids)))
