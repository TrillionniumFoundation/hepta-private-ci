"""Post-hoc paired comparison to each trained snapshot. No training or selection."""
import sys,runpy,json,hashlib
from pathlib import Path
p=Path(__file__).with_name('history_voice_snapshot.py')
s=runpy.run_path(str(p),run_name='frozen_control')
sha=s['sha'];np=s['np'];need=s['check']
root,pred,out=sys.argv[1:4]
meta=json.loads(Path(root+'.json').read_bytes())
baseline=Path(pred)/'ordered.u8'
need(sha(baseline.read_bytes())=='b66f9938d186ce75714512263f447dd174c02c0cd85cddc4cd57117a48cea5ca')
xf=Path(root+'.f32').read_bytes();yf=Path(root+'.u8').read_bytes()
need(sha(xf)==meta['x']=='924c1a82be310ee4bcb47ad61614b0e764b9b288ffa51da0fead43a8cec5e60c' and sha(yf)==meta['y']=='73a0cf2f7f24cb81ff0391d27de793e7e115e8e1b825dcf207d9357c25588ea2')
x=np.frombuffer(xf,dtype='<f4').reshape(-1,6,16).astype(float)
y=np.frombuffer(yf,dtype='u1');d=np.frombuffer(baseline.read_bytes(),dtype='u1')
law,p=s['readflat'](Path(root+'.weights').read_bytes())
arms=['keep','joint','bp','ridge']
r={a:[]for a in arms}
for seed,w in p.items():
    frozen=s['all_scores'](x,w,law)
    for a in arms:r[a].append(frozen[a].argmax(1))
panels={}
for k,m in meta['panels'].items():
    b=m['offset'];j=slice(b,b+m['n']);ok=d[j]==y[j]
    def tab(z):
        c=z[j]==y[j]
        return [int(c.sum()),int((ok&~c).sum()),int((c&~ok).sum())]
    panels[k]={a:[tab(v)for v in r[a]]for a in arms}
print(panels['SpeechOfficial'])
with Path(out).open('x')as f:
    json.dump(dict(seeds=list(p),trained_to_ordered=panels),f,separators=(',',':'));f.write('\n')
