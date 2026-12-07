"""Independent MP erfc and Taylor/squaring physics diagnostics, no policy calls."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

import mpmath as mp
import numpy as np

mp.mp.dps=80
NAMES=('boundary','diffusion','gain','drift_bias','reset_plus','reset_minus','recovery_rate','reset_sd')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_mp(x):
    if isinstance(x,(int,np.integer)):
        return mp.mpf(int(x))
    a,b=float(x).as_integer_ratio()
    return mp.mpf(a)/b


def physical(raw):
    r=list(map(exact_mp,raw))
    def sigmoid(x):return 1/(1+mp.exp(-x))
    def c(x):return exact_mp(x)
    boundary=c(.8)+c(.4)*sigmoid(r[0])
    return dict(zip(NAMES,[boundary,c(.35)+c(.45)*sigmoid(r[1]),c(.9)*mp.tanh(r[2]),
        c(.2)*mp.tanh(r[3]),c(.6)*boundary*mp.tanh(r[4]),c(.6)*boundary*mp.tanh(r[5]),
        c(.25)+c(1.75)*sigmoid(r[6]),boundary*(c(.06)+c(.06)*sigmoid(r[7]))]))


def invariants(p):
    return {**{k+'_over_boundary':p[k]/p['boundary'] for k in
        ('diffusion','gain','drift_bias','reset_plus','reset_minus','reset_sd')},'recovery_rate':p['recovery_rate']}


def normal_mass(lo,hi):
    assert lo<=hi
    root2=mp.sqrt(2)
    if lo>=0:
        return (mp.erfc(lo/root2)-mp.erfc(hi/root2))/2
    if hi<=0:
        return (mp.erfc(-hi/root2)-mp.erfc(-lo/root2))/2
    return 1-(mp.erfc(hi/root2)+mp.erfc(-lo/root2))/2


def construct(p,drive):
    dx=p['boundary']/16
    mu=p['drift_bias']+p['gain']*drive
    variance=p['diffusion']**2/(2*dx**2)
    right=variance+mu/(2*dx);left=variance-mu/(2*dx)
    assert right>0 and left>0
    q=np.zeros((33,33),dtype=np.float64)
    for i in range(31):
        q[i,i]=float(-right-left)
        q[i,i+1 if i<30 else 32]=float(right)
        q[i,i-1 if i else 31]=float(left)
    u=[mp.mpf(k)/16 for k in range(-15,16)]
    edges=[mp.mpf(-1)]+[(a+b)/2 for a,b in zip(u,u[1:])]+[mp.mpf(1)]
    for row,key in ((31,'reset_minus'),(32,'reset_plus')):
        center=p[key]/p['boundary'];sd=p['reset_sd']/p['boundary']
        z=[(edge-center)/sd for edge in edges]
        denominator=normal_mass(z[0],z[-1])
        masses=[normal_mass(a,b)/denominator for a,b in zip(z,z[1:])]
        assert abs(sum(masses)-1)<mp.mpf('1e-70') and min(masses)>=0
        q[row,:31]=[float(p['recovery_rate']*v) for v in masses]
        q[row,row]=-float(p['recovery_rate'])
    return q


def exponential(matrix):
    matrix=np.asarray(matrix,dtype=np.float64)
    n=matrix.shape[0];assert matrix.shape==(n,n) and np.isfinite(matrix).all()
    norm=float(np.max(np.sum(np.abs(matrix),axis=1)))
    steps=max(0,math.ceil(math.log2(norm/.125))) if norm else 0
    a=np.ldexp(matrix,-steps)
    assert float(np.max(np.sum(np.abs(a),axis=1)))<=.25
    term=np.eye(n);result=term.copy()
    for k in range(1,33):
        term=(term@a)/k
        result=result+term
    for _ in range(steps):
        result=result@result
    return result


def normalized(x):
    mass=np.sum(x,axis=1)
    assert np.all(mass>0)
    return x/mass[:,None]


def literal_row_sums(q):
    residual=[sum((F(float(v)) for v in row),F()) for row in q]
    return {'all_exactly_zero':all(v==0 for v in residual),'maximum_abs':str(max(map(abs,residual))),
            'maximum_abs_display':float(max(map(abs,residual))),
            'rows':[str(v) for v in residual]}


def controls():
    cases=[]
    def check(label,a,b):
        error=float(np.max(np.abs(a-b)));assert error<=2e-12,label
        cases.append({'name':label,'maximum_abs_error':error})
    check('zero',exponential(np.zeros((3,3))),np.eye(3))
    check('diagonal',exponential(np.diag([-.25,.125,1.])),np.diag([float(mp.exp(exact_mp(x))) for x in (-.25,.125,1.)]))
    check('nilpotent',exponential(np.array([[0.,3.],[0.,0.]])),np.array([[1.,3.],[0.,1.]]))
    x=mp.mpf(3)/4
    check('rotation',exponential(np.array([[0.,-.75],[.75,0.]])),np.array([[float(mp.cos(x)),-float(mp.sin(x))],[float(mp.sin(x)),float(mp.cos(x))]]))
    decay=mp.exp(-5)
    two=np.array([[float((3+2*decay)/5),float(2*(1-decay)/5)],[float(3*(1-decay)/5),float((2+3*decay)/5)]])
    check('two_state_conservative',exponential(np.array([[-2.,2.],[3.,-3.]])),two)
    assert normal_mass(mp.mpf(-1),mp.mpf(1))>0
    assert abs(normal_mass(mp.mpf(1),mp.mpf(2))-normal_mass(mp.mpf(-2),mp.mpf(-1)))<mp.mpf('1e-70')
    assert normal_mass(mp.mpf(9),mp.mpf(10))>0
    return {'status':'passed','exponential_controls':cases,'gaussian_checks':3}


def read_inputs(plan):
    result={}
    for k,pin in plan['inputs'].items():
        path=Path(pin['path']);before=path.stat();raw=path.read_bytes();after=path.stat()
        assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
        assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],k
        result[k]=raw
    return result


def main():
    root=Path(sys.argv[1]).resolve();plan_raw=(root/'PLAN.json').read_bytes()
    assert sha(plan_raw)==sys.argv[2];plan=json.loads(plan_raw)
    for name,pin in plan['sources'].items():assert sha((root/name).read_bytes())==pin
    output=root/'output';output.mkdir()
    start=time.perf_counter();cpu=time.process_time()
    report={'schema':'hepta-physical-gauge-independent-diagnostic-v1','status':'running',
            'plan_sha256':sha(plan_raw),'imports_primary_or_original_law':False,
            'imports_scipy_or_torch':False,'policy_calls':0,'optimizer_calls':0,
            'new_scenario_draws':0,'checkpoint_edits':0,'fresh_pool_changes':0,
            'outward_machine_error_proof_claimed':False}
    checks=[];data={}
    def check(label,condition,value=None):
        checks.append({'name':label,'passed':bool(condition),'value':value})
    def close(label,a,b,tol):
        error=float(np.max(np.abs(np.asarray(a,dtype=float)-np.asarray(b,dtype=float))))
        check(label,error<=tol,error);return error
    try:
        control=controls();(output/'CONTROLS.json').write_text(json.dumps(control,sort_keys=True,indent=2)+'\n')
        data=read_inputs(plan)
        model=json.loads(data['training_model']);reference=json.loads(data['environment_reference'])
        primary=json.loads(data['primary_result'])
        assert primary['status']=='PASS' and primary['plan_sha256']==sha(data['primary_plan'])
        laws={'learned':model['core'],'reference':reference['environment_law']}
        physical_values={k:physical(v['raw']) for k,v in laws.items()}
        actual_physical={k:{x:exact_mp(y) for x,y in v['physical'].items()} for k,v in laws.items()}
        primary_coordinates={x['coordinate']:x for x in primary['invariant_coordinates']}
        inv={k:invariants(v) for k,v in actual_physical.items()}
        inv_records=[]
        for key in inv['learned']:
            l,r=inv['learned'][key],inv['reference'][key]
            relative=(l-r)/abs(r) if r else None
            record={'coordinate':key,'learned':float(l),'reference':float(r),'difference':float(l-r),
                    'relative_difference':float(relative) if relative is not None else None}
            for field in ('learned','reference','difference','relative_difference'):
                if record[field] is not None:close('invariant_'+key+'_'+field,record[field],primary_coordinates[key][field],5e-14)
            inv_records.append(record)
        q={'learned':{int(k):np.asarray(v,float) for k,v in model['core']['generators'].items()},
           'reference':{d:construct(actual_physical['reference'],d) for d in (-1,0,1)}}
        reconstructed={law:{d:construct(physical_values[law],d) for d in (-1,0,1)} for law in laws}
        tables={'learned':{(v['drive'],v['dt']):np.asarray(v['matrix'],float) for v in model['core']['tables']},
                'reference':{(v['drive'],v['dt']):np.asarray(v['matrix'],float) for v in reference['tables']}}
        keys=sorted(tables['learned'],key=lambda x:(x[1],x[0]));assert len(keys)==12 and set(keys)==set(tables['reference'])
        reconstruction=[]
        for law in laws:
            pe=close(law+'_physical',[float(physical_values[law][k]) for k in NAMES],[laws[law]['physical'][k] for k in NAMES],5e-14)
            ge=max(float(np.max(np.abs(reconstructed[law][d]-q[law][d]))) for d in (-1,0,1))
            check(law+'_generator_reconstruction',ge<=1e-10,ge)
            te=max(float(np.max(np.abs(exponential(dt*q[law][d])-tables[law][d,dt]))) for d,dt in keys)
            check(law+'_stored_tables',te<=2e-11,te)
            reconstruction.append({'law':law,'physical_max_abs':pe,'generator_max_abs':ge,'transition_max_abs':te})
        block_differences=[]
        for source in primary['generator_block_differences']:
            drive=source['drive'];difference=np.abs(q['learned'][drive]-q['reference'][drive])
            record={'drive':drive,'active_max_entry':float(np.max(difference[:31])),
                    'active_max_row_l1':float(np.max(np.sum(difference[:31],axis=1))),
                    'lower_reset_row_l1':float(np.sum(difference[31])),
                    'upper_reset_row_l1':float(np.sum(difference[32])),
                    'learned_literal_row_sum_max':float(np.max(np.abs(np.sum(q['learned'][drive],axis=1)))),
                    'reference_literal_row_sum_max':float(np.max(np.abs(np.sum(q['reference'][drive],axis=1))))}
            for name,value in record.items():
                if name!='drive':close('generator_block_'+str(drive)+'_'+name,value,source[name],1e-10)
            block_differences.append(record)
        gauge=[]
        for sample in primary['gauge_samples']:
            law=sample['law'];c=exact_mp(sample['scale']);p=actual_physical[law]
            lower=max(exact_mp(.8)/p['boundary'],exact_mp(.35)/p['diffusion'])
            upper=min(exact_mp(1.2)/p['boundary'],exact_mp(.8)/p['diffusion'],exact_mp(.9)/abs(p['gain']) if p['gain'] else mp.inf,exact_mp(.2)/abs(p['drift_bias']) if p['drift_bias'] else mp.inf)
            check(law+'_scale_admissible_'+str(float(c)),lower<c<upper)
            raw=list(map(exact_mp,laws[law]['raw']))
            z0=(c*p['boundary']-exact_mp(.8))/exact_mp(.4)
            z1=(c*p['diffusion']-exact_mp(.35))/exact_mp(.45)
            raw[0]=mp.log(z0/(1-z0));raw[1]=mp.log(z1/(1-z1))
            raw[2]=mp.atanh(c*p['gain']/exact_mp(.9));raw[3]=mp.atanh(c*p['drift_bias']/exact_mp(.2))
            lifted=[float(v) for v in raw]
            raw_error=close(law+'_lift_'+str(float(c)),lifted,sample['lifted_raw'],5e-12)
            pc=physical(lifted);ic=invariants(pc)
            pe=max(abs(float(pc[k]-(p[k] if k=='recovery_rate' else c*p[k]))) for k in NAMES)
            ie=max(abs(float(ic[k]-inv[law][k])) for k in inv[law])
            qc={d:construct(pc,d) for d in (-1,0,1)}
            qb={d:construct(p,d) for d in (-1,0,1)}
            ge=max(float(np.max(np.abs(qc[d]-qb[d]))) for d in (-1,0,1))
            te=max(float(np.max(np.abs(exponential(dt*qc[d])-exponential(dt*qb[d])))) for d,dt in keys)
            check(law+'_gauge_'+str(float(c)),pe<=5e-14 and ie<=5e-14 and ge<=1e-10 and te<=2e-11,
                  {'physical':pe,'invariant':ie,'generator':ge,'transition':te})
            gauge.append({'law':law,'scale':float(c),'raw_lift_difference':raw_error,'physical_max_abs':pe,
                          'invariant_max_abs':ie,'generator_max_abs':ge,'transition_max_abs':te,
                          'admissible_open_lower':float(lower),'admissible_open_upper':float(upper)})
        coords=np.r_[np.arange(-15,16,dtype=float)/16,-1.,1.]
        positive=(coords>0).astype(float)
        prior={d:(np.eye(33)[int(np.argmin(np.abs(coords[:31]-d)))]+np.eye(33)[int(np.argmin(np.abs(coords[:31]+d)))])/2 for d in (.125,.375,.75)}
        primary_cases={(x['active'],x['reset'],x['drive'],x['dt']):x for x in primary['interventions']}
        assert len(primary_cases)==48
        absorbing={};cases=[];groups={};max_scalar_difference=0.
        for active in ('learned','reference'):
            for reset in ('learned','reference'):
                for drive,dt in keys:
                    G=np.concatenate((q[active][drive][:31],q[reset][drive][31:]),axis=0)
                    T=exponential(dt*G);P=normalized(T);Tref=tables['reference'][drive,dt];Pref=normalized(Tref)
                    killed=G.copy();killed[31:]=0
                    hit=exponential(dt*killed)[:,31:]
                    if (active,drive,dt) in absorbing:
                        oldk,oldh=absorbing[active,drive,dt]
                        check('identical_first_hit_'+str((active,drive,dt)),np.array_equal(killed,oldk) and np.array_equal(hit,oldh))
                    else:absorbing[active,drive,dt]=(killed,hit)
                    augmented=np.zeros((35,35));augmented[:33,:33]=G;augmented[:31,33:]=G[:31,31:]
                    count=exponential(dt*augmented)[:33,33:]
                    minimum=float(np.min((count-hit)[:31]))
                    check('counts_ge_first_hit_'+str((active,reset,drive,dt)),minimum>=-2e-11,minimum)
                    check('transition_diagnostic_'+str((active,reset,drive,dt)),np.isfinite(T).all() and T.min()>=-2e-11 and np.max(np.abs(T.sum(1)-1))<=2e-11)
                    outcomes=[]
                    for distance,m in prior.items():
                        outcomes.append({'prior_distance':distance,'endpoint_positive':float(m@P@positive),
                            'reference_endpoint_positive':float(m@Pref@positive),'endpoint_error':float(m@(P-Pref)@positive),
                            'first_hit_lower':float(m@hit[:,0]),'first_hit_upper':float(m@hit[:,1]),
                            'expected_lower_events':float(m@count[:,0]),'expected_upper_events':float(m@count[:,1])})
                    record={'active':active,'reset':reset,'drive':drive,'dt':dt,
                            'matrix_error_vs_stored_reference':{'max_entry':float(np.max(np.abs(T-Tref))),
                                                               'max_row_l1':float(np.max(np.sum(np.abs(T-Tref),axis=1)))},
                            'normalized_max_row_tv':float(np.max(np.sum(np.abs(P-Pref),axis=1))/2),
                            'max_endpoint_probability_error':float(np.max(np.abs((P-Pref)@positive))),
                            'prior_outcomes':outcomes}
                    old=primary_cases[active,reset,drive,dt]
                    differences=[]
                    for k in ('normalized_max_row_tv','max_endpoint_probability_error'):
                        differences.append(abs(record[k]-old[k]))
                    for k in ('max_entry','max_row_l1'):
                        differences.append(abs(record['matrix_error_vs_stored_reference'][k]-old['matrix_error_vs_stored_reference'][k]))
                    for new,outold in zip(outcomes,old['prior_outcomes'],strict=True):
                        assert new['prior_distance']==outold['prior_distance']
                        differences.extend(abs(new[k]-outold[k]) for k in new if k!='prior_distance')
                    error=max(differences);max_scalar_difference=max(max_scalar_difference,error)
                    check('primary_intervention_'+str((active,reset,drive,dt)),error<=2e-11,error)
                    record['maximum_scalar_difference_from_primary']=error
                    cases.append(record)
                    name=active+'/'+reset
                    groups[name]=max(groups.get(name,0.),record['normalized_max_row_tv'])
        report.update(status='PASS' if all(x['passed'] for x in checks) else 'DIAGNOSTIC_FAILURE',
            reconstruction=reconstruction,invariant_coordinates=inv_records,gauge_samples=gauge,
            generator_block_differences=block_differences,
            interventions=cases,normalized_row_tv_maxima=groups,
            maximum_intervention_scalar_difference=max_scalar_difference,
            literal_generator_row_sums={law:{str(d):literal_row_sums(q[law][d]) for d in (-1,0,1)} for law in laws},
            reference_literal_generator_is_independently_reconstructed=True,
            checks=checks,assertions=len(checks),passed=sum(x['passed'] for x in checks),
            primary_result_sha256=sha(data['primary_result']),mpmath=mp.__version__,numpy=np.__version__,
            gaussian_decimal_digits=80,taylor_degree=32)
    except BaseException as error:
        report.update(status='execution_failed',error=repr(error),traceback=traceback.format_exc())
    finally:
        if data:assert read_inputs(plan)==data
        report['input_bytes_unchanged']=bool(data)
        report['wall_seconds']=time.perf_counter()-start;report['cpu_seconds']=time.process_time()-cpu
        with (output/'RESULT.json').open('x') as f:json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
        print(json.dumps({k:v for k,v in report.items() if k not in ('checks','interventions','literal_generator_row_sums','traceback','gauge_samples')},sort_keys=True))
    if report['status']!='PASS':raise SystemExit(2)


if __name__=='__main__':
    main()
