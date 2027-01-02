"""Read-only exact bounds; no candidate imports or filter execution."""
from fractions import Fraction as F
from pathlib import Path
import argparse, hashlib, json, os, struct, time, zipfile
U = F(1, 1 << 53)
CORE_SHA = '522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4'
MODELS = {
'dependencies/base_model.bin':'49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525',
'models/lambda_1_4.model.bin':'a76bd3fb2d836ce8038fbb10b892ef53f9fbae868e42f74a3ad560dc7bf7e684',
'models/lambda_1_2.model.bin':'b194aa4f6a58d4e200d3970e6841d2b893d607874fedfc6d358750a8fd019030',
'models/lambda_3_4.model.bin':'3b49d943097cb3eb8c8a4c497d230b1bb51ed27591cada7a702d8cda14296f5d'}
def need(ok, msg):
    if not ok: raise AssertionError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def exact(bits):
    e, m = (bits >> 52) & 2047, bits & ((1 << 52)-1)
    need(bits >> 63 == 0 and 1 <= e <= 2046, 'positive normal')
    power = e - 1075
    return F((1 << 52)+m) * (F(1 << power) if power >= 0 else F(1, 1 << -power))
def rne(value):
    need(value > 0, 'positive rounding input')
    n, d = value.numerator, value.denominator
    e = n.bit_length()-d.bit_length()
    below = n < (d << e) if e >= 0 else (n << -e) < d
    if below: e -= 1
    need(-1022 <= e <= 1023, 'normal exponent')
    shift = 52-e
    if shift >= 0: n <<= shift
    else: d <<= -shift
    q, r = divmod(n,d)
    if 2*r > d or (2*r == d and q & 1): q += 1
    if q == 1 << 53: q >>= 1; e += 1
    need(1 << 52 <= q < 1 << 53 and e <= 1023, 'normal rounded value')
    return ((e+1023) << 52) | (q-(1 << 52))
def bounds(a,b): return (1-U)**a/(1+U)**b, (1+U)**a/(1-U)**b
def bound_record(name,t,a,b,power):
    lo, hi = bounds(a,b); cutoff=F(1,1 << power)
    need(F(1,2) < lo <= 1 <= hi < 2, name+' bootstrap')
    need(1-lo < cutoff and hi-1 < cutoff, name+' threshold')
    return dict(name=name,t=t,numerator_power=a,denominator_power=b,
                threshold='2^-'+str(power),exact_lower_pass=True,exact_upper_pass=True,
                display_lower_error=float(1-lo),display_upper_error=float(hi-1))
def main():
    started,cpu=time.monotonic(),time.process_time()
    p=argparse.ArgumentParser()
    for key in ('protocol','core','original-zip','output'): p.add_argument('--'+key,required=True)
    args=p.parse_args(); root=Path(__file__).resolve().parent
    protocol_raw=Path(args.protocol).read_bytes(); protocol=json.loads(protocol_raw)
    def guard():
        actual={}
        for name, identity in protocol['inputs'].items():
            need(Path(name).name==name,'source basename')
            b=(root/name).read_bytes(); actual[name]={'bytes':len(b),'sha256':sha(b)}
            need(actual[name]==identity,'frozen source '+name)
        return actual
    before=guard(); core=Path(args.core).read_bytes()
    need(len(core)==68108 and sha(core)==CORE_SHA,'original Core identity')
    data={}
    with zipfile.ZipFile(args.original_zip) as z:
        names=z.namelist()
        for name,digest in MODELS.items():
            need(names.count(name)==1 and z.getinfo(name).file_size==1712,'one original model')
            b=z.read(name); need(sha(b)==digest,'model identity'); data[name]=b
    reports=[]
    base_words=struct.unpack('<198Q',data['dependencies/base_model.bin'][128:])
    base=[exact(x) for x in base_words]
    for name,raw in data.items():
        words=struct.unpack('<198Q',raw[128:]); values=[exact(x) for x in words]
        need(words[:165]==base_words[:165],'nodes/complements/p weights immutable')
        details=[]
        for i in range(33):
            nodep,nodeh,wp,wh=(values[i],values[66+i],values[132+i],values[165+i])
            need(F(1,2)<nodep<1-F(1,1<<11),'p range')
            need(F(1,1<<11)<nodeh<F(1,2),'h range')
            need(F(1,1<<9)<wp<F(1,1<<4),'wp range')
            need(F(1,1<<10)<wh<F(1,1<<3),'wh range')
            need(words[33+i]==rne(1-nodep) and words[99+i]==rne(1-nodeh),'RNE complements')
            details.append(dict(index=i,p_bits=words[i],p_complement_bits=words[33+i],
                  h_bits=words[66+i],h_complement_bits=words[99+i],
                  wp_bits=words[132+i],wh_bits=words[165+i],exact_ranges_and_complements=True))
        reports.append(dict(path=name,bytes=len(raw),sha256=sha(raw),nodes=details))
    weights=[]
    for suffix,lam in (('1_4',F(1,4)),('1_2',F(1,2)),('3_4',F(3,4))):
        words=struct.unpack('<198Q',data['models/lambda_'+suffix+'.model.bin'][128:])
        for i in range(33):
            h=base[66+i]; g=2*(1-lam)*(1-2*h)+4*lam*h
            need(F(1,2)<=g<=F(3,2),'density factor range')
            want=rne(base[165+i]*g)
            need(words[165+i]==want,'one exact weight RNE')
            weights.append(dict(lambda_fraction=[lam.numerator,lam.denominator],index=i,expected_bits=want))
    need(data['models/lambda_1_2.model.bin'][128:]==data['dependencies/base_model.bin'][128:],
         'uniform numerical model unchanged')
    exact_bounds=[]
    for t in range(1,65):
        exact_bounds.append(bound_record('posterior_and_l1',t,7*t+12,7*t+23,43))
        exact_bounds.append(bound_record('cumulative_evidence',t,7*t+11,13,44))
        a,b=(16,12) if t==1 else (7*t+22,7*t+16)
        exact_bounds.append(bound_record('factor_and_before_observation_forecast',t,a,b,43))
    exact_bounds.extend([
        bound_record('seed_posterior',0,2,12,43),
        bound_record('post_normalization_pairwise_guard',64,13,12,40),
        bound_record('unrounded_hazard_weight_extension_posterior',64,462,473,43),
        bound_record('unrounded_hazard_weight_extension_evidence',64,460,14,44),
        bound_record('unrounded_hazard_weight_extension_factor',64,472,466,43)])
    need(len(exact_bounds)==197,'exact bound count')
    need((1+U)**460/(1-U)**471/(1+F(1,1<<22))<1,'state upper guard margin')
    need(1089*F(1,1<<7)<16,'seed upper normalizer')
    need(F(1,1<<19)/(2*16)==F(1,1<<24),'seed lower mass')
    need(23+12*64==791 and 791+1+11+11+1<820,'conservative normality margin')
    need((1089-1).bit_length()==11 and (2178-1).bit_length()==12,'pairwise depths')
    after=guard(); need(after==before and Path(args.core).read_bytes()==core,'sources unchanged')
    result=dict(schema='hepta.positive-filter.exact-bound-readback.r0',status='passed',
        protocol_sha256=sha(protocol_raw),source_inputs=before,core_sha256=CORE_SHA,
        models=reports,weight_rounding=weights,exact_bound_checks=exact_bounds,
        counts=dict(models=4,model_normal_words=792,complement_pairs=264,
                    hazard_weight_roundings=99,exact_bounds=197,
                    candidate_imports=0,native_calls=0,filter_replays=0,new_observations=0),
        scope='Exact rational checks on frozen inputs and analytical inequalities; no exhaustive machine-code or continuous-quadrature proof',
        elapsed_before_serialization_seconds=time.monotonic()-started,
        process_cpu_before_serialization_seconds=time.process_time()-cpu)
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(args.output).open('xb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    need(Path(args.output).read_bytes()==raw,'result readback')
    print(json.dumps(dict(status='passed',bytes=len(raw),sha256=sha(raw),counts=result['counts'])))
if __name__=='__main__': main()
