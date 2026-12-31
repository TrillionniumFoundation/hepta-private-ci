"""Export the already-authored bilingual conditions; evaluate our synthetic requests only."""
from mass_prompts import Extension
from mass_fetch import sha,need
import numpy as np, json
def run(d,weight):
    lex=Extension()
    lines=[str(lex.lookup['sumexp'])]
    for i,en,zh in lex.words+[(i,e,z)for i,(_,_,e,z)in enumerate(lex.items,lex.cut)]:
        line=str(i)+'|'+','.join(en)+'|'+','.join(zh)
        need(line.count('|')==2,'delim')
        lines.append(line)
    for i,ids in lex.cross:lines.append(str(i)+'|'+' '.join(map(str,ids)))
    p=d/'terms.txt';p.open('xb').write(('\n'.join(lines)+'\n').encode())
    print(p.name,sha(p.read_bytes()),p.stat().st_size,flush=True)
    req=[line.split('\t')for line in (d/'requests.tsv').read_text().splitlines()]
    X=lex.batch([z[1]for z in req]).astype('<i4')
    y=np.array([int(r[0])for r in req])
    need(sha(weight.read_bytes())=='9c75822d9ba744d9b27b369727a11d1c5e45b1993becbff74e62907870976417','weight')
    import hashlib,struct
    dg=hashlib.sha256()
    snapshots=[]
    with np.load(weight,allow_pickle=False)as f:
        for name in ['before','after','complete']:
            logits=X@f[name].astype('<i4')
            pred=logits.argmax(1)
            print(name,int((pred==y).sum()),pred.tolist(),flush=True)
            print(sha(pred.astype('u1').tobytes()),sha(logits.max(1).astype('<i4').tobytes()))
            state=[]
            for i,code in enumerate(pred):
                dg.update(struct.pack('<Bi',int(code),int(logits[i,code])))
                if y[i]==code:
                    state.append(str(i)+'\t'+str(code)+'\t'+req[i][2]+'\t'+req[i][3]+'\n')
            snapshots.append(sha(''.join(state).encode()))
    need(dg.hexdigest()=='70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88','decisions')
    need(snapshots==['26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37','7782c3d8d623870fcc0a8c83724525af3cfff1b6b5ae9114a7d8be9424c2d733','7782c3d8d623870fcc0a8c83724525af3cfff1b6b5ae9114a7d8be9424c2d733'],'database')
    need(sha(p.read_bytes())=='6303847fae52d146e4c7722363cbe91a6195163dbb6d17144492eb98dd0a63e9','terms')
    print('decisions',dg.hexdigest(),flush=True)
