"""Independent exact objective certificate plus fixed48 root sublevel margins.
No optimizer, candidate emission, production RN/neural forward, or value DP.
Exact surrogate affine/gradient work and Boolean reachability are counted.
"""
import time
ENTRY=time.monotonic()
import argparse
import copy
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import struct
import sys
import zipfile

LABELS=tuple(d+'_'+f'{i:03}' for d in ('IID','OOD') for i in range(8))
TRAIN=tuple(d+'_'+f'{i:03}' for d in ('IID','OOD') for i in range(6))
NS=(803,510,399,334,557,819,801,503,508,409,381,684,394,422,239,925)
TEACHERS=('FULL_RAW','FIXED_B_RAW','FIXED_B_CALIBRATED')
ARMS=tuple(t+'__DIRECT_KKT' for t in TEACHERS)
TERMINAL=(0,4,5)
KEEP='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
SOURCE49='52465ef1e28abd1ce5f316586fb2cf1b186223eb39e79e1c62f4893a6ffb971c'
LAMBDA=F(1,64)

def need(ok,message):
    if not ok:raise RuntimeError(message)

def rawpin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pin(p):return {'path':str(p),**rawpin(Path(p).read_bytes())}
def read(s):
    need(type(s) is dict and set(s)=={'path','bytes','sha256'},'full file specification')
    b=Path(s['path']).read_bytes();need(rawpin(b)=={k:s[k] for k in ('bytes','sha256')},'full input bytes '+s['path']);return b

def canonical(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,x,compressed=False):
    b=canonical(x)
    if compressed:b=gzip.compress(b,compresslevel=6,mtime=0)
    with p.open('xb') as f:f.write(b)
    return pin(p)

def pack(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def unpack(x):
    need(type(x) is dict and set(x)=={'numerator_hex','denominator_hex'} and
         all(type(v) is str and len(v)<=8192 for v in x.values()),'bounded exact rational record')
    n,d=int(x['numerator_hex'],16),int(x['denominator_hex'],16);need(d>0,'positive denominator')
    y=F(n,d);need(pack(y)==x,'canonical rational');return y

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def unword(v):
    need(type(v) is str and len(v)==16 and format(int(v,16),'016x')==v,'stored word text')
    x=struct.unpack('<d',struct.pack('<Q',int(v,16)))[0]
    need(math.isfinite(x),'finite stored word');return x

def typed(x):
    if type(x) is float:
        need(math.isfinite(x),'finite typed model number');return ['f64',format(word(x),'016x')]
    if type(x) is list:return ['list',[typed(v) for v in x]]
    if type(x) is dict:return ['dict',[[k,typed(x[k])] for k in sorted(x)]]
    need(x is None or type(x) in (str,int,bool),'closed complete model typed tree');return [type(x).__name__,x]

def protected(model):
    x=copy.deepcopy(model)
    for j in range(3):x['network']['w2'][j]=None;x['network']['b2'][j]=None
    return canonical(typed(x))

def heads(model):
    n=model['network'];need(len(n['w2'])==len(n['b2'])==4 and all(len(v)==48 for v in n['w2']),'full four heads')
    q=[list(n['w2'][j])+[n['b2'][j]] for j in range(4)]
    need(all(type(v) is float and math.isfinite(v) for row in q for v in row),'finite F64 model heads');return q

def grid(values):
    pairs=[v.as_integer_ratio() for v in values]
    e=max((d.bit_length()-1 for n,d in pairs),default=0)
    need(all(d==1<<(d.bit_length()-1) for n,d in pairs),'all input words dyadic')
    return e,[n<<(e-(d.bit_length()-1)) for n,d in pairs]

def first(scores,mask):
    need(len(scores)==len(mask)==6 and any(mask) and all(type(x) is float and math.isfinite(x) for x in scores),'finite legal scores')
    return min((a for a in range(6) if mask[a]),key=lambda a:(-scores[a],a))

def costs():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return {'whole_child_CPU_seconds':r.ru_utime+r.ru_stime,'child_entry_wall_seconds':time.monotonic()-ENTRY,'maxrss_KiB':r.ru_maxrss}

def load(p,work,check):
    fb=p['fit_binding'];fpraw=read(fb['protocol']);fp=json.loads(fpraw);fit=json.loads(read(fb['result']));fc=json.loads(read(fb['complete_cost']));fo=json.loads(read(fb['external_owner']))
    need(fit['status']==fc['status']=='COMPLETE_FIXED_SIX_ARMS_MECHANICAL_RECOVERY' and
         fo['status']=='COMPLETE_MECHANICAL_RECOVERY_WITHIN_BUDGET' and fo['accepted_complete'] is True,'complete actual six endpoints')
    need(fit['protocol_sha256']==fc['protocol_sha256']==fo['protocol_sha256']==rawpin(fpraw)['sha256'] and
         fc['result']==fo['result']==fb['result'] and fo['complete_cost']==fb['complete_cost'] and fit['work']==fc['work'],'complete fit receipt binding')
    vb=p['validation_binding'];vpraw=read(vb['protocol']);vp=json.loads(vpraw);vr=json.loads(read(vb['result']));vc=json.loads(read(vb['complete_cost']));vo=json.loads(read(vb['external_owner']))
    # The four-entry validation binding itself is closed; its internal fit
    # provenance must be exactly the newly reconstructed fit parent above.
    need(vr['status']==vc['status']=='COMPLETE_FIXED_SIX_ARM_SEEN16_VALIDATION' and vo['accepted_complete'] is True and
         vo['status']=='COMPLETE_WITHIN_BUDGET' and vr['fit_binding']==vp['fit_binding']==fb,'complete fixed validation parent')
    need(vr['protocol_sha256']==vc['protocol_sha256']==vo['protocol_sha256']==rawpin(vpraw)['sha256'] and
         vc['result']==vo['result']==vb['result'] and vo['complete_cost']==vb['complete_cost'] and vr['work']==vc['work'],'complete validation identity')
    need(all(v is True for v in fo['checks'].values()) and all(v is True for v in vo['checks'].values()),'actual accepted parent gates')
    need(fp['original_sources']['common']['sha256']==p['original_exact_helper']['sha256'] and fit['helper']==fp['original_sources']['common'],
         'bound original exact objective implementation')
    read(p['original_exact_helper']);forward=read(p['source49_forward']);need(rawpin(forward)['sha256']==SOURCE49,'actual source49 profile')
    export=json.loads(read(p['original_manifest']));specs={x['member']:x for x in export['files']}
    with zipfile.ZipFile(io.BytesIO(read(p['models_archive']))) as z:original_raw=z.read('ORIGINAL_KEEP.MODEL.json')
    need(rawpin(original_raw)==p['original_model'] and rawpin(original_raw)['sha256']==KEEP,'original complete cce6')
    original=json.loads(original_raw);q0=heads(original)[:3];q0f=[F(v) for row in q0 for v in row];R2=sum((v*v for v in q0f),F())/4
    need(0<R2<1 and 4*R2<4,'original positive unit-bounded ball and ||q0||<2')
    protected0=protected(original);work['complete_model_admissions']+=1
    manifest=json.loads(read(p['data_manifest']))
    need(p['data_manifest']==fit['artifacts']['DATA_MANIFEST'] and manifest['original_model']==p['original_model'] and
         unpack(manifest['original_radius_squared'])==R2 and unpack(manifest['lambda'])==LAMBDA and
         tuple(manifest['train_worlds'])==TRAIN,'fixed original data/target/weight/radius definition')
    worlds=[]
    for wi,(label,n) in enumerate(zip(LABELS,NS)):
        check();s=p['world_archives'][wi];member=f'original/{wi+9:02}_{label}.zip'
        need({k:s[k] for k in ('bytes','sha256')}=={k:specs[member][k] for k in ('bytes','sha256')},'exact original graph archive')
        with zipfile.ZipFile(io.BytesIO(read(s))) as z:
            need(len(set(z.namelist()))==len(z.namelist()),'unique zip members');parts={name:z.read(name) for name in z.namelist()}
        members=json.loads(parts['MEMBER_SHA256.json']);need(set(parts)==set(members)|{'MEMBER_SHA256.json'},'all original members')
        for name,spec in members.items():
            need(rawpin(parts[name])=={k:spec[k] for k in ('bytes','sha256')},'member bytes');work['original_archive_member_hashes']+=1
        graph=json.loads(parts['GRAPH.json']);binding=json.loads(parts['BINDINGS.json'])
        need(binding['label']==label and binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256']==KEEP,'original graph model')
        need(len(graph['states'])==n and sorted(graph['order'])==list(range(n)) and all(type(x) is int for x in graph['order']),'full DAG order')
        root=graph['initial'];need(type(root) is int and 0<=root<n,'root')
        mask=graph['masks'];need(len(mask)==n and all(len(x)==6 and all(type(v) is bool for v in x) and all(x[a] for a in TERMINAL) for x in mask),'full original masks')
        pos={x:i for i,x in enumerate(graph['order'])};edges=[];need(len(graph['edges'])==n,'complete edges')
        for state,rows in enumerate(graph['edges']):
            need(len(rows)==3,'continuation rows');rr=[]
            for j,row in enumerate(rows):
                ee=[]
                for prob,target,fee in row:
                    need(type(prob) in (int,float) and math.isfinite(prob) and prob>=0 and
                         type(fee) in (int,float) and math.isfinite(fee) and fee>=0 and
                         type(target) is int and 0<=target<n and pos[target]>pos[state],'finite nonnegative forward original edge')
                    ee.append((F(prob),target,F(fee)))
                need(bool(ee)==mask[state][j+1],'legal exactly nonempty continuation');rr.append(ee)
            edges.append(rr)
        need(len(parts['ORIGINAL_H.f64le'])==n*49*8 and len(parts['ORIGINAL_KEEP_scores.f64le'])==n*6*8,'complete fixed H/terminal score words')
        hflat=struct.unpack('<'+'d'*(n*49),parts['ORIGINAL_H.f64le'])
        need(all(math.isfinite(v) and abs(v)<=1 for v in hflat) and all(word(hflat[49*i+48])==0x3ff0000000000000 for i in range(n)),
             'full source49 input domain and exact positive-one bias')
        eh,hn=grid(hflat);H=[hn[49*i:49*(i+1)] for i in range(n)];scores=list(struct.iter_unpack('<6d',parts['ORIGINAL_KEEP_scores.f64le']))
        need(all(math.isfinite(v) for row in scores for v in row),'finite fixed terminal scores')
        target_spec=p['target_files'][label];need(manifest['target_files'][label]==target_spec,'fixed target file')
        targets=json.loads(gzip.decompress(read(target_spec)))
        target_members={name:rawpin(parts[name]) for name in ('GRAPH.json','ORIGINAL_H.f64le',
            'ORIGINAL_KEEP_scores.f64le','ORIGINAL_KEEP_actions.i64le')}
        need(targets['world']==label and targets['original_archive']==s and targets['members']==target_members and
             len(targets['all_states'])==n and [x['state'] for x in targets['all_states']]==list(range(n)),'full fixed target source binding')
        yy={t:[] for t in TEACHERS}
        for state,row in enumerate(targets['all_states']):
            for teacher in TEACHERS:
                v=row['targets'][teacher];need(len(v['stored_words'])==len(v['exact'])==3,'full fixed teacher heads')
                y=[unword(x) for x in v['stored_words']]
                for j,value in enumerate(y):
                    need((v['exact'][j] is not None)==mask[state][j+1] and (mask[state][j+1] or word(value)==0),'same legal target mask')
                yy[teacher].append(y)
        worlds.append({'world':label,'n':n,'root':root,'order':graph['order'],'edges':edges,'mask':mask,'H':H,'eH':eh,
                       'scores':scores,'targets':yy,'archive':s,'members':members,'error_cache':{}})
        work['H_domain_rows_checked']+=n
    direct=[]
    for teacher,aid in zip(TEACHERS,ARMS):
        f=next(x for x in fit['arms'] if x['arm']==aid);v=next(x for x in vr['arms'] if x['arm']==aid)
        need(f['model']==v['model']==p['models'][aid] and f['solver']=='DIRECT_KKT' and f['teacher']==teacher,'fixed direct endpoint')
        model=json.loads(read(f['model']));need(protected(model)==protected0,'all non-Q typed words including B unchanged')
        q=heads(model)[:3];delta=[F(a)-b for a,b in zip([v for row in q for v in row],q0f)];d2=sum((d*d for d in delta),F())
        need(d2<=R2,'actual stored parameter delta is in original ball')
        cert=json.loads(gzip.decompress(read(p['certificates'][aid])))
        need(f['exact_certificate']==p['certificates'][aid] and cert['model']==f['model'] and cert['data_manifest']==p['data_manifest'] and
             cert['original_model']==p['original_model'] and cert['helper']==p['original_exact_helper'] and cert['teacher']==teacher and
             cert['algorithm']=='DIRECT_KKT' and cert['protocol_sha256']==rawpin(fpraw)['sha256'],'fixed certificate/model/objective provenance')
        direct.append({'arm':aid,'teacher':teacher,'q':q,'delta':delta,'d2':d2,'certificate':cert,'fit_arm':f,'validation_arm':v})
        work['complete_model_admissions']+=1
    return worlds,direct,q0,q0f,R2,vr

def exact_certificate(worlds,arm,R2,work,check):
    q=[x for row in arm['q'] for x in row];eq,qn=grid(q);grad=[F() for _ in range(147)];loss=F();groups=[]
    for w in worlds:
        if w['world'] not in TRAIN:continue
        check();n,eh=w['n'],w['eH'];ey,yn=grid([x for row in w['targets'][arm['teacher']] for x in row]);ee=max(eh+eq,ey)
        residual_sum=0;gn=[0]*147;terms=0;den=72*n
        for s in range(n):
            if s%64==0:check()
            legal=[j for j in range(3) if w['mask'][s][j+1]];k=len(legal)
            if not k:continue
            need(k in (1,2,3) and 6%k==0,'exact non-dyadic weight denominator');factor=6//k;h=w['H'][s]
            for j in legal:
                prediction=sum(h[c]*qn[49*j+c] for c in range(49))
                residual=(prediction<<(ee-eh-eq))-(yn[3*s+j]<<(ee-ey))
                residual_sum+=factor*residual*residual
                for c in range(49):gn[49*j+c]+=factor*residual*h[c]
                terms+=1;work['surrogate_affine_rows']+=1;work['surrogate_affine_scalar_products']+=49;work['exact_gradient_integer_products']+=49
        loss+=F(residual_sum,2*den*(1<<(2*ee)))
        for i,x in enumerate(gn):grad[i]+=F(x,den*(1<<(ee+eh)))
        groups.append({'world':w['world'],'states':n,'terms':terms,'H_exponent':eh,'q_exponent':eq,'target_exponent':ey,'residual_exponent':ee,
                       'weight_denominator':den,'weighted_residual_square_integer_hex':format(residual_sum,'x'),
                       'gradient_integer_hex':[format(v,'x') for v in gn]})
    d=arm['delta'];d2=arm['d2'];regularizer=LAMBDA*d2/2;J=loss+regularizer
    grad=[g+LAMBDA*x for g,x in zip(grad,d)];c=arm['certificate'];mu=F(unword(c['mu_word']))
    need(mu>=0 and mu==unpack(c['mu']) and LAMBDA+mu>0,'exact nonnegative stored multiplier')
    residual=[g+mu*x for g,x in zip(grad,d)];r2=sum((v*v for v in residual),F())
    B=mu*(R2-d2)/2+r2/(2*(LAMBDA+mu));D=J-B;need(B>=0,'valid original ball gap upper bound')
    expected={'objective_J':J,'data_half_MSE':loss,'regularizer':regularizer,'delta_squared':d2,'original_radius_squared':R2,
              'lambda':LAMBDA,'mu':mu,'residual_squared':r2,'global_objective_gap_upper':B,'dual_lower_bound':D}
    for name,value in expected.items():need(unpack(c[name])==value,'independently reconstructed certificate '+name)
    need([unpack(x) for x in c['exact_gradient']]==grad and [unpack(x) for x in c['exact_lagrangian_residual']]==residual,
         'every independent exact gradient and Lagrangian residual coordinate')
    need(arm['fit_arm']['objective_J']==pack(J) and arm['fit_arm']['global_objective_gap_upper']==pack(B) and
         c['stored_point_in_original_ball'] is True and c['weights_are_exact_one_over_worldcount_nworld_kstate'] is True,
         'final stored point and exact-weight certificate')
    rho2=8*B/LAMBDA;arm['rho2']=rho2;work['independent_objective_certificates']+=1
    return {'arm':arm['arm'],'teacher':arm['teacher'],'model':arm['fit_arm']['model'],'original_certificate':arm['fit_arm']['exact_certificate'],
            **{k:pack(v) for k,v in expected.items()},'gradient':[pack(x) for x in grad],'lagrangian_residual':[pack(x) for x in residual],
            'integer_groups':groups,'rho_squared':pack(rho2),'all_J_nonincreasing_points_within_rho_of_stored_direct':True,
            'same_stored_J_definition_only':True}

def margin_world(w,arm,wr,vr,q0n,eq0,gamma,underflow,work,check):
    aid,label,n=arm['arm'],w['world'],w['n'];prefix=aid+'_'+label;specs=vr['artifacts']
    araw,qraw=read(specs[prefix+'_ACTIONS']),read(specs[prefix+'_Q'])
    need(len(araw)==8*n and len(qraw)==24*n,'complete stored candidate action/score words')
    actions=[x[0] for x in struct.iter_unpack('<q',araw)];qrows=list(struct.iter_unpack('<3d',qraw))
    need(all(type(a) is int and 0<=a<6 and w['mask'][s][a] for s,a in enumerate(actions)) and
         all(math.isfinite(x) for row in qrows for x in row),'finite full legal stored outputs')
    values=json.loads(gzip.decompress(read(specs[prefix+'_VALUES'])))
    need(values['world']==label and values['arm']==aid and values['model']==arm['fit_arm']['model'] and
         values['archive']==w['archive'] and values['Q_words']==specs[prefix+'_Q'] and values['actions']==actions and
         len(values['values'])==len(values['gross'])==len(values['fees'])==len(values['deltas_from_KEEP'])==n,'stored value provenance')
    root=w['root'];rootv=unpack(values['values'][root]);rootg=unpack(values['gross'][root]);rootc=unpack(values['fees'][root]);gain=unpack(wr['root_gain'])
    need(rootg-rootc==rootv and pack(rootv)==wr['root_value'] and unpack(values['deltas_from_KEEP'][root])==gain and
         rootv-unpack(wr['KEEP_root_value'])==gain,'existing exact root value and gain; no new DP')
    reachable={root}
    for s in w['order']:
        if s in reachable and actions[s] not in TERMINAL:
            for prob,t,fee in w['edges'][s][actions[s]-1]:
                if prob>0:reachable.add(t)
                work['boolean_reachability_edges_examined']+=1
        work['boolean_reachability_state_visits']+=1
    work['boolean_reachability_passes']+=1
    states=[];failures=[];fixed=variable=0
    for s in sorted(reachable):
        check();a=actions[s];scores=list(w['scores'][s]);scores[1:4]=qrows[s]
        need(first(scores,w['mask'][s])==a,'stored point actual RN winner/tie')
        if s not in w['error_cache']:
            h=w['H'][s];eh=w['eH'];h2=F(sum(x*x for x in h),1<<(2*eh));E=[]
            for j in range(3):
                numerator=sum(abs(h[c])*(abs(q0n[49*j+c])+(1<<eq0)) for c in range(49))
                E.append(gamma*F(numerator,1<<(eh+eq0))+underflow)
            need(0<h2<=49,'original H row domain');w['error_cache'][s]=(h2,E)
            work['unique_H_error_envelopes']+=1
        h2,E=w['error_cache'][s];rows=[]
        for b in range(6):
            if b==a or not w['mask'][s][b]:continue
            m=F(scores[a])-F(scores[b]);need(m>=0 and (m>0 or a<b),'stored first-index winner')
            if a in TERMINAL and b in TERMINAL:
                row={'competitor':b,'type':'FIXED_TERMINAL_COMPARISON','actual_margin':pack(m),'pass':True};fixed+=1
            else:
                ea=F() if a in TERMINAL else E[a-1];eb=F() if b in TERMINAL else E[b-1]
                t=m-2*(ea+eb);norm2=(2 if a not in TERMINAL and b not in TERMINAL else 1)*h2
                rhs=norm2*arm['rho2'];ok=t>0 and t*t>rhs
                row={'competitor':b,'type':'VARIABLE_Q_COMPARISON','actual_margin':pack(m),'two_endpoint_rounding_bound':pack(2*(ea+eb)),
                     'positive_residual_margin':pack(t),'comparison_coefficient_norm_squared':pack(norm2),
                     'squared_residual_margin':pack(t*t),'squared_geometric_bound':pack(rhs),'pass':ok}
                variable+=1
                if not ok:failures.append({'state':s,'chosen':a,'competitor':b})
            rows.append(row);work['legal_comparisons']+=1
        states.append({'state':s,'chosen_action':a,'mask':w['mask'][s],'H_squared_norm':pack(h2),
                       'per_Q_uniform_gamma98_error':[pack(x) for x in E],
                       'stored_score_words':[format(word(x),'016x') for x in scores],'comparisons':rows})
        work['root_closure_states']+=1
    work['fixed_terminal_comparisons']+=fixed;work['variable_Q_comparisons']+=variable;work['unpassed_Q_comparisons']+=len(failures)
    certified=not failures;work['worlds_checked']+=1;work['certified_worlds']+=int(certified)
    summary={'world':label,'arm':aid,'root':root,'states':n,'model':arm['fit_arm']['model'],'original_archive':w['archive'],
             'source_Q':specs[prefix+'_Q'],'source_actions':specs[prefix+'_ACTIONS'],'source_values':specs[prefix+'_VALUES'],
             'root_value':pack(rootv),'root_gain_from_KEEP':pack(gain),'root_gain_sign':'POSITIVE' if gain>0 else 'NEGATIVE' if gain<0 else 'ZERO',
             'rho_squared':pack(arm['rho2']),'root_closure_size':len(reachable),'fixed_terminal_comparisons':fixed,'variable_Q_comparisons':variable,
             'unpassed_comparisons':failures,'certified_root_value_constant_on_same_J_nonincreasing_sublevel':certified,
             'certified_negative_root_cannot_be_repaired_by_same_J_nonincrease':certified and gain<0,
             'status':'CERTIFIED_FIXED_ROOT_VALUE' if certified else 'INCONCLUSIVE_MARGIN',
             'larger_ball_or_changed_objective_claim':False,'all_root_signs_included':True}
    return summary,states

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    raw=Path(args.protocol).read_bytes();p=json.loads(raw)
    need(sys.flags.optimize==0 and p['review_status']=='APPROVED_FIXED_METHOD' and p['phase']=='VERIFY_FIXED48_OBJECTIVE_SUBLEVEL','approved fixed profile')
    need(pin(__file__)==p['sources']['program'],'whole executed verifier source')
    need(p['budgets']=={'child_CPU_hard':18,'child_CPU_soft':17,'child_internal_CPU_seconds':16,'child_internal_wall_seconds':23,
          'child_wait_wall_seconds':24,'cleanup_wall_seconds':5,'complete_CPU_seconds':20,'complete_wall_seconds':30},'fixed single execution budget')
    def check():
        c=costs();need(c['whole_child_CPU_seconds']<=16 and c['child_entry_wall_seconds']<=23,'complete internal finite arithmetic budget')
    out=Path(args.output);out.mkdir(exist_ok=False)
    work={k:0 for k in ('original_archive_member_hashes','H_domain_rows_checked','complete_model_admissions','surrogate_affine_rows',
       'surrogate_affine_scalar_products','exact_gradient_integer_products','independent_objective_certificates','boolean_reachability_passes',
       'boolean_reachability_state_visits','boolean_reachability_edges_examined','unique_H_error_envelopes','root_closure_states',
       'legal_comparisons','fixed_terminal_comparisons','variable_Q_comparisons','unpassed_Q_comparisons','worlds_checked','certified_worlds',
       'new_production_neural_forward','new_RN_rows','new_policy_value_DP','new_optimizer_steps','new_candidate_models','new_worlds','entropy_draws')}
    artifacts={};arms=[];phase='INPUT';status='FAILED_OR_INCOMPLETE';error=None
    try:
        worlds,direct,q0,q0f,R2,vr=load(p,work,check);eq0,q0n=grid([v for row in q0 for v in row])
        u=F(1,1<<53);eta=F(1,1<<1074);need(98*u<1,'positive gamma98 denominator')
        gamma=98*u/(1-98*u);underflow=98*eta/(1-98*u)
        need(147/(1-98*u)+underflow<148,'all original-ball source49 partial sums finite')
        artifacts['CLAIM']=write(out/'CLAIM.json',{'source':p['sources']['program'],'protocol_sha256':rawpin(raw)['sha256'],
            'fit_binding':p['fit_binding'],'validation_binding':p['validation_binding'],'direct_arms':list(ARMS),'all_worlds':list(LABELS),
            'same_J_sublevel_only':True,'new_parameters_emitted':False})
        artifacts['SOURCE49_ADMISSION']=write(out/'SOURCE49_ADMISSION.json',{'source49':p['source49_forward'],
            'separate_multiply_operations':49,'lane_additions':40,'tree_additions':7,'bias_additions':1,'final_zero_additions':1,
            'total_RN_operations':98,'actual_max_dependency_depth':11,'bound_used':'FIXED_GAMMA98_NO_ADAPTIVE_TIGHTENING',
            'u':pack(u),'eta':pack(eta),'gamma98':pack(gamma),'underflow_bound':pack(underflow),
            'uniform_intermediate_bound':pack(147/(1-98*u)+underflow),'uniform_intermediate_bound_less_than_148':True})
        artifacts['INPUT_DOMAIN']=write(out/'INPUT_DOMAIN.json',{'original_model':p['original_model'],'original_radius_squared':pack(R2),
            'original_Q_norm_squared':pack(4*R2),'original_Q_norm_less_than_2':True,'original_radius_less_than_1':True,
            'fixed_H_rows':8688,'all_H_absolute_values_at_most_1':True,'all_bias_words_exact_positive_one':True,
            'all_complete_candidate_B_and_non_Q_typed_trees_unchanged':True})
        for arm in direct:
            check();aid=arm['arm'];phase='EXACT_CERTIFICATE_'+aid;d=out/aid;d.mkdir(exist_ok=False)
            cert=exact_certificate(worlds,arm,R2,work,check);artifacts[aid+'_CERTIFICATE']=write(d/'REBUILT_CERTIFICATE_PRIVATE.json.gz',cert,True)
            rows=[];phase='FIXED_MARGINS_'+aid
            need(tuple(w['world'] for w in arm['validation_arm']['worlds'])==LABELS,'all16 existing root reports')
            for w,wr in zip(worlds,arm['validation_arm']['worlds']):
                check();summary,states=margin_world(w,arm,wr,vr,q0n,eq0,gamma,underflow,work,check)
                private=write(d/(w['world']+'.MARGINS_PRIVATE.json.gz'),{'summary':summary,'all_root_closure_states':states},True)
                artifacts[aid+'_'+w['world']+'_MARGINS']=private;summary['full_margin_evidence']=private
                artifacts[aid+'_'+w['world']+'_RESULT']=write(d/(w['world']+'.RESULT.json'),summary);rows.append(summary)
            record={'arm':aid,'teacher':arm['teacher'],'model':arm['fit_arm']['model'],'rebuilt_certificate':artifacts[aid+'_CERTIFICATE'],
                    'worlds':rows,'all48_signs_preserved_no_selection':True}
            artifacts[aid+'_RESULT']=write(d/'ARM_RESULT.json',record);arms.append(record)
        check();need(len(arms)==3 and len(artifacts)==105 and work['worlds_checked']==48 and
             work['original_archive_member_hashes']==544 and work['H_domain_rows_checked']==8688 and
             work['complete_model_admissions']==4 and work['independent_objective_certificates']==3 and
             work['surrogate_affine_rows']==13248 and work['surrogate_affine_scalar_products']==work['exact_gradient_integer_products']==649152 and
             work['boolean_reachability_passes']==48 and work['boolean_reachability_state_visits']==26064,
             'complete fixed independent certificate and all48 root margin accounting')
        need(work['legal_comparisons']==work['fixed_terminal_comparisons']+work['variable_Q_comparisons'],'all legal opponents retained')
        status='COMPLETE_FIXED48_SUBLEVEL_MARGIN_CLASSIFICATION'
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'phase':phase,'retry':False}
    result={'schema':'hepta-fixed48-objective-sublevel-margin-v1','status':status,'error':error,'source':p['sources']['program'],
       'protocol_sha256':rawpin(raw)['sha256'],'fit_binding':p['fit_binding'],'validation_binding':p['validation_binding'],'work':work,
       'arms':arms,'artifacts':artifacts,'cost_before_result_write':costs(),'all_previously_seen_worlds':True,
       'no_candidate_or_objective_selection':True,'scope':'Independent exact same-J certificate plus conservative gamma98 root-policy gates. Passing roots have fixed value for every original-ball stored-Q point with same J no greater than direct. Failed margins are inconclusive, not counterexamples. No claim for changed objective/radius/trunk/B or new worlds.'}
    spec=write(out/'RESULT.json',result)
    write(out/'COMPLETE_COST.json',{'status':status,'source':p['sources']['program'],'protocol_sha256':rawpin(raw)['sha256'],'result':spec,
         'work':work,**costs(),'scope':'Whole child through result; external owner includes complete hashing/archive/retention.'})
    print(json.dumps({'status':status,'result':spec,'error':error,'work':work}),flush=True)
    if status!='COMPLETE_FIXED48_SUBLEVEL_MARGIN_CLASSIFICATION':raise SystemExit(2)

if __name__=='__main__':main()
