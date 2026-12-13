from pathlib import Path
import kernel as k,sys,tempfile,ctypes as ct,json
p=Path(__file__).resolve().parent
k.kernels.clear()
k.port('score',dict(word=k.feat,phrase=k.feat,chars=k.feat),False,
 lambda c,s,a,l,w,b,h:a('add',a('add',w,a('mul',2,b)),a('mul',7,h)),lambda w,b,h:w+2*b+7*h)
(p/'build').mkdir(exist_ok=True)
dst=p/'build'
f=k.build(dst,dst)
for row in json.loads((p/'requests.json').read_bytes()):
    for i,w,b,h,v in row['facts']:
        assert f['score'](w,b,h)==w+2*b+7*h
print((dst/'native.json').read_text(),flush=True)
