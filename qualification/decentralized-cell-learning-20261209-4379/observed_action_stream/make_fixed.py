"""Emit Rust constants from sealed proposals and public shadow event logs."""
import sys,json,lzma
from pathlib import Path
from hashlib import sha256
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from observe_id_join import source, read
from slots import Circuit, visible
from evaluate import digest

q=Path(__file__).resolve().parent
fit,_=source(Path(sys.argv[1]))
obs=json.loads(lzma.decompress(read(q/'ID_JOIN_RESULT.json.xz',
    'd700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')))['arms']
last=json.loads(lzma.decompress(read(q/'LAST_RESULT.json.xz',
    '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))['extended']
m=Circuit('shared')
expected=[Counter() for _ in range(4)]
rows,atoms=[],[]
for i,((rid,inp,claim,child,a),row) in enumerate(zip(fit,last,strict=True)):
    assert row['task']==rid
    c,actions=visible(inp)
    steps=row['steps']
    choices=[s for s in steps if s in 'ABCD']
    assert a==choices[0]
    # Sequence numbers denote local positions, not original signed clock values.
    p=f'Proposal{{episode:"{rid}",state:"{digest(inp)}",decision:"{claim}",output:"{child}",selected:{"ABCD".index(a)},support:15,committed_pre_action:0,observed:1}}'
    rows.append(f'const P{i}:Proposal={p};')
    probes=[]
    for j,(b,t) in enumerate(zip(choices,row['probes'],strict=True)):
        probes.append(f'PublicLabel{{origin:P{i},revision:{j+1},after:{2*j+2},choice:{"ABCD".index(b)},checks:{json.dumps(t)}}}')
    rows.append(f'const R{i}:FixedRow=FixedRow{{claim:P{i},probes:&['+','.join(probes)+']};')
    for b in 'ABCD':
        atoms.append('&'+json.dumps([digest(entry) for entry in m.entries(c,actions[b])]))
    labels=[obs[k]['training_rows'][i]['admitted'] for k in ('proposal','verified','repair')]+[row['observed_positive']]
    for k,b in enumerate(labels):
        if b is not None:expected[k].update(digest(z) for z in m.entries(c,actions[b]))
rows.append('const FIXED:[FixedRow;8]=[R0,R1,R2,R3,R4,R5,R6,R7];')
rows.append('const ATOMS:[&[&str];32]=[\n'+',\n'.join(atoms)+'];')
rows.append('const EXPECTED:[&[(&str,u32)];4]=[')
for counter in expected:
    rows.append('&['+','.join(f'("{k}",{v})' for k,v in sorted(counter.items()))+'],')
rows.append('];')
print('\n'.join(rows))
