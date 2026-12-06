import hashlib,importlib.util,numpy as np,warnings
from pathlib import Path
p=Path('qualification/deepafl_rank_reduction_20261205_f0372/kernels.py')
raw=p.read_bytes();ns={};exec(compile(raw,str(p),'exec'),ns)
for magnitude in (1e154,1e200):
 f=np.array([[magnitude]]);w=np.array([[magnitude]]);r=np.array([[1.]])
 for name in ('dense_update','reduced_update'):
  with warnings.catch_warnings(record=True) as logs:
   warnings.simplefilter('always')
   try:
    result=ns[name](f,r,w,1.);om=ns['materialize'](result)
    print({'source_sha':hashlib.sha256(raw).hexdigest(),'magnitude':magnitude,'arm':name,'returned':True,'omega':repr(om),'delta':repr(result['delta']),'warnings':[str(x.message) for x in logs]})
   except Exception as e: print({'magnitude':magnitude,'arm':name,'returned':False,'error':repr(e)})
