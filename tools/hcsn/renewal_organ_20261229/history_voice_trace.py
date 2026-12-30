"""Recompute actual float64 inference drives separately from the input-format diagnostic."""
import sys,runpy,json,hashlib
from pathlib import Path
p=Path(__file__).with_name("history_voice_infer.py")
if hashlib.sha256(p.read_bytes()).hexdigest()!='27392b611909eb2b6e7bc353e25d2ca728a36bbca507363e382f05d510ac4479':raise ValueError()
s=runpy.run_path(str(p));np=s['np'];sha=s['sha'];drive=s['phonetic_drive']
x=np.fromfile(sys.argv[1],dtype='<f4').reshape(4620,6,16)
if sha(x.tobytes())!='924c1a82be310ee4bcb47ad61614b0e764b9b288ffa51da0fead43a8cec5e60c':raise ValueError()
a=drive(x);b=drive(x.astype(float))
proof=dict(input_f32=sha(a.astype('<i4').tobytes()),actual_f64=sha(b.astype('<i4').tobytes()),
           changed=int((a!=b).sum()),max_abs=int(np.abs(a-b).max()))
h={True:hashlib.sha256(),False:hashlib.sha256()}
for i in range(0,len(x),192):
    seq=drive(x[i:i+192].astype(float));assert np.array_equal(seq,b[i:i+192])
    for fb,ctx in h.items():
        q=s['bank'](seq.reshape(-1,6,2),fb)
        ctx.update(q.astype('<i4').tobytes())
proof.update(messages32=h[True].hexdigest(),silent32=h[False].hexdigest())
print(json.dumps(proof))
with Path(sys.argv[2]).open('x')as f:json.dump(proof,f,separators=(',',':'));f.write('\n')
