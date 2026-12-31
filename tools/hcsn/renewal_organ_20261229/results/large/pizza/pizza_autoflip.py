"""Post hoc equal-input reversal. New challenge laws only, no updating or new model predictions."""
from pathlib import Path
from collections import defaultdict,Counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_autojudge import read,pack,sha,INPUT,SEAL

def counter(world,w,k):
    # Alternation A: style and ingredient names in the same pre-noun position.
    if k==5:
        if world.count('(STYLE '+w+' )')!=1:raise ValueError('style')
        return world.replace('(STYLE '+w+' )','(TOPPING '+w+' )')
    # Alternation B: the new word is an unlabelled discourse particle rather than a quantity or negation.
    terms=world.split()
    if terms.count(w)!=1:raise ValueError('nonce frequency')
    i=terms.index(w)
    if k==10:
        if terms[i+1]!='(NOT':raise ValueError('negation')
        left=i+1
        skip=[]
    elif k==6:
        if terms[i-2:i]!=['(COMPLEX_TOPPING','(QUANTITY']or terms[i+1]!=')':
            raise ValueError('quantity')
        left=i-2
        skip=[i-1,i+1]
    else:raise ValueError('unexpected')
    balance=0
    for j in range(left,len(terms)):
        balance+=int(terms[j].startswith('('))-int(terms[j]==')')
        if balance==0:
            skip.extend([left,j]);break
    if balance:raise ValueError('unbalanced')
    alt=' '.join(v for p,v in enumerate(terms)if p not in skip)
    if alt==world:raise ValueError('unchanged counterworld')
    return alt
def compare(d):
    x=read(d/'pizza_auto_inputs.json',INPUT)
    receipt=read(d/'pizza_autoseal.json',SEAL)
    predictions={k:read(d/'blindresult'/(k+'.json'),v)[1]for k,v in receipt['outputs'].items()}
    rows=read(d/'private/scoring.json',x['answer'])[0]
    tables=defaultdict(lambda:defaultdict(Counter))
    for i,(section,t,oracle,occ,skeleton)in enumerate(rows):
        if section not in ('invented','multi'):continue
        (p,w,k,origin),=occ
        if k not in (5,6,10):continue
        alternative=counter(oracle,w,k)
        if t!=' '.join(v for v in alternative.split()if v!=')'and not v.startswith('(')):
            raise ValueError('input mismatch')
        b=predictions['base'][i]
        for arm,outputs in predictions.items():
            y=outputs[i]
            for axis in ['all',str(k)]:
                tables[arm][axis].update(dict(n=1,original=int(y==oracle),reversal=int(y==alternative),
                  loss_reversal=int(b==alternative and y!=alternative),
                  newly_right_reversal=int(b!=alternative and y==alternative),both=int(y==oracle and y==alternative)))
    return dict(status='posthoc counterworld with identical input bytes and different role semantics',
                logic=sha(Path(__file__).read_bytes()),arms=dict(tables))
if __name__=='__main__':
    d=Path(sys.argv[1]);q=compare(d);file=d/'pizza_autoflip.json';b=pack(q)
    if '--check'in sys.argv:
        if file.read_bytes()!=b:raise ValueError('changed')
    else:
        with file.open('xb')as f:f.write(b)
        print(sha(b))
