"""Draft frozen-replay support; no model, graph or experiment at import."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,sys

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def serial(v):
    if isinstance(v,F):return str(v)
    if isinstance(v,dict):return {str(k):serial(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [serial(x) for x in v]
    return v
def canonical(v):return json.dumps(serial(v),sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def pmf(d):return {'calls':str(d['calls']),'payoff':[[str(r),str(m)] for r,m in sorted(d['payoff'].items())]}
def support(cert,d,eta):
    return sum((m*cert.utility(r,eta) for r,m in d['payoff'].items()),F(0))-cert.COST*d['calls']-cert.RISK*eta
def decode_pmf(row):return {'calls':F(row['calls']),'payoff':{F(r):F(m) for r,m in row['payoff']}}

class Rejection(RuntimeError):
    def __init__(self,reason,evidence):self.evidence={'reason':reason,**evidence};super().__init__(reason)

def checked(row):
    raw=Path(row['local_path']).read_bytes()
    if pin(raw)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('identity '+row['local_path'])
    return raw

def authorize(protocol,authority):
    raw=Path(protocol).read_bytes();p=json.loads(raw);a=json.loads(Path(authority).read_bytes())
    if p['state']!='FROZEN_DEVELOPMENT_DIAGNOSTIC':raise ValueError('not frozen')
    if a['protocol']!=pin(raw) or not a['publication_readback_verified']:raise ValueError('authority')
    if a['request_key']!=p['local_execution_identity']['request_key']:raise ValueError('request key')
    for row in p['sources'].values():checked(row)
    return p,raw

def runtime_check(p):
    import numpy,scipy,scipy.linalg,threadpoolctl
    expected=json.loads(checked(p['local_environment_preflight']))
    pools=threadpoolctl.threadpool_info()
    got={'python':sys.version.split()[0],'numpy':numpy.__version__,'scipy':scipy.__version__,
         'threadpoolctl':threadpoolctl.__version__,'threadpools':pools,
         'interpreter_executed':sys.executable,'affinity':sorted(os.sched_getaffinity(0))}
    for key in ('python','numpy','scipy','threadpoolctl','threadpools','interpreter_executed'):
        if got[key]!=expected[key]:raise ValueError('runtime '+key)
    if len(got['affinity'])!=1 or any(x['num_threads']!=1 for x in pools):raise ValueError('threads')
    for key,limit in ((resource.RLIMIT_CPU,(45,46)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20))):
        if resource.getrlimit(key)!=limit:raise ValueError('resource limit')
    got['nice']=os.getpriority(os.PRIO_PROCESS,0)
    got['integer_decimal_string_digits']=sys.get_int_max_str_digits()
    if got['integer_decimal_string_digits']!=p['numerical_profile']['integer_decimal_string_digits']:
        raise ValueError('integer decimal conversion cap')
    if got['nice']!=expected['nice']:raise ValueError('nice level')
    return got
