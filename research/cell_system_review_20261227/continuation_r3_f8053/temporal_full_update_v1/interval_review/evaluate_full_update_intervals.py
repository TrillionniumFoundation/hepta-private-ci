"""Evaluate every frozen accepted endpoint; never run a native kernel or select."""
import argparse, gzip, hashlib, importlib.util, json, os, time, traceback
from fractions import Fraction as F
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def save(path,x):
    b=(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    return {'bytes':len(b),'sha256':sha(b)}
def bounds(x):
    a,b=F(x['lower']),F(x['upper'])
    if a>b: raise ValueError('reversed interval')
    return a,b

def main():
    p=argparse.ArgumentParser()
    for n in ('manifest','interval-source','output'): p.add_argument('--'+n,type=Path,required=True)
    for n in ('manifest-sha256','interval-source-sha256'): p.add_argument('--'+n,required=True)
    a=p.parse_args(); raw=a.manifest.read_bytes(); m=json.loads(raw)
    if sha(raw)!=a.manifest_sha256 or m['schema']!='hepta.full-update.frozen-interval-pairs.v1':
        raise ValueError('manifest identity/schema')
    if sha(a.interval_source.read_bytes())!=a.interval_source_sha256 or m['interval_source_sha256']!=a.interval_source_sha256:
        raise ValueError('evaluator identity')
    spec=importlib.util.spec_from_file_location('frozen_interval_forward',a.interval_source)
    e=importlib.util.module_from_spec(spec); spec.loader.exec_module(e)
    if e.PRECISION!=80 or len(e.C)!=8 or len(e.PHI_COEFFICIENTS)!=65: raise ValueError('changed method')
    if any(v.lo!=v.hi for v in e.C.values()): raise ValueError('nonpoint constants')
    pairs=[]
    for item in m['pairs']:
        path=a.manifest.parent/item['file']
        if path.is_symlink() or not path.resolve().is_relative_to(a.manifest.parent.resolve()):
            raise ValueError('nonlocal pair')
        b=path.read_bytes()
        if len(b)!=item['bytes'] or sha(b)!=item['sha256']: raise ValueError('pair identity')
        pair=json.loads(gzip.decompress(b) if path.suffix=='.gz' else b)
        if pair['name']!=item['name'] or pair['native_status']!=0: raise ValueError('pair disposition')
        for k in ('parameters_before','parameters_after'):
            if len(pair[k])!=37212 or any(type(v)is not int for v in pair[k]): raise ValueError('parameter format')
        pairs.append(pair)
    if len({x['name'] for x in pairs})!=len(pairs): raise ValueError('duplicate pair')
    for field,predicate in [('all_native_accepted_positive_names',lambda r:r>0),('all_native_accepted_zero_names',lambda r:r==0)]:
        if sorted(x['name'] for x in pairs if predicate(int(x['rate_q40_decimal'])))!=sorted(m[field]):
            raise ValueError('incomplete acceptance coverage')
    a.output.mkdir(parents=True,exist_ok=False); save(a.output/'FROZEN_MANIFEST.json',m)
    wall,cpu=time.perf_counter_ns(),time.process_time_ns(); endpoints={}; records=[]; evaluated=0
    journal=(a.output/'endpoint_journal.jsonl').open('xb')
    def log(x):
        journal.write(canonical(x)+b'\n'); journal.flush(); os.fsync(journal.fileno())
    def endpoint(parameters,pair):
        nonlocal evaluated
        value={'parameters':parameters,'rows':pair['rows'],'initial_state':pair['initial_state'],'targets':pair['targets']}
        identity=sha(canonical(value))
        if identity not in endpoints:
            w,c=time.perf_counter_ns(),time.process_time_ns(); log({'event':'begin','identity':identity}); evaluated+=1
            try: result={'ok':True,'result':e.objective(parameters,pair['rows'],pair['initial_state'],pair['targets'])}
            except Exception: result={'ok':False,'error':traceback.format_exc()}
            result.update(input_sha256=identity,wall_ns=time.perf_counter_ns()-w,cpu_ns=time.process_time_ns()-c)
            file=identity+'.json'; receipt=save(a.output/file,result)
            endpoints[identity]={**result,'file':file,**receipt}
            log({'event':'end','identity':identity,'ok':result['ok'],**receipt})
        return identity
    try:
        for pair in pairs:
            rate=int(pair['rate_q40_decimal'])
            gap=int(pair['native_before_loss_q40_decimal'])-int(pair['native_after_loss_q40_decimal'])
            row={'name':pair['name'],'rate_q40_decimal':str(rate),'native_reduction_q40_decimal':str(gap),
                 'request_sha256':pair['request_sha256'],'output_sha256':pair['output_sha256'],'zero_rate_identity':rate==0}
            if rate==0:
                ok=pair['parameters_before']==pair['parameters_after'] and gap==0
                row.update(ok=ok,assessment='exact_identity' if ok else 'identity_failure',interval_evaluations=0)
            elif not 0<rate<=1<<40 or gap<32:
                row.update(ok=False,assessment='native_acceptance_contract_mismatch')
            else:
                before=endpoint(pair['parameters_before'],pair); after=endpoint(pair['parameters_after'],pair)
                row.update(before_endpoint_id=before,after_endpoint_id=after)
                if not endpoints[before]['ok'] or not endpoints[after]['ok']:
                    row.update(ok=False,assessment='interval_evaluator_failure')
                else:
                    old=bounds(endpoints[before]['result']['loss']); new=bounds(endpoints[after]['result']['loss'])
                    lo,hi=old[0]-new[1],old[1]-new[0]
                    row.update(ok=lo>0,assessment='strict_decrease' if lo>0 else 'strict_increase' if hi<0 else 'unresolved',
                        reduction_exact={'lower_numerator':str(lo.numerator),'lower_denominator':str(lo.denominator),
                                         'upper_numerator':str(hi.numerator),'upper_denominator':str(hi.denominator)})
            records.append(row); log({'event':'pair',**row})
            print(json.dumps({'name':row['name'],'ok':row['ok'],'assessment':row['assessment']}),flush=True)
    finally: journal.close()
    result={'schema':'hepta.full-update.independent-interval-assessment.v1',
            'ok':len(records)==len(pairs) and all(x['ok'] for x in records),
            'manifest_sha256':a.manifest_sha256,'interval_source_sha256':a.interval_source_sha256,
            'evaluator_constants_exact_decimal':{k:str(v.lo) for k,v in e.C.items()},'precision':80,'phi_degree':64,
            'records':records,'endpoints':endpoints,'interval_endpoint_evaluations':evaluated,
            'new_native_calls':0,'new_gradient_calls':0,'new_training_samples':0,'native_selection_modified':False,
            'wall_ns':time.perf_counter_ns()-wall,'cpu_ns':time.process_time_ns()-cpu}
    save(a.output/'INTERVAL_RESULT.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('records','endpoints','evaluator_constants_exact_decimal')}),flush=True)
    return 0 if result['ok'] else 1

if __name__=='__main__': raise SystemExit(main())
