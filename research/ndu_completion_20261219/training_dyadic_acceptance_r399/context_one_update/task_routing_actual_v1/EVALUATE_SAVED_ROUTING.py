"""Finite task-conditional routing from saved outputs; validation selects, test evaluates."""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt, log1p, sinh
import hashlib,json,os,resource
resource.setrlimit(resource.RLIMIT_CPU,(10,15))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
BASE=Path('/home/agent/ndu-r399-recovery')
OUT=BASE/'saved_task_routing_actual_v1';OUT.mkdir(mode=0o700)
BETA=F.from_float(.1);C=F.from_float(1.+.02);LAMBDA=F.from_float(.005)
POLICIES=(('old_old','initial','initial'),('old_new','initial','final'),
          ('new_old','final','initial'),('new_new','final','final'))
checks=[]
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    if not ok:raise ValueError(name)
def encode(o):
    if type(o) is F:return dict(numerator=str(o.numerator),denominator=str(o.denominator))
    if type(o) is dict:return {k:encode(v) for k,v in o.items()}
    if type(o) in (tuple,list):return [encode(v) for v in o]
    return o
def write(name,o):
    raw=(json.dumps(encode(o),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    check('whole saved '+name,(OUT/name).read_bytes()==raw)
    return pin(raw)
raw=(BASE/'audit/training_context_actual_v1/R399_TRAINING_PRIORITY_ACTUAL.packet.json').read_bytes()
check('original actual packet',pin(raw)==dict(bytes=635526,sha256='ecf4c0cc4299234d48fc3461666d66690361a0c97fdf4759b077aa59d83de36a'))
packet=json.loads(raw);files={}
for m in packet.get('files',packet.get('members')):
    n=m.get('name',m.get('filename'));b=m['content'].encode()
    check('original member '+n,n not in files and pin(b)=={k:m[k] for k in ('bytes','sha256')})
    files[n]=b
protocol=dict(schema='hepta.saved-task-routing.protocol.v1',
 policies=POLICIES,beta=BETA,weights='128 equal atoms; 64 image, then 64 speech',
 selection='Maximize exact empirical F on validation among routes with each modality mean saved-MSE no worse than old.',
 test='Evaluate the already frozen validation choice and both original endpoints; no test reselection.',
 data_status='Development heldout already examined in original reports; not a new blinded test.',
 target='Observed binary64 continuation law; no exact reconstructed-pixel claim.',
 original_training_job='1a2d36f4e93-5600-28fb',new_model_forwards=0,physical_fees_included=False)
protocol_pin=write('PROTOCOL.json',protocol)
def evaluation(phase,split):
    name='EVALUATION.context_ndu.'+phase+'.'+split+'.json'
    v=json.loads(files[name])
    check(name+' fixed binding',v['phase']==phase and v['split']==split
          and v['heldout_kind']=='development_heldout' and not v['used_for_step_selection'])
    y=tuple(F.from_float(x) for x in v['content']['continuation'])
    check(name+' support',len(y)==128 and all(F(-9,4)<=x<=F(-1,4) for x in y))
    losses={k:tuple(F.from_float(x) for x in v['content'][k]['per_example_mse']) for k in ('image','speech')}
    check(name+' losses',all(len(x)==64 and all(t>=0 for t in x) for x in losses.values()))
    return dict(source=pin(files[name]),generation=v['generation'],y=y,losses=losses,
                input_bindings=v['private_inputs'],predictions=v['private_predictions'])
def interval(y):
    mean=sum(y,F(0))/128;v=sum((x-mean)**2 for x in y)/128;s=1+v;scale=1<<64
    q=s.numerator*scale*scale//s.denominator;r=isqrt(q)
    exact=r*r*s.denominator==s.numerator*scale*scale
    lo=F(r,scale);hi=lo if exact else F(r+1,scale)
    check('root enclosure',lo*lo<=s<=hi*hi)
    return dict(mean=mean,variance=v,root_lower=lo,root_upper=hi,
                lower=mean-BETA*(hi-1),upper=mean-BETA*(lo-1))
def approximate_u(f):
    low,high=-4.,0.
    for _ in range(80):
        mid=(low+high)/2
        h=float(C)*mid+float(LAMBDA)*log1p(2*sinh(mid/2)**2)
        if h<float(f):low=mid
        else:high=mid
    return (low+high)/2
def route(policy,observed):
    label,im,sp=policy;i,s=observed[im],observed[sp]
    y=i['y'][:64]+s['y'][64:]
    return dict(policy=label,image_phase=im,speech_phase=sp,
       mean_mse=dict(image=sum(i['losses']['image'],F(0))/64,
                     speech=sum(s['losses']['speech'],F(0))/64),
       F=interval(y),continuation_hex=[float(x).hex() for x in y],
       source_generations=dict(image=i['generation'],speech=s['generation']),
       source_predictions=dict(image=i['predictions']['image'],speech=s['predictions']['speech']))
phase='VALIDATION';result=None;error=None;validation=[];test={};selection=None
try:
    val={p:evaluation(p,'validation') for p in ('initial','final')}
    check('validation shared targets',val['initial']['input_bindings']==val['final']['input_bindings'])
    old_means={k:sum(val['initial']['losses'][k],F(0))/64 for k in ('image','speech')}
    for p in POLICIES:
        row=route(p,val);row['feasible']=all(row['mean_mse'][k]<=old_means[k] for k in old_means)
        validation.append(row)
    feasible=[r for r in validation if r['feasible']]
    winner=max(feasible,key=lambda r:r['F']['lower'])
    others=[r for r in feasible if r['policy']!=winner['policy']]
    gap=winner['F']['lower']-max((r['F']['upper'] for r in others),default=winner['F']['lower'])
    check('strict finite-set optimum or singleton',not others or gap>0)
    selection=dict(protocol=protocol_pin,policy=winner['policy'],image_phase=winner['image_phase'],
        speech_phase=winner['speech_phase'],validation=validation,finite_feasible_gap_lower=gap,
        H_profile=dict(linear=C,log_cosh=LAMBDA,derivative_lower=C-LAMBDA,derivative_upper=C+LAMBDA),
        no_test_statistics_in_selection=True,development_analysis=True)
    selection_pin=write('SELECTION_FROZEN_BEFORE_TEST.json',selection)
    phase='TEST_FIXED_POLICY'
    observed={p:evaluation(p,'test') for p in ('initial','final')}
    check('test shared targets',observed['initial']['input_bindings']==observed['final']['input_bindings'])
    byname={p[0]:p for p in POLICIES}
    for label in dict.fromkeys(('old_old','new_new',winner['policy'])):
        test[label]=route(byname[label],observed)
    chosen=test[winner['policy']]
    gain={label:chosen['F']['lower']-test[label]['F']['upper'] for label in ('old_old','new_new')}
    result=dict(selection=selection_pin,selected_policy=winner['policy'],validation=validation,test=test,
       selected_test_gain_F_lower=gain,
       selected_test_gain_implicit_U_lower={k:(v/(C+LAMBDA) if v>=0 else v/(C-LAMBDA)) for k,v in gain.items()},
       selected_test_each_modality_no_worse_than_old={k:chosen['mean_mse'][k]<=test['old_old']['mean_mse'][k] for k in ('image','speech')},
       approximate_U={k:approximate_u((v['F']['lower']+v['F']['upper'])/2) for k,v in test.items()},
       approximate_U_is_not_outward_interval=True,new_model_calls=0,new_model_backwards=0,
       serving_cost_measured=False,production_activation=False,simultaneous_multimodal_semantic_claim=False)
except BaseException as e:error=dict(type=type(e).__name__,message=str(e))
record=dict(schema='hepta.saved-task-routing.actual.v1',status='PASS' if error is None else 'FAILED',
            phase=phase,checks=checks,result=result,validation_prefix=validation,test_prefix=test,first_error=error)
identity=write('ACTUAL_RESULT.json',record)
brief=dict(status=record['status'],first_error=error,checks=len(checks),result=identity)
if result:
    brief.update(selected=result['selected_policy'],test_U_approx=result['approximate_U'],
       test_F_gain_lower={k:float(v) for k,v in result['selected_test_gain_F_lower'].items()},
       test_U_gain_lower={k:float(v) for k,v in result['selected_test_gain_implicit_U_lower'].items()},
       per_modality_nonregression=result['selected_test_each_modality_no_worse_than_old'],
       validation_feasible=[r['policy'] for r in validation if r['feasible']])
write('SUMMARY.json',brief);print(json.dumps(brief,sort_keys=True))
raise SystemExit(0 if error is None else 1)
