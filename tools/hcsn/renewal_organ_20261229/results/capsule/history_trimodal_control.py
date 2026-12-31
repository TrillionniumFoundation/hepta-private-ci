"""Independent synthetic controls and a numerical integral check. CPU only."""
import hashlib, io, json, lzma, os, pathlib, runpy

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr, logsumexp

program = pathlib.Path(__file__).with_name("history_trimodal.py")
if hashlib.sha256(program.read_bytes()).hexdigest() != "cdd965b1a482b96799c326f210523121ce910acb3d8e8b9488bca1fb30b9cc56":
    raise ValueError("unexpected source")
lib = runpy.run_path(str(program))
PHRASES = lib["PHRASES"]
streams = lib["streams"]
boundary_gain = lib["boundary_gain"]
ARMS = lib["ARMS"]
forward = lib["forward"]
teacher = lib["teacher"]
greedy_audit = lib["greedy_audit"]


def check_gain(g):
    # Integrate the positive-half-line image kernel, independently of the
    # algebraic moment used in boundary_gain. Tail beyond 4 is negligible.
    import math
    vol, rate = .23, .08
    mu = .06-.5*vol**2
    k = (math.sqrt(mu**2+2*vol**2*rate)-mu)/vol**2
    def integral(q):
        d = math.sqrt(mu**2+2*vol**2*q)
        def f(x):
            return sum(math.exp(-x*(k+(mu+a)/vol**2))*ndtr((a-x)/vol)
                       for a in (d,-d))
        return quad(f,0,4,epsabs=1e-13,epsrel=1e-13)[0]
    f0,fq = integral(0.), integral(.09)
    def v(mult):
        par = 61.68*mult
        ua = 6.39/.09
        return ((.73*6.39+par-ua)/k +
                math.exp(-.09)*(par-ua)*(f0-1/k)+ua*fq)
    assert abs(v(1.65)/v(1.)-1-g) < 1e-12


if not __debug__:
    raise ValueError("assertions required")
rng=np.random.default_rng(82614)
phrases=list(PHRASES)
ids=np.array([f"{s}_{p}"for s in range(3)for p in phrases])
part=np.repeat(np.arange(3),len(phrases))
b=io.BytesIO()
np.savez(b,nibbles=rng.integers(0,256,size=(len(ids),16),dtype=np.uint8),ids=ids,split=part)
parts,meta=streams(lzma.compress(b.getvalue()))
x,y,modes=parts[2]
gain=boundary_gain()
assert 0<gain<1
check_gain(gain)
results = []
for kind in ARMS:
 def W(*d):return rng.normal(size=d)*.1
 d=8
 w={"embed.weight":W(90,d),"pos.weight":W(50,d),"logits.weight":W(90,d),"logits.bias":W(90)}
 for j in range(2):
  p=f"cells.{j}."
  for name,o,i in (("projection",d,d),("qkv",d*3,d),("out",d,d),("ff.1",2*d,d),("ff.3",d,2*d)):
   w[p+name+".weight"]=W(o,i)
   w[p+name+".bias"]=W(o)
  for name in ("norm","ff.0"):
   w[p+name+".weight"]=np.ones(d)
   w[p+name+".bias"]=np.zeros(d)
  w[p+"leak"]=W(d)
  w[p+"table"]=rng.uniform(0,1,size=(2049,3))
 z=forward(x,w,kind,gain)
 assert z.shape==(36,17,90)and np.isfinite(z).all()
 for t in [1,4,10,16]:
  assert np.allclose(forward(x[:,:33+t],w,kind,gain),z[:,:t],rtol=1e-10,atol=1e-10)
  alt=x.copy();alt[:,33+t:]=0
  assert np.allclose(forward(alt,w,kind,gain)[:,:t],z[:,:t],rtol=1e-10,atol=1e-10)
 choices=z.argmax(2)
 logp=np.take_along_axis(z,np.maximum(0,y)[...,None],2)[...,0]-logsumexp(z,axis=2)
 test=teacher(x,y,w,kind,gain,{"logp":logp,"teacher_choice":choices})
 assert test["teacher_top1_differences"]==0 and test["max_logp_error"]<1e-12
 check=greedy_audit(x,modes,w,kind,gain,choices)
 results.append(kind)

bad = ids.copy()
bad[len(phrases)] = bad[0]
b = io.BytesIO()
np.savez(b, nibbles=np.zeros((len(bad),16),dtype=np.uint8), ids=bad, split=part)
try:
    streams(lzma.compress(b.getvalue()))
except ValueError as err:
    assert str(err)=="split leakage"
else:
    raise AssertionError("leaking split accepted")
print(json.dumps(dict(checked=results, integral_gain=gain, cross_split_rejected=True,
                      causal_prefix_lengths=[1,4,10,16]),sort_keys=True))
