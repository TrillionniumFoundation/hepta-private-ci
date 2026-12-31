"""Exact finite-event comparison; no model, optimizer or market data."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,time
from verify_ndu_structure import sqrt_interval,record,decimal
ROOT=Path(__file__).resolve().parent

def save(path,value):
    with path.open('x',encoding='utf8') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())

def main():
    beta=F.from_float(.1);mu=F(4,125)
    names=['verify_reset_state.py','RESET_STATE_AND_GLOBAL_NDU_ZH.md','verify_ndu_structure.py']
    sources={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names}
    protocol={'schema':'hepta.reset-state.exact-protocol.v1','sources':sources,
              'beta':record(beta),'epsilon':1,'mu':record(mu),'policies':['SS','SR','RS','RR'],
              'order':'action at w=-1, then at w=+1','model_calls':0,'training_steps':0,'market_data_reads':0}
    save(ROOT/'RESET_PROTOCOL.declared.json',protocol)
    start=time.monotonic();cpu=time.process_time();rows={}
    for name in protocol['policies']:
        law=[]
        for w,action in zip((F(-1),F(1)),name,strict=True):
            if action=='S':law.append((F(1,2),w))
            else:law.extend(((F(1,4),w+mu-1),(F(1,4),w+mu+1)))
        assert sum(p for p,_ in law)==1
        mean=sum(p*w for p,w in law);second=sum(p*w*w for p,w in law);variance=second-mean*mean
        assert variance>=0
        sl,su=sqrt_interval(1+variance);lower=mean-beta*su;upper=mean-beta*sl
        rows[name]={'law':[{'probability':record(p),'terminal':record(w)} for p,w in law],
                    'mean':record(mean),'second_moment':record(second),'variance':record(variance),
                    'NDU_lower':record(lower),'NDU_upper':record(upper),
                    'NDU_decimal_interval':[decimal(lower),decimal(upper)]}
    def val(name,key):
        r=rows[name][key];return F(int(r['numerator']),int(r['denominator']))
    assert all(val('RS','NDU_lower')>val(n,'NDU_upper') for n in ('SS','SR','RR'))
    assert val('RR','NDU_lower')>val('SS','NDU_upper')
    lo=val('RS','NDU_lower')-val('RR','NDU_upper');hi=val('RS','NDU_upper')-val('RR','NDU_lower')
    assert lo>0
    assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==s for n,s in sources.items())
    result={'schema':'hepta.reset-state.exact-result.v1','status':'PASS_EXACT_FINITE_POLICY_COMPARISON',
            'protocol_sha256':hashlib.sha256((ROOT/'RESET_PROTOCOL.declared.json').read_bytes()).hexdigest(),
            'policies':rows,'best_wealth_aware':'RS','best_state_only':'RR',
            'strict_gap_lower':record(lo),'strict_gap_upper':record(hi),
            'strict_gap_decimal_interval':[decimal(lo),decimal(hi)],
            'randomized_extension':'analytic convex-in-law argument in companion note',
            'source_identities_unchanged':True,'model_calls':0,'training_steps':0,'market_data_reads':0,
            'wall_seconds':time.monotonic()-start,'CPU_seconds':time.process_time()-cpu}
    save(ROOT/'RESET_RESULT.json',result)
    print(json.dumps({'status':result['status'],'gap':result['strict_gap_decimal_interval'],'policies':len(rows)}))

if __name__=='__main__':main()
