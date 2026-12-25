"""Global joint exact/F64 max-margin on one frozen Q48 READ-bias axis.

At most two crossing-neighbor proposals and one eight-row actor qualification.
No LP, BP, encoder, new world, native call or replacement of the old candidate.
"""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'
import argparse
from fractions import Fraction as F
import hashlib
import importlib.machinery
import importlib.util
import json
import math
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
Z=F(0)
Q=2**48


def need(value,message):
    if not value:raise ValueError(message)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(path,identity):
    raw=Path(path).read_bytes();need(pin(raw)==identity,'input identity: '+str(path));return raw


def save(root,name,value):
    raw=value if isinstance(value,bytes) else (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    need(len(raw)<8*1024**2,'artifact limit')
    with (root/name).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    (root/name).chmod(0o600)
    return {'file':name,**pin(raw)}


def module(path,name):
    loader=importlib.machinery.SourceFileLoader(name,str(path))
    spec=importlib.util.spec_from_loader(name,loader)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


def floor(value):return value.numerator//value.denominator
def ceil(value):return -((-value.numerator)//value.denominator)
def power2(exponent):return F(2**exponent) if exponent>=0 else F(1,2**(-exponent))


def rounding_bound(value):
    need(value>0 and value<power2(1023),'bounded finite RN-even domain')
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    if value<power2(exponent):exponent-=1
    need(power2(exponent)<=value<power2(exponent+1),'exact exponent bracket')
    need(exponent>=-1022,'global bound includes subnormal half-ulp')
    return power2(exponent-53),exponent


def rn_add_certificate(parent,bias):
    word=float(bias);need(F(word)==bias,'Q48 word represented exactly in F64')
    rounded=float(parent+word);need(math.isfinite(rounded),'finite scalar sum')
    exact_sum=F(parent)+bias;represented=F(rounded)
    lower=(F(math.nextafter(rounded,-math.inf))+represented)/2
    upper=(represented+F(math.nextafter(rounded,math.inf)))/2
    even=not(struct.unpack('<Q',struct.pack('<d',rounded))[0]&1)
    need((lower<=exact_sum<=upper) if even else (lower<exact_sum<upper),'RN-even inverse interval')
    return rounded,{'exact_sum':str(exact_sum),'rounded':str(represented),'error':str(represented-exact_sum),
        'inverse_lower':str(lower),'inverse_upper':str(upper),'endpoints_closed':even}


def gaps(rows,score_rows):
    need(len(rows)==len(score_rows),'complete score rows')
    all_gaps=[]
    for row,scores in zip(rows,score_rows):
        need(row['node']==scores['node'],'score row identity')
        exact=[F(value) for value in scores['exact_scores']]
        floats=[F(word) for word in struct.unpack('<6d',bytes.fromhex(scores['F64_scores_hex']))]
        target=row['target']
        for other,legal in enumerate(row['mask']):
            if not legal or other==target:continue
            x=exact[target]-exact[other];y=floats[target]-floats[other]
            all_gaps.append({'node':row['node'],'target':target,'other':other,'strict':other<target,
                'exact':str(x),'F64':str(y),'joint':str(min(x,y))})
    return {'minimum_exact':str(min(F(item['exact']) for item in all_gaps)),
        'minimum_F64':str(min(F(item['F64']) for item in all_gaps)),
        'minimum_joint':str(min(F(item['joint']) for item in all_gaps)),'all_gaps':all_gaps}


def main(options):
    cpu,time0=time.process_time(),time.monotonic()
    protocol_raw=Path(options.protocol).read_bytes();p=json.loads(protocol_raw)
    need(pin(Path(__file__).read_bytes())==p['source'],'frozen scientific source')
    root=Path(options.output);root.mkdir(mode=0o700,parents=True,exist_ok=False)
    result={'schema':'hepta.one-bias-joint-maxmargin-result.v1','completed':False,'status':'running',
        'protocol':pin(protocol_raw),'source':p['source'],'new_backward_calls':0,'new_LP_calls':0,
        'new_DP_calls':0,'new_encoder_calls':0,'new_native_calls':0,'new_worlds':0,
        'old_selected_parameter_changed':False,'production_adoption':False}
    save(root,'PROTOCOL.json',p);limits=p['limits']
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(limits['CPU_soft_seconds'],limits['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS,(limits['memory_max_bytes'],)*2)
    def deadline(_signal,_frame):raise TimeoutError('frozen wall limit')
    signal.signal(signal.SIGALRM,deadline);signal.alarm(limits['wall_seconds'])
    try:
        import numpy as np
        result['environment']={'Python':platform.python_version(),'NumPy':np.__version__,'threads':1,
            'platform':platform.platform(),'executable':sys.executable}
        path=Path(options.input);files={name:read(path/name,identity) for name,identity in p['inputs'].items()}
        fixture=json.loads(files['fixture']);terminal={item['node']:item for item in json.loads(files['terminal'])}
        eta_result=json.loads(files['eta_result']);bp_result=json.loads(files['bp_result'])
        need(pin(files['direct_parameters'])==eta_result['selected']['parameters'],'archived direct parameter binding')
        support=module(path/'support_source','maxmargin_original_support')
        policy=module(path/'policy_source','maxmargin_original_policy')
        codec=module(path/'codec_source','maxmargin_original_codec')
        source_rows=[row for row in fixture['rows'] if row['arm']=='eta1_selected_bias']
        need([row['node'] for row in source_rows]==p['fixed']['nodes'],'fixed support order')
        rows=[]
        for item in source_rows:
            phi=np.frombuffer(bytes.fromhex(item['phi_f64le_hex']),dtype='<f8').copy()
            base=np.frombuffer(bytes.fromhex(item['base_f64le_hex']),dtype='<f8').copy()
            mask=[bool(item['mask_u8']&(1<<a)) for a in range(6)]
            need(phi.shape==(53,) and base.shape==(6,) and phi[48]==1,'same constant-feature head')
            posterior=F(terminal[item['node']]['posterior']);g=float(2*posterior-1)
            need(base[0]==0 and base[4]==-g-float(phi[51]) and base[5]==g-float(phi[51]),'original decoder binding')
            need(mask[item['target_action']],'legal frozen target')
            rows.append({'node':item['node'],'state':item['physical_state'],'tick':item['tick'],
                'target':item['target_action'],'posterior':posterior,'phi':phi,'base':base,'mask':mask})
        radius=F(p['fixed']['radius']);need(0<radius<=1,'bounded Q48 scalar class')
        comparisons=[]
        for row in rows:
            target=row['target']
            for other,legal in enumerate(row['mask']):
                if not legal or other==target:continue
                coefficient=int(target==2)-int(other==2)
                intercept=F(float(row['base'][target]))-F(float(row['base'][other]))
                comparisons.append({'node':row['node'],'target':target,'other':other,
                    'strict':other<target,'coefficient':coefficient,'intercept':str(intercept)})
        categories={a:[item for item in comparisons if item['coefficient']==a] for a in (-1,0,1)}
        need(all(categories.values()),'fixed instance requires both slopes and fixed comparisons')
        L=min(F(item['intercept']) for item in categories[1]);U=min(F(item['intercept']) for item in categories[-1])
        C=min(F(item['intercept']) for item in categories[0]);crossing=(U-L)/2;peak=(L+U)/2
        continuous_upper=min(C,peak,L+radius,U+radius)
        low,high=ceil(-radius*Q),floor(radius*Q)
        need(F(low,Q)<=crossing<=F(high,Q),'crossing inside frozen radius grid')
        candidates=sorted({max(low,min(high,k)) for k in (floor(crossing*Q),ceil(crossing*Q))})
        need(1<=len(candidates)<=2,'fixed two-neighbor proposals')
        magnitude=max(abs(F(float(row['base'][2])))+radius for row in rows)
        epsilon,exponent=rounding_bound(magnitude)
        need(epsilon<F(1,2*Q),'RN error smaller than half a grid step')
        result['affine_envelope']=save(root,'AFFINE_ENVELOPE.json',{'all_legal_comparisons':comparisons,
            'L':str(L),'U':str(U),'fixed_ceiling_C':str(C),'crossing':str(crossing),'crossing_peak':str(peak),
            'continuous_upper':str(continuous_upper),'radius':str(radius),
            'Q48_domain':[str(low),str(high)],'candidate_integers':list(map(str,candidates)),
            'global_RN_absolute_error_bound':str(epsilon)})
        proposed=[]
        for k in candidates:
            bias=F(k,Q);score_rows=[];rounding=[]
            for row in rows:
                exact_scores=[F(float(word)) for word in row['base']];exact_scores[2]+=bias
                f64_scores=row['base'].copy()
                f64_scores[2],certificate=rn_add_certificate(float(row['base'][2]),bias)
                need(abs(F(certificate['error']))<=epsilon,'candidate within global RN bound')
                rounding.append({'node':row['node'],**certificate})
                score_rows.append({'node':row['node'],'exact_scores':list(map(str,exact_scores)),
                    'F64_scores_hex':f64_scores.astype('<f8').tobytes().hex()})
            margins=gaps(rows,score_rows)
            need(F(margins['minimum_joint'])<=continuous_upper and F(margins['minimum_joint'])<=C,'fixed/affine upper')
            proposed.append({'k':str(k),'bias':str(bias),'squared_L2':str(bias*bias),
                'margins':margins,'scores':score_rows,'RN_certificates':rounding})
        result['proposals']=save(root,'TWO_NEAREST_PROPOSALS.private.json',proposed)
        selected=min(proposed,key=lambda item:(-F(item['margins']['minimum_joint']),abs(F(item['bias'])),int(item['k'])))
        margin=F(selected['margins']['minimum_joint']);need(margin>0,'positive target margin')
        excluded=[k for k in (min(candidates)-1,max(candidates)+1) if low<=k<=high];outside_upper=None
        if margin==continuous_upper:proof_mode='continuous upper attained'
        else:
            need(C>peak,'cone-neighbor certificate requires fixed ceiling above crossing peak')
            if excluded:
                distance=min(abs(F(k,Q)-crossing) for k in excluded);outside_upper=min(C,peak-distance)
                need(margin>outside_upper,'selected dominates every excluded-grid affine bound')
            proof_mode='both nearest evaluated; every farther grid point bounded by affine cone'
        certificate={'all_legal_comparisons':comparisons,'L':str(L),'U':str(U),'fixed_ceiling_C':str(C),
            'crossing':str(crossing),'crossing_peak':str(peak),'continuous_upper':str(continuous_upper),
            'radius':str(radius),'Q48_domain':[str(low),str(high)],'candidate_integers':list(map(str,candidates)),
            'excluded_neighbor_integers':list(map(str,excluded)),
            'all_excluded_joint_margin_upper':None if outside_upper is None else str(outside_upper),
            'selected_joint_margin':str(margin),'global_Q48_joint_maximum_certified':True,'proof_mode':proof_mode,
            'rounding_magnitude_bound':str(magnitude),'rounding_binade_exponent':exponent,
            'rounding_absolute_error_bound':str(epsilon),'rounding_contract':'IEEE754 F64 round-to-nearest ties-to-even',
            'scope':'One shared READ-bias Q48 axis, original radius, exact affine AND F64 scores, every legal fixed/editable comparison; not all159'}
        result['certificate']=save(root,'MAXMARGIN_CERTIFICATE.json',certificate)
        delta=np.zeros((3,53),dtype='<f8');delta[1,48]=float(F(selected['bias']))
        check,actual_scores,raw=support.candidate_check(np,policy,codec,delta,rows,radius)
        need(check['accepted'],'selected failed original actor/exact/radius/codec gate')
        for predicted,actual in zip(selected['scores'],actual_scores):
            need(predicted['node']==actual['node'] and predicted['exact_scores']==actual['exact_scores']
                and predicted['F64_scores_hex']==actual['F64_scores_hex'],'actual six-score semantics differs')
        actual_margins=gaps(rows,actual_scores);need(actual_margins==selected['margins'],'actual score margins')
        result['selected']={'k':selected['k'],'bias':selected['bias'],'squared_L2':selected['squared_L2'],
            'minimum_joint_margin':str(margin),'minimum_exact_margin':actual_margins['minimum_exact'],
            'minimum_F64_margin':actual_margins['minimum_F64'],
            'all_action_additive_error_strict_radius':str(margin/2),
            'perturbation_scope':'Same eight rows/masks; independent error per score strictly below m/2. No unseen feature or dynamics bound.',
            'parameters':save(root,'maxmargin.f64le',raw),'qualification':check,
            'scores':save(root,'SELECTED_SCORES.private.json',actual_scores)}
        comparisons_saved=[]
        for label,key,parameter_record in (
            ('old_minimum_change','direct_scores',eta_result['selected']),
            ('bp64_f64','bp_f64_scores',next(c for c in bp_result['checkpoint_checks'] if c['label']=='adam_margin_step64_f64')),
            ('bp64_q48','bp_q48_scores',next(c for c in bp_result['checkpoint_checks'] if c['label']=='adam_margin_step64_q48'))):
            observed=json.loads(files[key]);metrics=gaps(rows,observed)
            need(all(item['F64_action']==row['target'] and item['exact_action']==row['target'] for item,row in zip(observed,rows)),
                'archived comparison action identities')
            comparisons_saved.append({'label':label,'parameters':parameter_record['parameters'],
                'squared_L2':parameter_record['squared_L2'],'margins':metrics,
                'new_model_or_actor_calls':0,'scores_identity':p['inputs'][key]})
        result['archived_comparison']=save(root,'ARCHIVED_COMPARISON.json',comparisons_saved)
        result['counts']=dict(support.COUNTS)
        need(result['counts']['new_original_risk159_action_calls']==8 and result['counts']['candidate_Q96_row_admissions']==8,
            'one eight-row actual qualification')
        result['same_source_two_law_PMF_by_action_induction']=True
        result['PMF_scope']='Original independent K gate, both old laws, same transitions/fees; no new J gain, native deployment or physical cost coverage'
        result['new_parameter_replaces_old_selection']=False
        result['completed'],result['status']=True,'one_coordinate_joint_maxmargin_qualified'
    except Exception as error:
        result['status']='failed';result['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        result['CPU_seconds_before_final_serialization']=time.process_time()-cpu
        result['wall_seconds_before_final_serialization']=time.monotonic()-time0
        result['max_RSS_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        save(root,'RESULT.json',result)
        summary={key:result.get(key) for key in ('completed','status','selected','counts','error',
            'CPU_seconds_before_final_serialization','wall_seconds_before_final_serialization')}
        save(root,'SUMMARY.json',summary);print(json.dumps(summary,sort_keys=True),flush=True)
    if not result['completed']:raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for argument in ('protocol','input','output'):parser.add_argument('--'+argument,required=True)
    main(parser.parse_args())
