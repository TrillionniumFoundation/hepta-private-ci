"""Independent saved-data readback; no candidate imports or calculations."""
import hashlib, json, math, os, resource, time, zipfile
from pathlib import Path
from fractions import Fraction as F

ROOT=Path('/workspace/scratch/29c21622cfa1/root_isaacs_positive_kernel_v1')
OUT=Path(__file__).resolve().parent/'actual_readonly_v1'
resource.setrlimit(resource.RLIMIT_CPU,(30,31))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
OUT.mkdir(exist_ok=False)
START=time.monotonic(); CHECKS=[]; READS={}
def check(name,value):
    CHECKS.append({'name':name,'passed':bool(value)})
    if not value: raise AssertionError(name)
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(name):
    p=ROOT/name
    a=p.stat(); b=p.read_bytes(); c=p.stat()
    check('stable '+name,(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns) and len(b)==a.st_size and len(b)<4<<20)
    v=pin(b)
    if name in READS: check('same reread '+name,READS[name]==v)
    READS[name]=v; return b
def doc(name): return json.loads(read(name))
def ret(name): return doc('actual_v1/returns/'+name)
def dump(name,v):
    b=(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with (OUT/name).open('xb') as f: f.write(b); f.flush(); os.fsync(f.fileno())
    assert (OUT/name).read_bytes()==b
    return pin(b)
def main():
    mf=doc('SOURCE_MANIFEST.json'); p=doc('PROTOCOL.json')
    check('source fixed',READS['SOURCE_MANIFEST.json']['sha256']=='b4b865e5172e79af6e57a5aae77fef7b0b23a4541ba74596d003eb7c68b4829c')
    sources={m['name']:pin(read('source/'+m['name'])) for m in mf['members']}
    check('all 3 source pins',sources=={m['name']:{k:m[k] for k in ('bytes','sha256')} for m in mf['members']} and len(sources)==3)
    for n in ('positive_kernel.py','run_once.py'):
        check('unchanged '+n,read('source/'+n)==read('pre_freeze_v1/source/'+n))
    read('pre_freeze_v1/source/experiment.py');read('pre_freeze_v1/PROTOCOL.json')
    req=doc('actual_v1/REQUEST.json'); status=doc('actual_v1/STATUS.original.json')
    before=doc('actual_v1/SOURCE_BEFORE.json');after=doc('actual_v1/SOURCE_AFTER.json')
    stdout=read('actual_v1/STDOUT.original');stderr=read('actual_v1/STDERR.original')
    result=ret('RESULT.json')
    check('actual result fixed',READS['actual_v1/returns/RESULT.json']=={'bytes':1946,'sha256':'5d94db7d27a51fe629d4289afad4552769bf4c9eaa8b59c94f19025d123da89a'})
    check('request pins',req['source_manifest']==READS['SOURCE_MANIFEST.json'] and req['protocol']==READS['PROTOCOL.json'])
    check('request argv',req['argv'][1:]==['-I','-B',str(ROOT/'source/experiment.py'),'--protocol',str(ROOT/'PROTOCOL.json'),'--output',str(ROOT/'actual_v1/returns')])
    check('limits/retry',req['cpu_seconds']==req['wall_seconds']==60 and req['address_space_bytes']==268435456 and req['retries']==0 and req['remote'] is False)
    check('terminal',status['passed'] is True and status['returncode']==0 and status['error'] is None and status['actual_attempt_number']==1 and status['automatic_retries']==0)
    check('streams',len(stdout)==status['stdout_bytes']==79 and len(stderr)==status['stderr_bytes']==0 and json.loads(stdout)=={'passed':True,'groups':3,'consistency_entries':75,'operator_calls':79})
    check('unchanged/results',before==after==sources and all(status[k] is True for k in ('source_before_after_equal','protocol_after_equal','manifest_after_equal')) and status['result']==READS['actual_v1/returns/RESULT.json'])
    check('resource use',status['wall_seconds']<60 and status['child_peak_rss_kib']<262144 and status['child_user_seconds']+status['child_system_seconds']<60)
    check('result scope',result['passed'] is True and result['groups']==['C01','M01','R01'] and result['finite_step_original_operator_equivalence'] is False and result['production_operator_modified'] is False and result['shared_network_or_full_multimodal_optimality_claim'] is False and result['sampling_models_encoder_targets_remote_native_calls']==0)
    tol=F(p['float_observation_tolerance']); expected=[]
    for h,na in zip(p['h_values'],(9,17,33,65,129)):
        for sigma in p['sigma_values']:
            for x in p['x_values']: expected.append((f'C01:h={h}:sigma={sigma}:x={x}',h,sigma,x,na,17,.2,.05,.03,.01,'trigonometric_u'))
    expected += [('M01:lower',1.,1.,0.,257,129,1.,0.,0.,0.,'bump_base'),('M01:upper',1.,1.,0.,257,129,1.,0.,0.,0.,'bump_base_plus_positive_bump'),('R01:sigma=1.0',1/16,1.,.7,33,17,.2,.05,.03,.01,'trigonometric_u'),('R01:sigma=-1.0',1/16,-1.,.7,33,17,.2,.05,.03,.01,'trigonometric_u')]
    ops=[];callback_count=payoff_count=0;expected_checks=[]
    for i,e in enumerate(expected,1):
        tag,h,sigma,x,na,nb,nu,rho,kappa,fee,profile=e
        o=ret(f'OPERATOR_{i:03d}.original.json');r=o['return'];inputs=o['inputs']
        check(f'op{i} identity',o['ordinal']==i and o['tag']==tag and o['parameters']=={'h':h,'sigma':sigma,'nu':nu,'rho':rho,'kappa':kappa,'cost_rate':fee} and inputs['x']==x and inputs['expectation_profile']==profile)
        check(f'op{i} shape/count',len(inputs['a_grid'])==na and len(inputs['b_grid'])==nb and r['finite_a_count']==na and r['finite_b_count']==nb and r['payoff_entries']==na*nb and r['gaussian_expectation_evaluations']==nb and all(len(r[k])==nb for k in ('expectations','gradient_score','gradient_output')))
        check(f'op{i} fixed grids',inputs['a_grid'][0]==-.5 and inputs['a_grid'][-1]==.5 and inputs['b_grid'][0]==(-.8 if i in (76,77) else -.16) and inputs['b_grid'][-1]==(.8 if i in (76,77) else .16) and inputs['a_grid']==sorted(inputs['a_grid']) and inputs['b_grid']==sorted(inputs['b_grid']))
        check(f'op{i} finite words',all(type(v) in (float,int) and math.isfinite(v) for k in ('expectations','gradient_score','gradient_output') for v in r[k]))
        check(f'op{i} active indices',type(r['active_a_index']) is int and type(r['active_b_index']) is int and 0<=r['active_a_index']<na and 0<=r['active_b_index']<nb and r['active_a']==inputs['a_grid'][r['active_a_index']] and r['active_b']==inputs['b_grid'][r['active_b_index']])
        check(f'op{i} smoothing',abs(F(r['soft_minus_hard_score']))<=F(h)**2/100+tol and abs(F(r['soft_score'])-F(r['hard_score'])-F(r['soft_minus_hard_score']))<=tol)
        check(f'op{i} saved root residuals',max(abs(F(r['hard_root_residual'])),abs(F(r['soft_root_residual'])))<=tol and r['hard_root_slope']>0 and r['soft_root_slope']>0)
        gs=list(map(F,r['gradient_score']));go=list(map(F,r['gradient_output']));slope=F(r['soft_root_slope'])
        check(f'op{i} positive q gradient and chain',min(gs)>=0 and min(go)>=0 and abs(sum(gs)-1)<=tol and max(abs(b-a/slope) for a,b in zip(gs,go))<=tol and abs(sum(gs)-F(r['gradient_score_sum']))<=tol and abs(sum(go)-F(r['gradient_output_sum']))<=tol and abs(sum(go)-1/slope)<=tol)
        check(f'op{i} nonexpansion observation',sum(go)<=1/(1+F(rho)*F(h))+tol)
        ops.append(o);callback_count+=len(r['expectations']);payoff_count+=na*nb
        expected_checks += [tag+':'+s for s in ('smoothing','roots','positive_gradient','gradient_sum','nonexpansion')]
        if i<=75: expected_checks += [tag+':hard_consistency',tag+':soft_consistency']
        elif i==77: expected_checks += ['M01:old_negative','M01:hard_positive','M01:soft_positive']
    expected_checks += ['R01:hard_sign_invariance','R01:soft_sign_invariance','fixed_matrix','fixed_operators','fixed_kernels','fixed_payoffs','fixed_formula_helpers']
    check('actual 79/1567/131943',len(ops)==result['operator_calls']==79 and callback_count==result['operator_expectation_callback_calls']==1567 and payoff_count==result['payoff_entries']==131943)
    rows=ret('CONSISTENCY_ALL_75.json');check('75 rows',len(rows)==result['consistency_matrix_entries']==75)
    for i,(row,o) in enumerate(zip(rows,ops),1):
        check(f'row{i} full originals',row==ret(f'CONSISTENCY_{i:03d}.original.json') and row['operator']==o['return'] and row['x']==o['inputs']['x'] and row['h']==o['parameters']['h'] and row['sigma']==o['parameters']['sigma'])
        for kind,const in (('hard',p['hard_generator_bound_constant']),('soft',p['soft_generator_bound_constant'])):
            residual=F(row[kind+'_generator_residual'])
            from_saved=(F(row['operator'][kind+'_output'])-F(row['u']))/F(row['h'])-F(row['generator'])
            check(f'row{i} {kind} arithmetic/bound',abs(residual-from_saved)<=tol and abs(residual)<=F(const)*F(row['h'])+tol)
    for h,s in zip(p['h_values'],result['summary_by_h']):
        group=[r for r in rows if r['h']==h]
        check(f'summary h{h}',s['h']==h and len(group)==15 and s['max_hard_generator_error']==max(abs(r['hard_generator_residual']) for r in group) and s['max_soft_generator_error']==max(abs(r['soft_generator_residual']) for r in group) and s['hard_bound']==.6*h and s['soft_bound']==.61*h)
    mono=ret('MONOTONICITY_COUNTEREXAMPLE.json')
    check('M01 original operands',mono['lower_operator']==ops[75]['return'] and mono['upper_operator']==ops[76]['return'] and mono['old_and_new_are_different_finite_step_operators'] is True)
    check('M01 negative old saved gain',mono['old_direct_gain']==result['old_direct_gain'] and mono['old_direct_gain']<0 and abs(F(mono['old_upper'])-F(mono['old_lower'])-F(mono['old_direct_gain']))<=tol)
    bound=F(mono['common_positive_kernel_increment_lower_bound']);check('M01 positive bound',bound>tol)
    for kind in ('hard','soft'):
        gain=F(mono['new_'+kind+'_gain'])
        check('M01 '+kind,gain>0 and gain+tol>=bound and abs(F(mono['upper_operator'][kind+'_output'])-F(mono['lower_operator'][kind+'_output'])-gain)<=tol and mono['new_'+kind+'_gain']==result['new_'+kind+'_gain'])
    sign=ret('SCALAR_FACTOR_SIGN.json')
    check('R01 original operands',sign['positive_factor']==ops[77]['return'] and sign['negative_factor']==ops[78]['return'] and sign['scope']=='scalar factor sign and symmetric grids only')
    for kind in ('hard','soft'):
        check('R01 '+kind,abs(F(sign[kind+'_difference']))<=tol and abs(F(sign['positive_factor'][kind+'_output'])-F(sign['negative_factor'][kind+'_output'])-F(sign[kind+'_difference']))<=tol)
    helpers=ret('FORMULA_CALL_COUNTS.json')
    check('formula helpers',helpers==p['expected_formula_helper_calls']==result['analytic_formula_helper_calls']=={'expected_u':1309,'bump_base':258,'expected_bump':131} and sum(helpers.values())==result['analytic_formula_helper_calls_total']==1698 and result['auxiliary_bump_bound_formula_calls']==2)
    checks=ret('CHECKS.json')
    check('555 original predicates',len(checks)==len(expected_checks)==result['internal_checks']==555 and [c['name'] for c in checks]==expected_checks and all(c['passed'] is True for c in checks))
    wanted_returns={f'OPERATOR_{i:03d}.original.json' for i in range(1,80)}|{f'CONSISTENCY_{i:03d}.original.json' for i in range(1,76)}|{'CONSISTENCY_ALL_75.json','MONOTONICITY_COUNTEREXAMPLE.json','SCALAR_FACTOR_SIGN.json','FORMULA_CALL_COUNTS.json','CHECKS.json','RESULT.json'}
    check('exact 160 return files',{f.name for f in (ROOT/'actual_v1/returns').iterdir()}==wanted_returns)
    report=doc('ARCHIVE_REPORT.json');archive=read('ACTUAL.original.zip')
    check('fixed whole archive',pin(archive)==report['archive']=={'bytes':245693,'sha256':'9a4912876f994afc1c07a8d6fefff010fd68b2c1527064e1877c9292451a1cce'})
    actual=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'actual_v1').rglob('*') if f.is_file())
    wanted=actual+['PROTOCOL.json','SOURCE_MANIFEST.json']+['source/'+n for n in sorted(sources)]
    check('171 member descriptors',len(actual)==166 and len(wanted)==len(set(wanted))==171 and [m['name'] for m in report['members']]==wanted)
    with zipfile.ZipFile(ROOT/'ACTUAL.original.zip') as z:
        check('exact ZIP membership',z.namelist()==wanted)
        for info,m in zip(z.infolist(),report['members']):
            with z.open(info) as f:
                raw=f.read((4<<20)+1)
                check('ZIP EOF '+info.filename,len(raw)<4<<20 and f.read(1)==b'')
            check('ZIP bytes/CRC '+info.filename,raw==read(info.filename) and info.CRC==m['crc'] and pin(raw)=={k:m[k] for k in ('bytes','sha256')})
    check('archive unchanged',pin(read('ACTUAL.original.zip'))==report['archive'])
    return {'schema':'repo-audit.isaacs-positive-kernel.saved-readback.v1','passed':True,'checks':len(CHECKS),
      'archive':report['archive'],'archive_members':171,'operator_returns':79,'consistency_originals':75,
      'return_files':160,'operator_q_callbacks':callback_count,'formula_helpers':helpers,'formula_helpers_total':1698,
      'payoff_entries':payoff_count,'original_predicates':555,'normal':status,'summary_by_h':result['summary_by_h'],
      'old_direct_gain':mono['old_direct_gain'],'new_hard_gain':mono['new_hard_gain'],'new_soft_gain':mono['new_soft_gain'],
      'positive_increment_bound':mono['common_positive_kernel_increment_lower_bound'],
      'scope':'Comparison-property reference, not natural-task quality gain or original finite-step equivalence.',
      'candidate_imports':0,'candidate_reruns':0,'new_exp_tanh_expectations_or_root_solves':0,'model_target_native_remote_calls':0,
      'wall_seconds':time.monotonic()-START}

try:
    result=main()
except BaseException as error:
    dump('CHECKS.partial.json',CHECKS);dump('READS.partial.json',READS)
    dump('FAILURE.json',{'type':type(error).__name__,'message':str(error),'wall_seconds':time.monotonic()-START})
    raise
dump('CHECKS.json',CHECKS);dump('READS.json',READS);rp=dump('RESULT.json',result)
print(json.dumps({'passed':True,'checks':len(CHECKS),'archive_members':171,'result':rp},sort_keys=True))
