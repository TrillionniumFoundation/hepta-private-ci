"""Synthetic parser witness. Read only the three pinned process source texts.

No import of original modules or parent binaries. We extract pure lexical methods,
use an identity address decoder and a direct integer simulator for opcodes 21..31.
"""
import ast,sys,re,json
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from itertools import permutations
from functools import lru_cache
PINS={'process_field.py':'c6206a3daa119db726db855db39c88ed558778a46e01ceed94afa6424f3632c5',
      'process_tracker.py':'feb0ec1873eb04dffd809b288f91b96a3445cae907bf5cdc120f9c7369948d0f',
      'process_search.py':'d0be3c3715f22a34f1837714cbc0042a5e5282eaff6e19eb8dedc68d377fb496'}
def require(x):
    if not x:raise ValueError('invalid synthetic case')
def read(root):
    env=dict(require=require,lru_cache=lru_cache,re=re,permutations=permutations,deepcopy=deepcopy)
    for name,pin in PINS.items():
        src=(root/name).read_bytes()
        if sha256(src).hexdigest()!=pin:raise ValueError(name)
        tree=ast.parse(src.decode(),filename=name)
        kept=[]
        for node in tree.body:
            if isinstance(node,ast.Assign) and ast.unparse(node.targets[0])!='ROOT' and name in ('process_field.py','process_tracker.py'):
                kept.append(node)
            elif isinstance(node,ast.FunctionDef) and node.name=='author':
                # Replace reading/checking the unavailable parent with empty placeholder rows.
                # All eleven process rows and all lexical constants follow these three statements.
                assert [type(v)for v in node.body[:3]]==[ast.Expr,ast.Assign,ast.Expr]
                assert isinstance(node.body[3],ast.AugAssign)
                node.body=ast.parse("w={'events':[None]*21,'weights':[[0,0]]*32}").body+node.body[3:]
                kept.append(node)
            elif isinstance(node,(ast.FunctionDef,ast.ClassDef))and node.name in (
                    'variant','tokens','singular','stems','aliases','first','Parser','probes'):
                kept.append(node)
        tree.body=kept
        exec(compile(tree,name,'exec'),env)
    base=env['author'](None)
    parser=env['Parser'](base,tuple(range(4096)))
    return parser,[env['variant'](base,m)['weights']for m in range(64)],list(env['probes']())
def simulate(parser,weights,lines,noun):
    seq,symbols=parser.stream(tuple(lines),noun)
    state=[0]*512
    for op,d,x,g,k,_ in seq:
        assert 21<=op<=31 and 1<=d<512
        enable,link=weights[op]
        if enable and state[g]==k:state[d]=state[x]if link else x
    return [symbols[state[i]]for i in range(1,len(lines)+2)]
def run(root):
    if not __debug__:raise RuntimeError('do not run with -O')
    parser,weights,probes=read(root)
    assert len(probes)==480 and len(weights)==64
    for m,w in enumerate(weights):
        errors=0
        for role,n,x,i,y,j in probes:
            ref=simulate(parser,weights[0],x,n)[i]
            assert simulate(parser,w,x,n)[i]==ref
            errors+=simulate(parser,w,y,n)[j]!=ref
        assert errors==80*(5-int(m&3==3)-(m>>2).bit_count())
    lines=['Copper moves from the pad.','It moved into the box.',
           'Copper moved to the shelf.','Copper turns into a souvenir.']
    y=[]
    for m,w in enumerate(weights):
        z=simulate(parser,w,lines,'copper')
        pred=int(z[-1]=='pad')
        expected=int(m&3==3 and m&32>0 and m&(4+8+16)==0)
        assert pred==expected
        y.append(pred)
    assert [m for m,t in enumerate(y)if t]==[35]
    highest=sum((-1)**(6-m.bit_count())*v for m,v in enumerate(y))
    assert highest==-1
    # Drop one sentence at a time to show that unrelated micro-probes do not witness this term.
    deletions=[]
    for i in range(len(lines)):
        short=lines[:i]+lines[i+1:]
        top=sum((-1)**(6-m.bit_count())*int(simulate(parser,w,short,'copper')[-1]=='pad')
                for m,w in enumerate(weights))
        deletions.append(top)
    assert deletions==[0,0,0,0]
    return dict(source=PINS,synthetic=True,probe_pairs=64*480,
                highest_raw=highest,highest_effective=-1,positive_mask=35,drop_one_terms=deletions,
                script=sha256(Path(__file__).read_bytes()).hexdigest())
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
