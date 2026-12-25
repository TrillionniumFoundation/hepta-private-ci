import gzip,hashlib,json,math,signal,time
from fractions import Fraction as F
from pathlib import Path
def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_json(path):
    raw=Path(path).read_bytes();return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)
def encoded(x):
    if isinstance(x,F):return str(x)
    raise TypeError(type(x).__name__)
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,default=encoded,allow_nan=False)+'\n').encode()
def write_json(path,value,compressed=False):
    raw=canonical(value)
    if compressed:raw=gzip.compress(raw,mtime=0)
    with Path(path).open('xb') as f:f.write(raw)
    return {'bytes':len(raw),'sha256':sha(raw)}
def save_npz(np,path,**arrays):
    with Path(path).open('xb') as f:np.savez_compressed(f,**arrays)
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}
def load_npz(np,path,keys):
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in keys}
class BudgetExpired(TimeoutError):pass
class Budget:
    def __init__(self,seconds):
        self.start=time.perf_counter();self.deadline=self.start+seconds;self.rows=[];self.current=None
        signal.signal(signal.SIGALRM,self.expire)
    def expire(self,_s,_f):raise BudgetExpired('Frozen stage/total wall limit: '+str(self.current))
    def begin(self,name,seconds):
        need(self.current is None,'Overlapping budget stage');remaining=self.deadline-time.perf_counter()
        if remaining<=0:raise BudgetExpired('Total scientific wall budget exhausted')
        self.current=name;self.stage_wall=time.perf_counter();self.stage_cpu=time.process_time()
        signal.setitimer(signal.ITIMER_REAL,min(seconds,remaining))
    def end(self,status='completed'):
        signal.setitimer(signal.ITIMER_REAL,0)
        if self.current is not None:self.rows.append({'stage':self.current,'status':status,'wall_seconds':time.perf_counter()-self.stage_wall,'cpu_seconds':time.process_time()-self.stage_cpu});self.current=None
    def close(self,status='interrupted'):self.end(status)
