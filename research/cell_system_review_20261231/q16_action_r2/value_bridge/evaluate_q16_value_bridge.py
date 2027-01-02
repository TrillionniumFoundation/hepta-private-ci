"""Exhaustive action-quantization bridge on saved candidates; no new samples."""
from pathlib import Path
from fractions import Fraction as F
import hashlib, itertools, json, resource, sys, time
P=Path(__file__).parent; START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
def sha(b): return hashlib.sha256(b).hexdigest()
def enc(x): return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def frac(x): return [str(x.numerator),str(x.denominator)]
protocol=json.loads((P/'Q16_VALUE_PROTOCOL_R0.json').read_bytes())
for name,pin in protocol['sources'].items():
    b=(P/name).read_bytes(); assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
sys.path.insert(0,str(P))
import reference_q16_action as A
import rational_log_interval as L
frozen=json.loads((P/'FROZEN_LEARNING_INPUTS_R0.json').read_bytes())
catalog=frozen['catalog']; Q=A.Q; D=A.D5; BASE=Q//2
fees=[F(*x) for x in protocol['fees']]
assert fees==[F(0),F(1,10000),F(1,2000),F(1,1000),F(1,200)]
words=sorted({BASE}|{r['shrink_word'] for r in frozen['records']})
assert len(frozen['records'])==96 and len(words)==54
actions={};maximum_error=F(0);minimum_margin=None
for word in words:
    for depth in range(5):
        for prefix in range(1<<depth):
            result=A.evaluate(catalog,word,depth,prefix)
            assert result['status']==A.OUTPUT_BYTES
            error=abs(result['exact_action']-result['quantized_action'])
            maximum_error=max(maximum_error,error)
            margin=1-abs(result['quantized_action'])
            minimum_margin=margin if minimum_margin is None else min(minimum_margin,margin)
            key=f'{word}:{depth}:{prefix}'
            actions[key]={'word':word,'depth':depth,'prefix':prefix,
                'exact':frac(result['exact_action']),'quantized':frac(result['quantized_action']),
                'error':frac(error),'output_hex':result['output'].hex(),'work_hex':result['work'].hex()}
assert len(actions)==1674
def action(word,depth,prefix,kind):
    return F(*map(int,actions[f'{word}:{depth}:{prefix}'][kind]))
def masses(word): return [(Q-word)*u+word*v for u,v in catalog]
wealth_cache={}; paths={};records=[];exact_identities=0
def wealth(word,fee,kind):
    global exact_identities
    key=(word,fee,kind)
    if key in wealth_cache: return wealth_cache[key]
    result=[];minimum=None
    for history in range(32):
        w=F(1);error_bound=F(0)
        for depth in range(5):
            prefix=history>>(5-depth); y=1 if (history>>(4-depth))&1 else -1
            z=action(word,depth,prefix,kind)
            exact=action(word,depth,prefix,'exact')
            actual_g=1+z*y-fee*abs(z); exact_g=1+exact*y-fee*abs(exact)
            assert actual_g>0 and exact_g>0
            minimum=actual_g if minimum is None else min(minimum,actual_g)
            delta=(1+fee)*abs(z-exact)
            assert abs(actual_g-exact_g)<=delta and exact_g-delta>0
            error_bound+=delta/(exact_g-delta)
            w*=actual_g
        if fee==0 and kind=='exact':
            assert w==F(32*masses(word)[history],Q*D);exact_identities+=1
        result.append((w,error_bound))
    wealth_cache[key]=(result,minimum);return wealth_cache[key]
for saved in frozen['records']:
    c=saved['shrink_word'];d=c+(1 if BASE>=c else -1)*(abs(BASE-c)//4)
    domain=(Q//4,d) if c<BASE else ((d,3*Q//4) if c>BASE else (Q//4,3*Q//4))
    for fee in fees:
        key=f'{c}:{fee.numerator}:{fee.denominator}'
        if key not in paths:
            qc,mqc=wealth(c,fee,'quantized');qb,mqb=wealth(BASE,fee,'quantized')
            ec,mec=wealth(c,fee,'exact');eb,meb=wealth(BASE,fee,'exact')
            path_rows=[]
            for history,((wq,bq),(vq,bv),(we,_),(ve,_)) in enumerate(zip(qc,qb,ec,eb)):
                ratio=wq/vq;lo,hi=L.log_ratio(ratio.numerator,ratio.denominator)
                eratio=we/ve;elo,ehi=L.log_ratio(eratio.numerator,eratio.denominator)
                lipschitz=bq+bv
                difference=ratio/eratio
                dlo,dhi=L.log_ratio(difference.numerator,difference.denominator)
                integer_bound=(lipschitz.numerator*L.SCALE+lipschitz.denominator-1)//lipschitz.denominator
                assert -integer_bound<=dlo<=dhi<=integer_bound
                path_rows.append({'history':history,'quantized_ratio':frac(ratio),
                    'log_lower_q128':str(lo),'log_upper_q128':str(hi),
                    'exact_log_lower_q128':str(elo),'exact_log_upper_q128':str(ehi),
                    'absolute_log_error_bound':frac(lipschitz),
                    'log_difference_lower_q128':str(dlo),'log_difference_upper_q128':str(dhi)})
            paths[key]={'candidate_word':c,'fee':frac(fee),'minimum_multiplier':frac(min(mqc,mqb)),
                        'paths':path_rows}
        endpoints=[]
        for theta in domain:
            weights=[(n,Q*D) for n in masses(theta)]
            row=paths[key]['paths']
            lo,hi=L.weighted_sum([(int(r['log_lower_q128']),int(r['log_upper_q128'])) for r in row],weights)
            elo,ehi=L.weighted_sum([(int(r['exact_log_lower_q128']),int(r['exact_log_upper_q128'])) for r in row],weights)
            error=sum((F(n,dn)*F(*map(int,r['absolute_log_error_bound'])) for r,(n,dn) in zip(row,weights)),F(0))
            conservative=elo-(error.numerator*L.SCALE+error.denominator-1)//error.denominator
            assert conservative<=lo
            endpoints.append({'theta_word':theta,'lower_q128':str(lo),'upper_q128':str(hi),
                'exact_lower_q128':str(elo),'exact_upper_q128':str(ehi),
                'absolute_expected_log_error_bound':frac(error),
                'lipschitz_lower_q128':str(conservative)})
        lower=min(int(r['lower_q128']) for r in endpoints)
        upper=min(int(r['upper_q128']) for r in endpoints)
        old_lower=min(int(r['exact_lower_q128']) for r in endpoints)
        records.append({'family':saved['family'],'replica':saved['replica'],'candidate_word':c,
            'boundary_word':d,'hypothetical_domain_words':list(domain),'fee':frac(fee),'path_key':key,
            'original_midpoint_gate_accepted':saved['accepted'],'endpoints':endpoints,
            'minimum_lower_q128':str(lower),'minimum_upper_q128':str(upper),
            'exact_minimum_lower_q128':str(old_lower),'strictly_positive_fee_only_lower':lower>0,
            'exact_lower_sign_preserved':(lower>0)==(old_lower>0),'nonfee_costs_measured':False})
assert len(records)==480 and len(paths)==270
summary=[]
for family in ('quarter','half','three_quarters'):
    for fee in fees:
        rs=[r for r in records if r['family']==family and r['fee']==frac(fee)]
        accepted=[r for r in rs if r['original_midpoint_gate_accepted']]
        summary.append({'family':family,'fee':frac(fee),'records':len(rs),'original_accepted':len(accepted),
            'original_accepted_positive':sum(r['strictly_positive_fee_only_lower'] for r in accepted),
            'all_lower_signs_preserved':all(r['exact_lower_sign_preserved'] for r in rs),
            'minimum_lower_q128':str(min(int(r['minimum_lower_q128']) for r in rs)),
            'maximum_lower_q128':str(max(int(r['minimum_lower_q128']) for r in rs))})
result={'schema':'hepta.value-bridge.q16-diagnostic.r0','records':records,'summary':summary,
    'all_causal_actions':len(actions),'unique_policy_fee_paths':len(paths),
    'maximum_exact_action_error':frac(maximum_error),'minimum_quantized_unit_margin':frac(minimum_margin),
    'exact_zero_fee_path_identities':exact_identities,'new_samples':0,'new_fits':0,
    'new_statistical_gates':0,'HIA_calls':0,'owner_adoptions':0,
    'scope':'exact Q16 diagnostic conditional on hypothetical risk domains; no new evidence gates or owner use',
    'protocol_sha256':sha((P/'Q16_VALUE_PROTOCOL_R0.json').read_bytes()),
    'elapsed_seconds':time.monotonic()-START}
out=P/'Q16_VALUE_DIAGNOSTIC_R0';out.mkdir(mode=0o700);total=0
for name,obj in [('RESULT.json',result),('ACTIONS.json',actions),('ALL_PATHS.json',paths)]:
    b=enc(obj);total+=len(b);assert total<=16*1024**2
    with (out/name).open('xb') as f:f.write(b)
    assert (out/name).read_bytes()==b
for name,pin in protocol['sources'].items():assert sha((P/name).read_bytes())==pin['sha256']
print(json.dumps({k:v for k,v in result.items() if k not in ('records',)},sort_keys=True))
