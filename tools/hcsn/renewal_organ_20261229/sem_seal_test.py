import tempfile,sys,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sem_frozen as s
from terminal_wire import send,MID
from slot_core import frame_words
rng=np.random.default_rng(9)
with tempfile.TemporaryDirectory() as d:
 r=Path(d)
 calls=[]
 def fake(folder,kind,split,what):
  calls.append((kind,split,what))
  if what=='x':return rng.normal(size=(20,784 if kind=='image' else 4096))
  return np.arange(20)%10
 old_field,old_shapes=s.field,s.SHAPES
 s.field=fake
 s.SHAPES={k:(20,20,20) for k in s.KINDS}
 for k in s.KINDS:
  for i,v in enumerate(s.SPLITS):
   a=rng.integers(MID-15000,MID+15000,size=(20,64)) if k=='image' else frame_words(rng.random((20,64)),rng.integers(64,size=(20,64)))
   (r/(k+'_'+v+'.bin')).write_bytes(b''.join(send(x,k,20*i+j)for j,x in enumerate(a)))
 token=s.capture(r,r,r/'out')
 assert [c for c in calls if c[2]=='label']==[('image','train','label'),('speech','train','label')]
 q=s.evaluate(r,r/'out',token)
 print(q['manual_digest'],q['fitted']['speech']['dimension'])
 for f in ['votes.npz','image.npz','speech.npz','hand.npz','seal.json']:
  p=r/'out'/f;b=p.read_bytes();p.write_bytes(b+b'!')
  try:s.evaluate(r,r/'out',token)
  except ValueError:pass
  else:raise ValueError(f)
  p.write_bytes(b)
 print('corruption refusals: 5')
 s.field,s.SHAPES=old_field,old_shapes
