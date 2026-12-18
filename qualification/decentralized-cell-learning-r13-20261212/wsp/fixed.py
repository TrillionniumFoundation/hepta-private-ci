"""Independent fixed point evaluation in another process with generation checks."""
from compare import *
import struct
from fractions import Fraction
LIMIT=8*(1<<24)
def encode(m,gen):
 unit=24
 while True:
  w=[np.rint(weight*(1<<unit)).astype('<i8')for _,weight in m]
  if max(np.maximum(u*sgn,0).sum(0).max()for u in w for sgn in [-1,1])<=LIMIT:break
  unit-=1
  if unit<0:raise ValueError('range')
 masks=np.r_[1<<np.arange(61),0,(1<<A)|(1<<B)].astype('<u8')
 wire=struct.pack('<Q',gen)
 for (ids,_),v in zip(m,w):
  tiled=np.zeros((31,318),'<i8');tiled[:14]=v.T[:14];tiled[16:29]=v.T[14:]
  wire+=masks[ids].tobytes()+tiled.tobytes()
 return wire,w,unit
def check(proc,td,gen,te,payload):
 xx=X[te].astype('u8')@(1<<np.arange(61)).astype('u8')
 path=td/'new';path.write_bytes(payload);path.replace(td/'live')
 proc.stdin.write(struct.pack('<QQ',gen,len(xx))+xx.astype('<u8').tobytes());proc.stdin.flush()
 generation=struct.unpack('<Q',proc.stdout.read(8))[0]
 if generation==0:return None
 assert generation==gen
 return np.frombuffer(proc.stdout.read(len(te)*27*8),'<i8').reshape(len(te),27)
def resolve(m,w,te,arr):
 top=arr.argmax(1);gap=arr.max(1)-np.partition(arr,-2,axis=1)[:,-2]
 definite=np.zeros(len(te),bool)
 for d,((ids,W),V) in enumerate(zip(m,w)):
  ix=np.where(X[te,47]==d)[0];u=feat(X[te[ix]],ids)
  assert np.array_equal(u@V,arr[ix])
  definite[ix]=gap[ix]>u.sum(1)
  for i in np.flatnonzero(~definite[ix]):
   # Evaluate the learned floating point parameters as exact dyadic numbers on binary activations.
   v=W[u[i]>0]
   totals=[sum(map(Fraction,row))for row in v.T]
   top[ix[i]]=int(totals.index(max(totals)))
 return top,definite
def run(strict):
 h=native();events=[];raw_out=np.full((11,len(y)),255,dtype='u1');adapt=raw_out.copy();cert=np.zeros_like(adapt)
 prefix='purged' if strict else 'events'
 saved=np.load(D/(prefix+'.npz'))['direct']
 previous=json.loads((D/(prefix+'.json')).read_text())['events']
 with tempfile.TemporaryDirectory()as temp:
  td=Path(temp);exe=td/'score'
  subprocess.run(['g++','-O3','-Wall','-Wextra','-Werror','-std=c++17',str(D/'reader.cpp'),'-o',str(exe)],check=True)
  proc=subprocess.Popen([str(exe),str(td/'live')],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
  gen=0
  for i,blocks,te in splits(strict):
   ed=Editor(h)
   for j,op in enumerate(OPS):
    ed.change(blocks[abs(op)],1 if op>=0 else -1);m=ed.fit()
    assert hashlib.sha256(dump(m)).hexdigest()==previous[gen]['digest']['direct']
    gen+=1
    wire,w,scale=encode(m,gen)
    if gen>1:assert check(proc,td,gen,te[:1],prev) is None
    assert check(proc,td,gen,te[:1],wire[:-1])is None
    arr=check(proc,td,gen,te,wire)
    assert arr is not None
    assert check(proc,td,gen,te[:1],wire)is None
    prev=wire
    raw_out[j,te]=arr.argmax(1)
    adapt[j,te],cert[j,te]=resolve(m,w,te,arr)
    if i==0 and j==5 and not strict:
     np.savez_compressed(D/'sample.npz',wire=np.frombuffer(wire,'u1'),gen=np.int64(gen),bits=np.int64(scale),test=te,logits=arr)
    events.append([i,j,gen,len(te),scale,int(arr.max()),int(arr.min()),int(cert[j,te].sum()),int(np.sum(saved[j,te]!=raw_out[j,te])),int(np.sum(saved[j,te]!=adapt[j,te])),hashlib.sha256(wire).hexdigest()])
  proc.stdin.close();assert proc.wait(timeout=10)==0
 assert raw_out.max()<27 and adapt.max()<27
 info=dict(n=adapt.size,raw_disagree=int(np.sum(raw_out!=saved)),adapt_disagree=int(np.sum(adapt!=saved)),wire_bytes=len(wire),fallback=int((cert==0).sum()),blocked=3*gen-1,scales=np.unique([r[4]for r in events],return_counts=True)[1].tolist(),bits=sorted(set(r[4]for r in events)))
 print(info,flush=True)
 (D/('fixed_'+prefix+'.json')).write_text(json.dumps(dict(**info,events=events),separators=(',',':')))
 np.savez_compressed(D/('fixed_'+prefix+'.npz'),raw=raw_out,adapt=adapt,definite=cert)
if __name__=='__main__':
 for strict in [False,True]:run(strict)
