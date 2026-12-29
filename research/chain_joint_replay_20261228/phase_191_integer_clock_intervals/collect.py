import math
raw=getattr(time,'CLOCK_MONOTONIC_RAW',None)
if raw is None:raise RuntimeError('no CLOCK_MONOTONIC_RAW')
tick=lambda k:time.clock_gettime_ns(k)
m=time.CLOCK_MONOTONIC
w=time.CLOCK_REALTIME
def read_quad():
 a=tick(raw)
 b=tick(m)
 c=tick(w)
 d=tick(m)
 e=tick(raw)
 return [a,b,c,d,e]
resolution=[math.ceil(1e9*time.clock_getres(k)) for k in (raw,m,w)]
samples=[read_quad() for _ in range(64)]
assert all(v[0]<=v[4]and v[1]<=v[3]for v in samples)
assert all(v[4]<=u[0] and v[3]<=u[1] for v,u in zip(samples,samples[1:]))
print(json.dumps(dict(ns=resolution,points=samples),separators=(',',':')),flush=True)
