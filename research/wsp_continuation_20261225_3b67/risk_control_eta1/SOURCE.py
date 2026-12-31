"""New eta=1 profile: exact one/two-bias programming, no LP/DP/backprop.

The original risk159 failure stays immutable. Saved dual potentials are analyzed
as source-bound price certificates, never substituted for an actual159 forward.
"""
import os
for _name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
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
import zipfile
Z=F(0)
SAVED_BYTES=0

def need(value,message):
    if not value:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path,identity):
    path=Path(path);need(path.is_file() and not path.is_symlink(),'regular input')
    raw=path.read_bytes();need(pin(raw)==identity,'input pin: '+str(path));return raw

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def save(root,name,value,binary=False):
    global SAVED_BYTES
    raw=value if binary else encoded(value);need(len(raw)<8*1024**2 and SAVED_BYTES+len(raw)<=64*1024**2,'artifact bound')
    path=root/name
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600);SAVED_BYTES+=len(raw);return {'file':name,**pin(raw)}

def ceil(q):return -((-q.numerator)//q.denominator)

def even(value):return not (struct.unpack('<Q',struct.pack('<d',value))[0]&1)

def lower(old,new,closed):
    if old is None or new>old[0]:return (new,closed)
    return (new,old[1] and closed) if new==old[0] else old

def upper(old,new,closed):
    if old is None or new<old[0]:return (new,closed)
    return (new,old[1] and closed) if new==old[0] else old

def scalar_read(rows,radius,reserve):
    """Exact affine and F64 RN-addition intervals, then minimum-absolute Q48."""
    lo,hi=(-radius,True),(radius,True);fixed=[];constraints=[]
    for row in rows:
        a=row['target']
        for b,legal in enumerate(row['mask']):
            if not legal or b==a:continue
            strict=b<a;coefficient=int(a==2)-int(b==2)
            gap=F(float(row['base'][b]))-F(float(row['base'][a]))
            if not coefficient:
                if gap>0 or (strict and gap==0):fixed.append({'node':row['node'],'other':b,'gap':str(gap),'strict':strict})
                continue
            boundary=(gap+reserve)/coefficient;closed=not strict if reserve==0 else True
            if coefficient==1:lo=lower(lo,boundary,closed)
            else:hi=upper(hi,boundary,closed)
            # A single bias times phi[48]=1 is exact; zeros add no error.
            # Invert the only nontrivial RN operation parent_READ+bias.
            y=float(row['base'][b] if a==2 else row['base'][a]);is_even=even(y)
            original=F(float(row['base'][2]));value=F(y)
            previous=F(math.nextafter(y,-math.inf));following=F(math.nextafter(y,math.inf))
            if a==2 and strict:lo=lower(lo,(value+following)/2-original,not is_even)
            elif a==2:lo=lower(lo,(previous+value)/2-original,is_even)
            elif strict:hi=upper(hi,(previous+value)/2-original,not is_even)
            else:hi=upper(hi,(value+following)/2-original,is_even)
            constraints.append({'node':row['node'],'other':b,'coefficient':coefficient,'exact_gap':str(gap),'strict':strict})
    Q=2**48
    kmin=ceil(lo[0]*Q) if lo[1] else (lo[0]*Q).numerator//(lo[0]*Q).denominator+1
    kmax=(hi[0]*Q).numerator//(hi[0]*Q).denominator if hi[1] else ceil(hi[0]*Q)-1
    feasible=not fixed and kmin<=kmax;k=max(kmin,min(0,kmax)) if feasible else None
    report={'schema':'hepta.READ-bias-exact-grid-interval.v1','reserve':str(reserve),'lower':str(lo[0]),'lower_closed':lo[1],
        'upper':str(hi[0]),'upper_closed':hi[1],'Q48_k_min':str(kmin),'Q48_k_max':str(kmax),'selected_k':None if k is None else str(k),
        'feasible_on_Q48_grid_within_original_radius':feasible,'fixed_failures':fixed,'constraints':constraints,
        'scope':'minimum-absolute READ-only Q48 bias under recorded affine/F64 constraints; not all159 minimum norm'}
    return None if k is None else F(k,Q),report

def bias2(rows,reserve):
    """Exact minimum norm of a closed reserve polyhedron in WAIT/READ biases."""
    bounds={};fixed=[]
    for row in rows:
        a=row['target']
        for b,legal in enumerate(row['mask']):
            if not legal or b==a:continue
            coefficient=(int(a==1)-int(b==1),int(a==2)-int(b==2))
            gap=F(float(row['base'][b]))-F(float(row['base'][a]))
            if coefficient==(0,0):
                if gap>0 or (b<a and gap==0):fixed.append({'node':row['node'],'other':b,'gap':str(gap)})
            else:bounds[coefficient]=max(bounds.get(coefficient,gap+reserve),gap+reserve)
    lines=sorted(bounds.items());points=[(Z,Z)]
    for (a,b),rhs in lines:
        norm=a*a+b*b;points.append((rhs*a/norm,rhs*b/norm))
    for i,((a,b),rhs) in enumerate(lines):
        for (c,d),right in lines[i+1:]:
            determinant=a*d-b*c
            if determinant:points.append(((rhs*d-b*right)/determinant,(a*right-rhs*c)/determinant))
    feasible=[q for q in points if not fixed and all(a*q[0]+b*q[1]>=rhs for (a,b),rhs in lines)]
    winner=min(feasible,key=lambda q:(q[0]**2+q[1]**2,q)) if feasible else None
    report={'reserve':str(reserve),'exact_lines':[{'coefficient':list(a),'rhs':str(b)} for a,b in lines],
        'enumerated_points':len(points),'feasible_points':len(feasible),'fixed_failures':fixed,
        'exact_minimum_closed_reserve_point':None if winner is None else list(map(str,winner)),
        'exact_minimum_closed_reserve_squared_norm':None if winner is None else str(winner[0]**2+winner[1]**2),
        'proof':'closed2D polyhedron minimum of squared norm is0, a one-face projection, or a two-face intersection; all enumerated; original radius and savedF64 checked separately'}
    return winner,report

def price_terms(fee,eta,beta,kappa):
    need(beta>0 and kappa>=0,'price domain')
    hm,h0,hp=[max(fee+z-eta,Z) for z in (-1,0,1)]
    A=beta+kappa*(hp-hm)/2;rho=kappa*((hm+hp)/2-h0);U0=-beta*fee-kappa*h0
    return A,rho/A,U0

def main(options):
    cpu,wall=time.process_time(),time.monotonic();sys.set_int_max_str_digits(100000)
    raw=Path(options.protocol).read_bytes();p=json.loads(raw);root=Path(options.output);root.mkdir(mode=0o700,parents=True,exist_ok=False)
    need(p['new_eta']=='1' and p['root_K32']==427465620,'fixed new control and original root gate')
    result={'schema':'hepta.eta1-control-bias-programming.v1','completed':False,'source':pin(Path(__file__).read_bytes()),'protocol':pin(raw),
        'old159_profile_changed_explicitly':True,'old159_unreachability_result_unchanged':True,'native_calls':0,'new_encoder_calls':0,
        'new_LP_calls':0,'new_DP_calls':0,'model_backward_calls':0,'new_worlds':0,'production_adoption':False}
    save(root,'PROTOCOL.json',p);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(90,100));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(TimeoutError('wall bound')));signal.alarm(120)
    try:
        import numpy as np
        result['environment']={'Python':platform.python_version(),'NumPy':np.__version__,'platform':platform.platform(),'BLAS_threads':1}
        reference=Path(options.reference);old=Path(options.continuation)
        paths={'rows':old/'results_lan_v1/TARGET_ROWS.private.json','arrays':old/'results_lan_v1/FIXED_ROWS.private.npz',
            'world_archive':old/'SUPPORT_INPUT.private.zip','support_source':old/'SOURCE.py','graph_source':old/'graph_source.py',
            'policy_source':reference/'policy.py','codec_source':reference/'codec.py','risk_source':reference/'risk_graph.py',
            'dual_arrays':Path(options.ndu)/'results_lan_v1/SOLVER_RAW_2.private.npz','dual_records':Path(options.ndu)/'results_lan_v1/ETA_RESULTS.json'}
        files={name:read(path,p['inputs'][name]) for name,path in paths.items()}
        support=load(paths['support_source'],'eta1_continuation_support');graph=load(paths['graph_source'],'eta1_graph')
        policy=load(paths['policy_source'],'eta1_original_policy');codec=load(paths['codec_source'],'eta1_original_codec');risk=load(paths['risk_source'],'eta1_original_risk')
        target=json.loads(files['rows']);need(len(target)==8,'fixed8row scope')
        with np.load(io.BytesIO(files['arrays']),allow_pickle=False) as a:old_phi=a['phi'].copy();old_base=a['base'].copy();masks=a['masks'].tolist();actions=a['target'].tolist()
        with zipfile.ZipFile(io.BytesIO(files['world_archive'])) as z:
            world_raw=z.read('world.json.gz');need(pin(world_raw)==p['world'],'source world');world=json.loads(gzip.decompress(world_raw))
        radius,eta,eta_old=F(p['radius']),F(1),F(p['original_eta'])
        rows,original_rows,terminal=[],[],[]
        for position,t in enumerate(target):
            need(actions[position]==t['target'] and masks[position]==world['masks'][t['state']],'target/mask binding')
            posterior=F(float(world['raw_laws']['learned']['posterior'][t['state']]))
            fee=F(t['fee']);phi=old_phi[position].astype('<f8').copy();base=old_base[position].astype('<f8').copy()
            old_scale,old_shift,_=risk.terms(fee,eta_old);g=float(2*posterior-1)
            need(phi[51]==float(old_shift) and phi[52]==float(old_scale),'original risk features')
            need(base[4]==-g-float(old_shift) and base[5]==g-float(old_shift),'original terminal decoder')
            old_row={'node':t['node'],'state':t['state'],'tick':t['tick'],'target':t['target'],'posterior':posterior,'mask':masks[position],
                'phi':phi.copy(),'base':base.copy()};original_rows.append(old_row)
            A,shift,U0=price_terms(fee,eta,F(1),F(5));need((A,shift,U0)==risk.terms(fee,eta),'formula agrees on original-price domain')
            phi[51],phi[52]=float(shift),float(A);base[4],base[5]=-g-float(shift),g-float(shift)
            rows.append(dict(old_row,phi=phi,base=base))
            scores={a:F(float(base[a])) for a in (0,4,5)};best=max(scores,key=lambda a:(scores[a],-a))
            terminal.append({'node':t['node'],'tick':t['tick'],'target':t['target'],'fee':str(fee),'posterior':str(posterior),
                'eta':'1','A':str(A),'shift':str(shift),'F64_shift':str(F(float(shift))),
                'F64_scores':{str(a):str(scores[a]) for a in scores},'terminal_best':best,
                'terminal_target_correct':None if t['target'] in (1,2,3) else best==t['target']})
        result['terminal_check']=save(root,'ETA1_TERMINAL_CHECK.json',terminal)
        result['all_three_terminal_targets_pass']=all(t['terminal_target_correct'] is not False for t in terminal)
        # Prices from the old LP dual: only an inherited call-column repair is
        # raised to its Q64 upper endpoint, then every source column is checked.
        with np.load(io.BytesIO(files['dual_arrays']),allow_pickle=False) as a:
            local=184-int(a['first']);need(int(a['status'][local])==0,'saved eta1 LP success')
            y=[F(float(v)) for v in a['max_dual_equalities'][local]];z=[max(F(float(v)),Z) for v in a['max_dual_inequalities'][local]]
        record=json.loads(files['dual_records'])['rows'][184];need(record['eta']=='1' and record['ordinal']==184,'selected eta identity')
        repaired=F(record['dual_repair']['corrected_calls_multiplier']['Q64'][1],2**64);need(repaired>=z[2],'repair contains raw call multiplier')
        beta,kappa,cost=1+z[0],5+20*z[1],F(1,100)+repaired
        graph_files,_=graph.archive_read(paths['world_archive'],p['inputs']['world_archive']);nodes=graph.primary_nodes(graph_files)
        columns=graph.columns(nodes);reward,hinge=graph.coefficients(nodes,columns,F(1));residuals=[]
        for (index,action),r,h in zip(columns,reward,hinge):
            flow=y[index]-sum((prob*y[child] for prob,child in nodes[index]['edges'].get(action,())),Z)
            residuals.append(flow-(beta*r-kappa*h-cost))
        need(min(residuals)>=0,'exact repaired source dual feasibility')
        dual_rows=[]
        for t in target:
            node=nodes[t['node']];A,shift,U0=price_terms(node['fee'],F(1),beta,kappa);g=2*node['positive']-1
            scores={0:Z,4:-g-shift,5:g-shift}
            for action,edges in node['edges'].items():scores[action]=(sum((prob*y[child] for prob,child in edges),Z)-U0)/A
            best=max(scores,key=lambda a:(scores[a],-a))
            dual_rows.append({'node':t['node'],'target':t['target'],'diagnostic_argmax':best,'scores':{str(a):str(v) for a,v in scores.items()},
                'target_disadvantage':str(max(scores.values())-scores[t['target']]),'not_an_actual159_forward':True})
        dual={'eta':'1','beta':str(beta),'kappa':str(kappa),'effective_hinge_multiplier':str(kappa/beta),
            'inclusive_call_price':str(cost),'effective_call_price':str(cost/beta),'original_raw_z':list(map(str,z)),
            'call_multiplier_repair_Q64_upper':str(repaired),'all_source_columns_checked':len(columns),'minimum_exact_dual_residual':str(min(residuals)),
            'source_LP_rerun':False,'new_DP':False,'proxy_rows':dual_rows,
            'terminal_formula':'U0=-beta*f-kappa*(f-eta)+; A=beta+kappa*(h_plus-h_minus)/2; rho=kappa*((h_minus+h_plus)/2-h_zero)',
            'continuation_formula':'q=(E[y_child]-U0)/A; complete Q=U0-call_price+A*q',
            'full_dynamic_price_controller_implemented':False,'why':'old53 features have no dynamic call-price input; saved dual potentials are diagnostics, not new159 weights'}
        result['dual_derivation']=save(root,'SOURCE_DUAL_PRICES.private.json',dual)
        candidates=[];intervals={};Q=2**48;zero=np.zeros((3,53),dtype='<f8');candidates.append(('eta1_zero',zero,0))
        for label,reserve in (('read_minimum',Z),('read_reserve',F(1,2**32))):
            value,certificate=scalar_read(rows,radius,reserve);intervals[label]=certificate
            if value is not None:
                delta=zero.copy();delta[1,48]=float(value);candidates.append((label,delta,int(reserve>0)))
        pair,pair_certificate=bias2(rows,F(1,2**32))
        if pair is not None:
            delta=zero.copy();delta[0,48],delta[1,48]=[float(F(round(value*Q),Q)) for value in pair];candidates.append(('wait_read_reserve',delta,1))
        result['bias_intervals']=save(root,'BIAS_INTERVALS.json',intervals);result['two_bias_certificate']=save(root,'TWO_BIAS_CERTIFICATE.json',pair_certificate)
        checks,valid=[],[]
        for order,(label,delta,robust) in enumerate(candidates):
            report,scores,raw=support.candidate_check(np,policy,codec,delta,rows,radius);report['label']=label;report['reserve_label']=robust
            report['parameters_file']=save(root,label+'.f64le',raw,binary=True);report['scores_file']=save(root,label+'_SCORES.private.json',scores);checks.append(report)
            if report['accepted']:valid.append((report['nonzero_coordinates'],-robust,F(report['squared_L2']),order,label,delta,report))
        result['candidates']=save(root,'CANDIDATE_CHECKS.json',checks)
        neighbors=[]
        if intervals['read_minimum']['selected_k'] is not None:
            k=int(intervals['read_minimum']['selected_k'])
            for change in (-1,1):
                delta=zero.copy();delta[1,48]=float(F(k+change,Q));report,_,_=support.candidate_check(np,policy,codec,delta,rows,radius)
                neighbors.append({'delta_k':change,'k':str(k+change),'accepted':report['accepted'],
                    'F64_action_mismatches':report['F64_action_mismatches'],'exact_inequality_violations':report['exact_inequality_violations']})
        result['minimum_bias_neighbor_checks']=save(root,'BIAS_GRID_NEIGHBORS.json',neighbors)
        old_control,_,_=support.candidate_check(np,policy,codec,zero,original_rows,radius)
        ablation={'old_eta_zero':{'accepted':old_control['accepted'],'mismatches':old_control['F64_action_mismatches']},
            'eta1_zero':{'accepted':checks[0]['accepted'],'mismatches':checks[0]['F64_action_mismatches']}}
        if valid:
            chosen=min(valid,key=lambda item:item[:5]);_,_,_,_,label,delta,report=chosen
            old_edit,_,_=support.candidate_check(np,policy,codec,delta,original_rows,radius)
            ablation['old_eta_selected_bias']={'accepted':old_edit['accepted'],'mismatches':old_edit['F64_action_mismatches']};ablation['eta1_selected_bias']={'accepted':True,'mismatches':[]}
            result['selected']={'label':label,'parameters':report['parameters'],'file':label+'.f64le','L2_display':report['L2_display'],
                'squared_L2':report['squared_L2'],'nonzero_coordinates':report['nonzero_coordinates'],
                'WAIT_bias':str(F(float(delta[0,48]))),'READ_bias':str(F(float(delta[1,48]))),
                'minimum_strict_margin':report['minimum_strict_margin'],'minimum_weak_margin':report['minimum_weak_margin']}
            result['source_two_law_PMF_identity_by_action_induction']=True;result['source_coin_result']=p['coin_result'];result['root_K32']=p['root_K32']
            result['quality_scope']='same source laws, features, all8 positive-support actions and independent originalK; no new charged action/fee or physical-cost coverage'
        result['ablation']=save(root,'ETA_BIAS_FACTORIAL_ABLATION.json',ablation);result['accepted_candidates']=len(valid);result['completed']=True
        result['status']='new_eta_control_and_bias_qualified' if valid else 'no_new_profile_candidate_qualified';result['counts']=dict(support.COUNTS)
    except Exception as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};result['status']='failed'
    finally:
        signal.alarm(0);result['CPU_seconds_before_final_serialization']=time.process_time()-cpu;result['wall_seconds_before_final_serialization']=time.monotonic()-wall
        result['max_RSS_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;save(root,'RESULT.json',result)
        summary={k:result.get(k) for k in ('completed','status','all_three_terminal_targets_pass','accepted_candidates','selected','counts','error','CPU_seconds_before_final_serialization','wall_seconds_before_final_serialization')}
        save(root,'SUMMARY.json',summary);print(json.dumps(summary,sort_keys=True),flush=True)
    if not result['completed']:raise SystemExit(1)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for field in ('protocol','reference','continuation','ndu','output'):parser.add_argument('--'+field,required=True)
    main(parser.parse_args())
