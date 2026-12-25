#!/usr/bin/env python3
"""Four fixed artificial domain-bound checks; no model inputs or optimizer."""
import hashlib,time
from fractions import Fraction as F
from pathlib import Path
from event_io import need,write_json
from quantization_robust_lp import rn_domain_bound,F32_OVERFLOW_MIDPOINT

def main():
    public=Path(__file__).resolve().parent
    start=time.perf_counter();cpu=time.process_time();rows=[]
    cases=[
      ('exact-half-binade',F(1,2),F(1,1<<25),-1),
      ('below-half-binade',F(1,2)-F(1,1<<100),F(1,1<<26),-2),
      ('minimum-subnormal-domain',F(1,1<<149),F(1,1<<150),-149)]
    for name,maximum,expected,expected_e in cases:
        value,exponent=rn_domain_bound(maximum)
        need(value==expected and exponent==expected_e,'Artificial domain bound: '+name)
        rows.append({'name':name,'maximum_exact':str(maximum),'delta_exact':str(value),'exponent':exponent,'passed':True})
    rejected=False
    try:rn_domain_bound(F32_OVERFLOW_MIDPOINT)
    except ValueError:rejected=True
    need(rejected,'Overflow midpoint rejected')
    rows.append({'name':'overflow-midpoint-domain','passed':True,'rejection':'ValueError'})
    result={'schema':'hepta.q147-quantization-domain.artificial-qualification.v1','passed':True,
      'artificial_cases':4,'model_data_reads':0,'model_Q_conversions':0,'optimizer_calls':0,
      'Actor_DP_calls':0,'rows':rows,'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu,
      'source':{name:hashlib.sha256((public/name).read_bytes()).hexdigest()
        for name in ('quantization_robust_lp.py','qualify_domain_bound.py')}}
    write_json(public.parent/'private/preparation/DOMAIN_BOUND_QUALIFICATION.private.json',result)
    print('Four artificial domain-bound checks passed; model/optimizer/Actor/DP calls0.')

if __name__=='__main__':main()
