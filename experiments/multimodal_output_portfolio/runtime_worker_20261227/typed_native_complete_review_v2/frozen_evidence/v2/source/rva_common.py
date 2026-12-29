"""Bounded readonly audit primitives; no scientific implementation imported."""
import hashlib,json,math,os,stat,struct,time
from pathlib import Path
from fractions import Fraction
import numpy as np

CHECKS=[]; ERRORS=[]; START=time.monotonic(); LIMIT=180.; OUT=None
TOL=Fraction(1,1<<42)
def gate():
    if time.monotonic()-START>LIMIT: raise RuntimeError('Readonly audit cooperative180s boundary')
def check(label,passed,detail=None):
    gate();row={'label':label,'passed':bool(passed)}
    if detail is not None:row['detail']=detail
    CHECKS.append(row)
    if not passed:raise ValueError('Readonly check: '+label)
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse(raw):
    def pairs(rows):
        d={}
        for k,v in rows:
            if k in d:raise ValueError('Duplicate JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('JSON nonfinite')))
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def put(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=raw:raise IOError('Create-only original readback differs')
    return identity(raw)
def jsonout(name,value):return put(OUT/name,canonical(value))
def token(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(path,pin,limit=2<<20):
    path=Path(path)
    if path.is_symlink():raise ValueError('No symbolic original')
    with path.open('rb') as f:
        b=os.fstat(f.fileno())
        if not stat.S_ISREG(b.st_mode) or b.st_size>limit:raise ValueError('Bounded regular original')
        raw=f.read(limit+1);a=os.fstat(f.fileno())
    check('file:'+path.name,token(a)==token(b) and identity(raw)==pin)
    return raw
def stream_identity(path,pin):
    path=Path(path)
    if path.is_symlink():raise ValueError('Regular original journal')
    h=hashlib.sha256();n=0
    with path.open('rb') as f:
        b=os.fstat(f.fileno())
        if not stat.S_ISREG(b.st_mode) or b.st_size>300<<20:raise ValueError('Original journal size bound')
        while chunk:=f.read(1<<20):gate();h.update(chunk);n+=len(chunk)
        a=os.fstat(f.fileno())
    row={'bytes':n,'sha256':h.hexdigest()}
    check('journal_stream_identity',token(a)==token(b) and row==pin)
    return {'identity':row,'stat_token':list(token(a))}
def unwrap(v):
    if type(v) is dict and 'content' in v:
        for c in v['content']:
            if c.get('type')=='text':
                try:return parse(c['text'].encode())
                except (ValueError,TypeError):pass
    return v
def normal(req,start,status,logs,job):
    start,status,logs=map(unwrap,(start,status,logs));j=start['job']
    check('normal job request identity',j['id']==job and status['job_id']==job and logs['job_id']==job and start['reused'] is False and start['launch']['ok'] is True)
    for k in ('host','executable','args','cwd','idempotency_key'):check('normal request '+k,j[k]==req[k])
    check('normal complete exit0',status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not any(status[k] for k in ('automatic_retry','cancelled','timed_out')))
    for k in ('stdout','stderr'):
        r=logs[k];raw=bytes.fromhex(r['bytes_hex']);n=len(raw)
        check('normal exact '+k,r['offset']==0 and r['next_offset']==r['size']==n and r['eof'] and r['text'].encode()==raw and status['log_bytes'][k]=={'seen':n,'stored':n} and status['log_synced'][k] and not status['log_truncated'][k] and status['log_errors'][k] is None)
    return {'job':job,'stdout_bytes':logs['stdout']['size'],'stderr_bytes':logs['stderr']['size']}
def f(x):
    x=float(x)
    if not math.isfinite(x):raise ValueError('Finite original numerical word')
    return Fraction.from_float(x)
def fw(x):return struct.pack('>d',float(x)).hex()
def le(x):return struct.pack('<d',float(x)).hex()
def unword(x):
    if type(x) is not str or len(x)!=16:raise ValueError('Wire F64 word')
    v=struct.unpack('>d',bytes.fromhex(x))[0];f(v);return v
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def close(label,actual,reference,rows):
    a=f(actual);reference=Fraction(reference);err=abs(a-reference);tol=TOL*(1+abs(reference))
    row={'label':label,'actual_f64_be':fw(actual),'exact_reference':rat(reference),'absolute_error':rat(err),'tolerance':rat(tol),'passed':err<=tol}
    rows.append(row);check(label,row['passed']);return row
def words(a):return {'dtype':a.dtype.str,'shape':list(a.shape),'c_order_sha256':hashlib.sha256(a.tobytes(order='C')).hexdigest()}
def eq(a,b):
    seen=set()
    def go(x,y):
        if type(x) is not type(y):return False
        key=(id(x),id(y))
        if key in seen:return True
        seen.add(key)
        if isinstance(x,np.ndarray):return x.dtype.str==y.dtype.str and x.shape==y.shape and x.tobytes(order='C')==y.tobytes(order='C')
        if isinstance(x,np.generic):return x.dtype==y.dtype and x.tobytes()==y.tobytes()
        if type(x) is float:return le(x)==le(y)
        if type(x) is dict:return x.keys()==y.keys() and all(go(x[k],y[k]) for k in x)
        if type(x) in (tuple,list):return len(x)==len(y) and all(go(u,v) for u,v in zip(x,y))
        return x==y
    return go(a,b)
def projection(v):
    if type(v) is float:return {'f64_le':le(v),'float_hex':v.hex()}
    if isinstance(v,np.ndarray):return words(v)
    if isinstance(v,np.generic):return {'numpy_dtype':v.dtype.str,'raw_hex':v.tobytes().hex()}
    if type(v) is Fraction:return rat(v)
    if type(v) is bytes:return {'bytes':len(v),'sha256':hashlib.sha256(v).hexdigest()}
    if type(v) is dict:return {'dict_items':[[projection(k),projection(x)] for k,x in v.items()]}
    if type(v) in (tuple,list):return {type(v).__name__:[projection(x) for x in v]}
    return v
