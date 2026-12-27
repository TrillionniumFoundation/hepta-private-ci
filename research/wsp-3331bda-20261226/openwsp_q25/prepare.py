"""Build an external public-scoring subset independently, after sealing."""
import sys,ast,json,hashlib,zlib
from pathlib import Path
from prompts import TASKS
SCORE='53a8c57fec88721e53f252bfbdf57e9f3dc520fd27b8485c4fb5f111324b8cd0'
GSM='3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14'
sha=lambda b:hashlib.sha256(b).hexdigest()
def assemble(root,gsm):
    src=(root/'scoring/node/score_write.py').read_bytes()
    assert sha(src)==SCORE and sha(gsm)==GSM
    data={}
    for node in ast.parse(src).body:
        if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ['NOUNS','ADJS']:
            data[node.targets[0].id]=ast.literal_eval(node.value)
    assert len(data['NOUNS'])==30 and len(data['ADJS'])==20
    data['keys']={}
    data['pins']={}
    for k in TASKS:
        raw=(root/'tasks/v8'/(k+'.json')).read_bytes()
        meta=json.loads(raw)
        assert meta['id']==k and meta['slots']['M1']['base']=='hf:Qwen/Qwen2.5-0.5B-Instruct'
        b=(root/'keys/v8'/(k+'.json')).read_bytes()
        key=json.loads(b)
        data['pins'][k]=[sha(raw),sha(b)]
        assert key==dict(id=k,scorer='write')
        data['keys'][k]=meta['write_task']
    rows=[json.loads(r)['question'] for r in gsm.splitlines()]
    assert len(rows)==1319
    data.update(nll=rows[700:800],head=rows[600:660],source=GSM,score=SCORE)
    return zlib.compress(json.dumps(data,sort_keys=True,separators=(',',':')).encode(),9)
if __name__=='__main__':
    assert __debug__
    b=assemble(Path(sys.argv[1]),Path(sys.argv[2]).read_bytes())
    dest=Path(sys.argv[3])
    if dest.exists():assert dest.read_bytes()==b
    else:
        with dest.open('xb') as f:f.write(b)
    print(len(b),sha(b))
