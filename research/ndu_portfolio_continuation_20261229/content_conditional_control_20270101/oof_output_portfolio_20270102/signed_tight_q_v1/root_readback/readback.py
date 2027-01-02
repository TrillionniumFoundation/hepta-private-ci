"""Independent tight-Q saved-ratio checks; no original producer is imported."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time
import traceback

BASE = Path('/workspace/scratch/288d085a0982/signed-oof-tight-q-v1')
PINS = {
    'actual_8f914bbb/results/RESULT.json': (54274,'28002953d65aae81ca347c173033076f68610494572b3d184796eed5b0c66224'),
    'inputs/original.json': (96878,'9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc'),
    'inputs/readback.json': (30101,'2cc29acd1da433c803f7c6f3389ff89405795b432d54b8fd0320262b26ba9d9b'),
    'inputs/conservative.json': (46637,'0165f94a005543e9a75166ed14dbebf0bc17f094cdae6b617860c995f850de96')}
CHECKS = []


def check(name, value):
    CHECKS.append(dict(name=name,passed=bool(value)))
    if not value:
        raise ValueError(name)


def q(row):
    n,d=int(row['numerator']),int(row['denominator'])
    value=F(n,d)
    assert d>0 and (value.numerator,value.denominator)==(n,d)
    return value


def main():
    start=time.perf_counter()
    dest=Path(__file__).with_name('ROOT_READBACK.json')
    assert not dest.exists()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    def deadline(_s,_f):raise TimeoutError('15 second root check deadline')
    signal.signal(signal.SIGALRM,deadline);signal.alarm(15)
    result=dict(schema='hepta.tight-q-root-readback.v1',completed=False,checks=CHECKS,
        cases=[],error=None,new_models=0,new_coordinate_dots=0,new_row_aggregates=0,
        new_inverse_roots=0,new_waveforms=0,PCM16_nonzero_or_quality_claim=False)
    try:
        objects=[]
        for name,(size,digest) in PINS.items():
            b=(BASE/name).read_bytes()
            check('original bytes '+name,len(b)==size and hashlib.sha256(b).hexdigest()==digest)
            objects.append(json.loads(b))
        actual,original,readback,old=objects
        check('successful exact terminal',actual['functional_completion'] is True and actual['error'] is None)
        check('all named work within caps',all(0<=v<=actual['work_caps'][k] for k,v in actual['work'].items()))
        check('source and inputs unchanged',actual['inputs_unchanged'] is True and actual['source_unchanged'] is True
              and actual['input_before']==actual['input_after'] and actual['source_before']==actual['source_after'])
        check('no model, root or private row work',all(actual[k]==0 for k in ('models','inverse_roots','coordinate_dots',
              'fits','new_saved_row_aggregate_reductions','private_per_row_Q_reads','image_atom_reads','validation_test_reads','physical_weights_or_waveforms_written')))
        beta,ah=F(3602879701896397,2**55),F(2296835809958953,2**51)
        gains=[]
        for k,case in enumerate(actual['certificates']['cases']):
            src=original['reports'][k]['direction'];saved=readback['ray_summaries'][k];prior=old['certificates']['cases'][k]
            ar=-q(src['A']);Q=q(saved['speech_weighted_output_square']);g=-q(src['F_direction_interval'][1])
            L=(1+8*beta)*Q;cap=min(F(1),g/L,ar/Q);alpha=F(1);halvings=0
            while alpha>cap:
                alpha/=2;halvings+=1
                if halvings>1074:raise ValueError('step too small')
            df=alpha*g/2;du=df/ah;dm=2*ar*alpha;actual_dm=4*ar*alpha-2*Q*alpha*alpha
            factor=alpha/q(prior['alpha'])
            check(f'{k} same A/Q and direction',case['index']==k and q(case['original_A'])==-ar
                  and q(saved['A'])==-ar and q(case['exact_saved_Q'])==Q
                  and case['original_F_direction_interval']==src['F_direction_interval'])
            check(f'{k} valid curvature and support',0<Q<=F(1,2) and 2*ar*ar<=Q
                  and q(case['L_upper'])==L and L<=(1+8*beta)/2)
            check(f'{k} independent largest dyadic',q(case['alpha'])==alpha and q(case['ceiling'])==cap
                  and case['dyadic_exponent']==-halvings and alpha<=cap<2*alpha)
            check(f'{k} three exact lower bounds',q(case['delta_F_lower'])==df and q(case['delta_U_lower'])==du
                  and q(case['mean_speech_OOF_MSE_decrease_lower'])==dm)
            check(f'{k} two remainders',alpha*g-L*alpha*alpha/2>=df>0 and actual_dm>=dm>0)
            check(f'{k} exact ideal MSE decrease',q(case['ideal_real_mean_speech_OOF_MSE_decrease_exact'])==actual_dm)
            check(f'{k} three bounds share step factor',q(case['step_and_lower_bound_factor_vs_conservative'])==factor>=1
                  and df==q(prior['delta_F_lower'])*factor and du==q(prior['delta_U_lower'])*factor
                  and dm==q(prior['mean_speech_OOF_MSE_decrease_lower'])*factor)
            gains.append(df)
            result['cases'].append(dict(index=k,alpha=str(alpha),factor=str(factor),halvings=halvings,
                delta_F_lower=str(df),delta_U_lower=str(du),mean_MSE_exact_decrease=str(actual_dm)))
        check('four rays only and fixed ranking',len(gains)==4 and actual['certificates']['selected_index']==max(range(4),key=lambda k:gains[k]))
        check('no adoption or PCM claims',actual['adoption_authority']=='DENY_ALL' and not actual['certificates']['PCM16_nonzero_claimed']
              and not actual['certificates']['PCM16_quality_gain_claimed'] and not actual['certificates']['joint_signed_optimality_claimed'])
        result['completed']=True
    except BaseException as error:
        result['error']=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(passed=sum(c['passed'] for c in CHECKS),failed=sum(not c['passed'] for c in CHECKS),
            elapsed_seconds=time.perf_counter()-start,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        b=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
        with dest.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k] for k in ('completed','passed','failed','elapsed_seconds')}))
    return 0 if result['completed'] else 1


if __name__=='__main__':raise SystemExit(main())
