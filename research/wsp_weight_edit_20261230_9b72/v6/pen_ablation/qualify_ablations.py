"""Synthetic numerical checks; no checkpoint or benchmark inputs."""
import hashlib, importlib.util, json, time
from pathlib import Path
import numpy as np
from scipy.linalg import expm
import feature_ablations as variants

def reference(h,r,memoryless):
    result=np.zeros((len(h),8,16))
    for i in range(len(h)):
        a=np.ones(8);b=np.zeros(8)
        for k in range(8):
            if memoryless: a[:]=1;b[:]=0
            for j in range(8):
                H=h[i,k,j];m=np.array([[-r-H,0.,r],[.75*.25*H,-.75,.75*.75*H],[0.,0.,0.]])
                a[j],b[j],_=expm(m)@np.array([a[j],b[j],1.])
            result[i,k]=np.r_[a,b]
    return result

def run():
    here=Path(__file__).resolve().parent;source=here.parent/'pen_original/real/pen.py'
    variants.require(hashlib.sha256(source.read_bytes()).hexdigest()=='1051675642c410fbbe7a4bf4dad89deedcec2c23b04ac6ae8dc184138cbbdc1e','source identity')
    spec=importlib.util.spec_from_file_location('qualified_original_pen',source);pen=importlib.util.module_from_spec(spec);spec.loader.exec_module(pen)
    rng=np.random.default_rng(2026123007);xy=rng.normal(size=(7,8,2));arms=pen.features(xy);mean=arms['mixed'].mean(0)
    original={k:v.tobytes() for k,v in arms.items()}
    variants.require(np.array_equal(variants.renewal_state(arms['drive'].reshape(-1,8,8)),arms['renewal'].reshape(-1,8,16)),'exact source recurrence')
    cases=[]
    for name in variants.VARIANTS:
        actual=variants.features_for(arms,name,mean)
        if name=='baseline': variants.require(np.array_equal(actual,arms['mixed']),'baseline exact')
        elif name.startswith('impute_'):
            c=variants.columns(name);outside=np.setdiff1d(np.arange(160),c)
            variants.require(np.array_equal(actual[:,c],np.broadcast_to(mean[c],(7,len(c)))) and np.array_equal(actual[:,outside],arms['mixed'][:,outside]),'fixed imputation mask')
        else:
            h=variants.drive_for(arms,name);expected=reference(h,0. if name=='no_replenishment' else .5,name=='memoryless')
            err=float(np.max(np.abs(actual-np.concatenate([arms['relative'].reshape(-1,8,4),1.7*expected],axis=2).reshape(-1,160))))
            variants.require(err<2e-12,'independent matrix exponential');cases.append({'variant':name,'reference_max_abs':err,'scalar_matrix_exponentials':448})
    bank={'mixed_W':rng.normal(size=(430,160)),'mixed_b':rng.normal(size=430),'labels':np.arange(430)%10}
    cached=arms['mixed']@bank['mixed_W'].T+bank['mixed_b'];errors=[]
    for name in ('impute_z','impute_a','impute_b'):
        c=variants.columns(name);edited=variants.materialize_imputation(bank,name,mean)
        actual=arms['mixed']@edited['mixed_W'].T+edited['mixed_b']
        full=variants.features_for(arms,name,mean)@bank['mixed_W'].T+bank['mixed_b']
        partial=cached-(arms['mixed'][:,c]-mean[c])@bank['mixed_W'][:,c].T
        error=max(float(np.max(np.abs(actual-full))),float(np.max(np.abs(actual-partial))))
        variants.require(error<1e-10,'weight edit/full substitution/partial reference parity');errors.append({'variant':name,'max_abs':error,'columns':len(c)})
    variants.require(all(arms[k].tobytes()==v for k,v in original.items()),'source features unchanged')
    return {'status':'PASS','schema':'hepta.wsp.pen-ablation.qualification.v1','random_seed':2026123007,
      'source_recurrence_bitwise_equal':True,'source_feature_arrays_unchanged':True,'matrix_exponential_cases':cases,
      'actual_weight_edit_synthetic_parity':errors,'real_checkpoint_loads':0,'benchmark_inputs_read':0,
      'source_sha256':hashlib.sha256((here/'feature_ablations.py').read_bytes()).hexdigest()}

if __name__=='__main__':
    start=time.monotonic();cpu=time.process_time();result=run();result.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu)
    path=Path(__file__).with_name('QUALIFICATION.json')
    with path.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}))
