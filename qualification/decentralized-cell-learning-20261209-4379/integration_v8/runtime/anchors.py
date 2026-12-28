"""Cross-execution overlap, only 24 calibration inputs. No permission to merge encoder epochs."""
from pathlib import Path
import json,tarfile,struct,math,hashlib
root=Path(__file__).resolve().parent
def read(p):
    evidence=json.loads((p/'VERIFIED.json').read_bytes())
    rows=json.loads((p/'PANEL.json').read_bytes())
    q=(p/'q24.bin').read_bytes()
    with tarfile.open(p/('qwen_route_panel.tar.xz' if p==root else 'qwen_route_confirm.tar.xz')) as t:
        fp=t.extractfile('LAST_TOKEN.f32le').read()
        calls=json.loads(t.extractfile('ROWS.json').read())
        identity=json.loads(t.extractfile('ENCODER_IDENTITY.json').read())['identity']
    assert hashlib.sha256(q).hexdigest()==evidence['q24_sha256']
    assert hashlib.sha256(fp).hexdigest()==evidence['raw_sha256']
    assert [r['key'] for r in rows]==[r['key'] for r in calls]==evidence['keys']
    return identity,{row['key']:(row,calls[i],fp[4096*i:4096*(i+1)],q[4096*i:4096*(i+1)]) for i,row in enumerate(rows)}
old,a=read(root);new,b=read(root/'confirm')
common=sorted(set(a)&set(b));assert len(common)==24
out=[]
for key in common:
    r,x,f,q=a[key];s,y,g,p=b[key]
    assert r==s and r['split']=='train'
    assert x['token_ids']==y['token_ids'] and x['input_digest']==y['input_digest']
    out.append(dict(key=key,fp_equal=f==g,q_equal=q==p,max_abs_fp=max(abs(t-u) for t,u in zip(struct.unpack('<1024f',f),struct.unpack('<1024f',g))),
             max_abs_q=max(abs(t-u) for t,u in zip(struct.unpack('<1024i',q),struct.unpack('<1024i',p)))))
res=dict(raw_identical=sum(t['fp_equal'] for t in out),quantized_identical=sum(t['q_equal'] for t in out),
         max_fp=max(t['max_abs_fp'] for t in out),max_q=max(t['max_abs_q'] for t in out),
         changed_identity_fields=[k for k in old if old[k]!=new[k]],records=out)
print({k:v for k,v in res.items() if k!='records'})
with (root/'ANCHORS.json').open('x') as f:json.dump(res,f,indent=2)
