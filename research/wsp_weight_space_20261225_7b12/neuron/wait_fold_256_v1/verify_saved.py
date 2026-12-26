"""Independent inverse-CDF/hinge certificate on saved PMFs; no model or DP."""
from collections import defaultdict
from fractions import Fraction as F
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fraction_bytes(x):
    a,b=abs(x.numerator),x.denominator
    a=a.to_bytes(max(1,(a.bit_length()+7)//8),'big')
    b=b.to_bytes((b.bit_length()+7)//8,'big')
    return struct.pack('>BII',int(x<0),len(a),len(b))+a+b


def matches(x,r):
    q=x*(1<<48)
    assert r['sha256']==sha(fraction_bytes(x))
    assert r['Q48']==[q.numerator//q.denominator,-((-q.numerator)//q.denominator)]
    assert r['display']==float(x)


def quantile_risk(pmf):
    cdf,eta=F(0),None
    for loss,mass in sorted((-r,p) for r,p in pmf.items()):
        cdf+=mass
        if cdf>=F(19,20): eta=loss;break
    assert eta is not None
    strict=sum((p for r,p in pmf.items() if -r>eta),F(0))
    closed=sum((p for r,p in pmf.items() if -r>=eta),F(0))
    assert strict<=F(1,20)<=closed
    return eta,eta+20*sum((p*max(-r-eta,F(0)) for r,p in pmf.items()),F(0))


def run(archive,folder):
    start=time.process_time()
    raw=(folder/'RESULT.json').read_bytes()
    assert sha(raw)=='bd9b85d82c0494e08e8b46ac038092211db7fa6153ab8274f28e59dbcac162d8'
    result=json.loads(raw)
    cb=(folder/'CANDIDATES.private.json').read_bytes()
    assert len(cb)==result['candidate_file']['bytes'] and sha(cb)==result['candidate_file']['sha256']
    choices=json.loads(cb);assert len(choices)==256 and sum(x['eligible'] for x in choices)==25
    mb=(archive/'ALL_EVALUATIONS.json').read_bytes()
    assert sha(mb)=='59a5097c2eff9e6a676d6dffc09f3a23dc473f6871b491107adcedf4df32fff1'
    pools=defaultdict(lambda:defaultdict(F));calls=defaultdict(F);maxima=defaultdict(list)
    decoded=translated=0
    for entry,choice in zip(json.loads(mb)['records'],choices):
        b=(archive/entry['file']).read_bytes()
        assert len(b)==entry['bytes'] and sha(b)==entry['sha256']
        e=json.loads(gzip.decompress(b))
        assert e['name']==choice['name'] and e['split']==choice['split']
        for law in ('learned','independent'):
            old=defaultdict(F)
            for row in e['laws'][law]['e6']['pmf']:
                mass,reward=F(row['mass']),F(row['payoff']);assert mass>0
                old[reward]+=mass
            assert sum(old.values(),F(0))==1
            decoded+=1;old_n=F(e['laws'][law]['e6']['calls'])
            if choice['eligible']:
                fee=F(choice['total_edge_fee'])
                assert fee>=0 and old_n==1+choice['continuation_calls']
                new={r+fee:p for r,p in old.items()};new_n=F(1);translated+=1
            else:new,new_n=old,old_n
            for split,size in ((choice['split'],128),('all',256)):
                for label,dist,n in (('e6',old,old_n),('rewrite',new,new_n)):
                    for r,p in dist.items():pools[(law,split,label)][r]+=p/size
                    calls[(law,split,label)]+=n/size
                if choice['eligible']:maxima[(law,split)].append(max(-r for r in old))
    certificates={}
    for law in ('learned','independent'):
        certificates[law]={}
        for split in ('iid','ood','all'):
            old,new=pools[(law,split,'e6')],pools[(law,split,'rewrite')]
            eta,old_risk=quantile_risk(old)
            assert all(x<=eta for x in maxima[(law,split)])
            assert {r:p for r,p in old.items() if -r>=eta}=={r:p for r,p in new.items() if -r>=eta}
            _,new_risk=quantile_risk(new);assert new_risk==old_risk
            saved=result['pooled'][law][split]
            for label,dist,risk in (('old',old,old_risk),('new',new,new_risk)):
                n=calls[(law,split,'e6' if label=='old' else 'rewrite')]
                mean=sum((r*p for r,p in dist.items()),F(0))
                values={'mean':mean,'CVaR':risk,'calls':n,'J':mean-risk/4-n/100}
                for key,value in values.items():matches(value,saved[label][key])
            certificates[law][split]={'changed_roots':len(maxima[(law,split)]),
                'upper_tail_distribution_exactly_unchanged':True,
                'VaR':float(eta),'VaR_fraction_sha256':sha(fraction_bytes(eta)),
                'exact_CVaR_delta_zero':True}
    return {'schema':'hepta-wait256-independent-saved-certificate-v1','completed':True,
        'source_RESULT_sha256':sha(raw),'pooled_certificates':certificates,
        'old_PMFS_decoded':decoded,'saved_PMF_translations':translated,
        'pooled_quantile_variational_certificates':12,'new_Actor_calls':0,'new_DP_calls':0,
        'new_forward_PMF_evaluations':0,'new_candidates':0,'new_worlds':0,
        'CPU_seconds':time.process_time()-start}


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--run',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();assert not args.output.exists()
    answer=run(args.archive,args.run)
    args.output.write_text(json.dumps(answer,sort_keys=True,indent=2)+'\n')
    print(json.dumps(answer,sort_keys=True))
