"""Research-only, offline replication. Not the historical qualification procedure."""
import os, sys, json, signal, resource, tempfile, hashlib
from pathlib import Path
from fractions import Fraction
from math import lcm

PINS={"science_repo/exact_finite_belief_v1/__init__.py":"a491bae1ea05751180adaab0669c43240b8b33050978edf67dfcc103919d9d27","science_repo/exact_finite_belief_v1/contract.py":"3b2f78cea98e494b2f8c3d1881d2ab6cc345814658d6abc8237d344748179e6d","science_repo/exact_finite_belief_v1/exact_update.py":"64de3f6c6c4770570c36b3b03b6035a3b86d7917680f08092a32e95a31f93f66","MANUAL_CASE_PLAN_V1.json":"4c523045275d7a78119bad69af4f492d3e76b7f5cdaf6a82f1f93194c49928a8"}
INPUT='006d4c30dbaea0692f248d9aabb34ec9b6e4024950d1f60a446a27c35c14c882'
def check(x,why):
    if not x: raise RuntimeError(why)
def sha(x):
    return hashlib.sha256(x).hexdigest()
def enc(x,sort=False):
    return json.dumps(x,separators=(',',':'),sort_keys=sort,allow_nan=False).encode('ascii')
def immutable_wire(x):
    if type(x) is Fraction: return [str(x.numerator),str(x.denominator)]
    if type(x) in (tuple,list): return [immutable_wire(y) for y in x]
    if type(x) is dict: return {k:immutable_wire(v) for k,v in x.items()}
    return x
def decode(x):
    if type(x) is str and x.startswith('q:'):
        u,v=map(int,x[2:].split('/'))
        p=Fraction(u,v)
        check((p.numerator,p.denominator)==(u,v),'non-reduced generator')
        return p
    if type(x) is list: return tuple(decode(y) for y in x)
    if type(x) is dict:
        if set(x)=={'list'}: return list(decode(x['list']))
        return {k:decode(v) for k,v in x.items()}
    return x
def reference(r):
    # Integer grid only, no floating-point or Fraction operations in the oracle.
    a=r['actions'].index(r['selected_action'])
    n=len(r['prior'])
    m=len(r['actions'])
    y=len(r['outcomes'])
    def unpack(x):return tuple(map(int,x[2:].split('/')))
    b=list(map(unpack,r['prior']))
    allrows=[[unpack(p) for c in row for p in c] for k in r['kernel'] for row in k]
    den=lcm(*(d for row in [b]+allrows for _,d in row))
    weights=[[u*(den//v) for u,v in row] for row in [b]+allrows]
    check(all(sum(w)==den for w in weights),'integer normalization')
    grid=[[0]*n for _ in range(y)]
    for i,v in enumerate(weights[0]):
        for k,e in enumerate(weights[1+a*n+i]):
            j,t=divmod(k,y)
            grid[t][j]+=v*e
    sums=[sum(row) for row in grid]
    positive=sum(x>0 for x in sums)
    budget={'fraction_additions':n+m*n*n*y+n*n*y+n*y+n*positive+y,'fraction_multiplications':n*n*y,
      'fraction_divisions':n*positive,'normalization_checks':2+m*n+positive,'zero_constructions':2+m*n+y*(n+1)+positive,
      'coefficient_checks':n+m*n*n*y,'fraction_copies':n+m*n*n*y,'canonical_gcd_calls':n+m*n*n*y,
      'support_checks':y,'serializations':6,'hash_calls':6}
    return sums,den*den,grid,budget
def ratio(q,u,d):
    check(type(q) is Fraction and q.denominator>0 and q.numerator*d==q.denominator*u,'rational')
def verify(src,r,x,s):
    sums,total,grid,budget=reference(src)
    check(x.status==s['expected_status'],'status')
    check(tuple(r['outcomes'])==x.outcome_keys and tuple(bool(m) for m in sums)==x.reachable,'outcomes')
    check(len(x.predicted_q)==len(sums)==len(x.branch_posteriors),'length')
    for t,h in enumerate(sums):
        ratio(x.predicted_q[t],h,total)
        post=x.branch_posteriors[t]
        if not h:check(post is None,'zero posterior')
        else:
            check(type(post) is tuple and len(post)==len(grid[t]),'posterior')
            for q,v in zip(post,grid[t]):ratio(q,v,h)
    check(r['observed_outcome']==x.observed_outcome,'observation')
    if x.observed_outcome is None:
        check(x.observed_q is None and x.status=='PREDICTED_ONLY','predict')
    else:
        i=r['outcomes'].index(x.observed_outcome)
        ratio(x.observed_q,sums[i],total)
        check(x.status==('UPDATED' if sums[i] else 'SUPPORT_MISMATCH'),'actual status')
    if x.status=='UPDATED':
        check(x.posterior==x.branch_posteriors[i] and x.next_step==11 and x.next_visible_state==x.observed_outcome[0],'advance')
    else:check(x.posterior is None and x.next_step is None and x.next_visible_state is None,'no advance')
    work=dict(x.work)
    for k,v in budget.items():check(work[k]==v,'work '+k)
    if s['id']=='P08':
        for k,v in s.items():
            if k.startswith('expected_') and type(v) is int:
                name=k[9:]
                if name in ('additions','multiplications','divisions'):name='fraction_'+name
                check(work[name]==v,'planned '+name)
    req=enc(immutable_wire(r),True)
    check(req==x.input_record and sha(req)==dict(x.bindings)['request_sha256'],'input bytes')
    rec=json.loads(x.result_record)
    check(enc(rec,True)==x.result_record and sha(x.result_record)==x.result_sha256,'result identity')
    check(rec['bindings']==dict(x.bindings) and rec['status']==x.status,'binding')
    check(rec['origins']==r['origins'] and rec['context']==r['context'],'metadata')
    for k in ('posterior','observed_outcome','observed_q','next_step','next_visible_state'):
        check(rec[k]==immutable_wire(getattr(x,k)),'result field')
    prediction=[dict(outcome=immutable_wire(y),q=immutable_wire(q),reachable=h,posterior=immutable_wire(p))
        for y,q,h,p in zip(x.outcome_keys,x.predicted_q,x.reachable,x.branch_posteriors)]
    check(rec['predicted']==prediction,'wire predictions')
    for key in ('provenance_authenticated','actual_encoder_connected','critic_evaluated'):check(rec[key] is False,key)
    for key in ('natural_kernel_error','learned_prior_error','calibration_coverage','physical_cost','integer_limb_work'):check(rec[key] is None,key)
    before=rec['work_before_result_encoding']
    for k,v in work.items():
        extra={'serialized_bytes':len(x.result_record),'hash_bytes':len(x.result_record),'hash_calls':1,'serializations':1}.get(k,0)
        check(v==before[k]+extra,'snapshot '+k)
    if s['id']=='P07':
        prior=(x.input_record,x.result_record,x.result_sha256,repr(x))
        r['prior']=()
        r['kernel']=()
        r['context'].clear()
        r['origins'].clear()
        check(prior==(x.input_record,x.result_record,x.result_sha256,repr(x)),'detachment')
    return work

def launch(folder,fixtures,out):
    check(sys.flags.isolated==1 and sys.dont_write_bytecode,'use -I -B')
    os.umask(0o077)
    signal.alarm(60)
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    check(len(os.sched_getaffinity(0))==1,'cpu')
    out.mkdir(mode=0o700)
    def put(k,b):
        dest=out/k
        dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with dest.open('xb') as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
    source={}
    for f,h in PINS.items():
        b=(folder/f).read_bytes()
        check(sha(b)==h,'source pin')
        source[f]=b
        put('copy/'+f,b)
    plan=json.loads(source['MANUAL_CASE_PLAN_V1.json'])
    tests=plan['positive_or_contract_result_cases']+plan['rejections']
    gen=sha(b''.join(v for k,v in source.items() if k.endswith('.py')))
    b=fixtures.read_bytes()
    check(sha(b)==INPUT,'fixture pin')
    lines=list(map(json.loads,b.splitlines()))
    check(len(lines)==len(tests)==28,'count')
    for (cid,t),s in zip(lines,tests):
        check(cid==s['id'],'order')
        context=t['context']
        check(context['task_sha256']==PINS['MANUAL_CASE_PLAN_V1.json'] and context['model_generation_sha256']==gen,'context')
        check(context['history_sha256']==sha(enc([cid,'s0',10])),'history')
        for label,k in [('prior','prior'),('kernel','kernel'),('action','selected_action'),('observation','observed_outcome')]:
            ref=sha(enc([cid,label,t[k]])) if t[k] is not None else None
            mismatch=t['origins'][label+'_sha256']!=ref
            check(mismatch==((cid,label) in {('R15','kernel'),('R16','observation'),('R19','prior'),('R20','observation')}),'origin')
    put('fixtures.jsonl',b)
    receipt={'source':PINS,'inputs':INPUT,'script':sha(Path(__file__).read_bytes()),'ordered_ids':[x[0] for x in lines],
      'label':'independent_research_only','official_qualification':False}
    put('before_import.json',enc(receipt,True))
    sys.path.insert(0,str((out/'copy'/'science_repo').resolve()))
    from exact_finite_belief_v1.contract import BeliefContractError
    from exact_finite_belief_v1.exact_update import update
    records=[]
    for (cid,body),spec in zip(lines,tests):
        r=decode(body)
        base=cid+'/'
        put(base+'start.json',enc({'id':cid,'attempt':1}))
        try:
            try:
                result=update(r)
            except BeliefContractError as e:
                work=dict(e.work)
                row={'id':cid,'code':e.code,'work':work,'request':e.request_sha256}
                put(base+'rejection.json',enc(row,True))
                check(e.code==spec.get('code'),'wrong rejection')
                if spec.get('before_fraction_arithmetic'):
                    for k in ('coefficient_checks','fraction_copies','fraction_additions','fraction_multiplications','fraction_divisions'):
                        check(work[k]==0,'late rejection')
                if spec.get('prediction_not_entered'):
                    check(work['fraction_multiplications']==work['support_checks']==0,'late normalization')
                if cid in ('R07','R08'):check(e.request_sha256==sha(enc(immutable_wire(r),True)),'rejection id')
                else:check(e.request_sha256 is None,'unexpected id')
            else:
                put(base+'input.json',result.input_record)
                put(base+'output.json',result.result_record)
                put(base+'work.json',enc(dict(result.work),True))
                work=verify(body,r,result,spec)
                row={'id':cid,'status':result.status,'result':result.result_sha256,'work':work}
            put(base+'checked.json',enc(row,True))
            records.append(row)
        except BaseException as e:
            put(base+'unexpected.json',enc({'id':cid,'exception':type(e).__name__}))
            raise
    summary={'label':'independent_research_only','official_qualification':False,'candidate_calls':len(records),
        'codes':{x['id']:x.get('status',x.get('code')) for x in records},'p08':records[7]['work'],
        'detachment_checked':True,'oracle':'integer mass and declared negatives','before_import':sha(enc(receipt,True)),
        'script':receipt['script'],'input':INPUT,'results':sha(enc(records,True)),
        'python':list(sys.version_info[:3]),'cpu_affinity_count':len(os.sched_getaffinity(0))}
    put('records.json',enc(records,True))
    put('summary.json',enc(summary,True))
    print(enc(summary,True).decode('ascii'))
if __name__=='__main__':
    launch(*(Path(x) for x in sys.argv[1:]))
