"""Seven fixed stdlib-only packing checks; no numerical candidate import."""
import argparse
from pathlib import Path
import struct
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'python'))
from artifact_wire import array_domain,canonical,put,descriptor

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    root=parser.parse_args().output;root.mkdir(mode=0o700,exist_ok=False)
    pack=lambda values:struct.pack('<%dd'%len(values),*values)
    cases=(
      ('D01_finite','finite',pack([0.,-1.,1.]),None,False),
      ('D02_forced_emit_log','log_policy',pack([0.,-float('inf'),-float('inf')]),pack([1.,0.,0.]),False),
      ('D03_nan_log','log_policy',pack([float('nan'),-float('inf'),-float('inf')]),pack([1.,0.,0.]),True),
      ('D04_posinf_log','log_policy',pack([float('inf'),-float('inf'),-float('inf')]),pack([1.,0.,0.]),True),
      ('D05_nonzero_policy_neginf','log_policy',pack([0.,-float('inf'),-float('inf')]),pack([1.,.25,0.]),True),
      ('D06_zero_policy_finite_log','log_policy',pack([0.,-1.,-float('inf')]),pack([1.,0.,0.]),True),
      ('D07_finite_domain_neginf','finite',pack([0.,-float('inf'),0.]),None,True),
    )
    records=[]
    for name,domain,raw,policy,reject in cases:
        request={'name':name,'shape':[3],'domain':domain,'raw_hex':raw.hex(),
                 'policy_hex':None if policy is None else policy.hex(),'expect_rejection':reject}
        put(root/(name+'.REQUEST.json'),canonical(request))
        result=None;error=None
        try:result=array_domain(raw,[3],domain=domain,policy_raw=policy)
        except ValueError as exc:error={'type':type(exc).__name__,'message':str(exc)}
        original={'request':request,'result':result,'error':error,'original_words':descriptor(raw)}
        # The complete observed return/error is retained before inspection.
        put(root/(name+'.RETURN.json'),canonical(original));records.append(original)
        if (error is not None)!=reject:raise AssertionError('Fixed packing-domain outcome: '+name)
        if not reject:
            if not result['raw_words_unchanged']:raise AssertionError('Original bytes retained')
            if domain=='log_policy' and (result['negative_infinity_words']!=2
                or result['paired_policy']!=descriptor(policy)):
                raise AssertionError('Exact original policy-mask binding')
    if any(n in sys.modules for n in ('numpy','worker_ndu','qvi_batch','native_c0_client')):
        raise AssertionError('Packing-only test must not import candidate')
    report={'passed':True,'cases':len(records),'returns':2,'expected_rejections':5,
            'records':records,'candidate_imports':0,'model_or_native_calls':0}
    put(root/'RESULT.json',canonical(report))
    print('packing_domain_cases=7 passed=7 returned=2 rejected=5 candidate_imports=0',flush=True)
    return 0
if __name__=='__main__':raise SystemExit(main())
