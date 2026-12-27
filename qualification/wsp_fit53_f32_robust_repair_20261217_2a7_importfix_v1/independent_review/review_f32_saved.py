"""Independent saved-data arithmetic audit; no solver, Actor or new world."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
from io import BytesIO
import gzip,hashlib,json,math,struct,time
import numpy as np

ROOT=Path('/tmp/hepta-fit53-f32-robust-repair-2a7-importfix-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/f32_storage_review')
READS={}
def raw(rel):
    b=(ROOT/rel).read_bytes();READS[rel]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)};return b
def j(rel):
    b=raw(rel);return json.loads(gzip.decompress(b) if rel.endswith('.gz') else b)
def z(rel):
    with np.load(BytesIO(raw(rel)),allow_pickle=False) as a:return {k:a[k].copy() for k in a.files}
def ff(x):return F.from_float(float(x))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def dec(x):return Decimal(x.numerator)/Decimal(x.denominator)
def head(d):return np.c_[d['network']['w2'],d['network']['b2']].ravel()
def tensor_file(rel):
    b=raw(rel);n=struct.unpack('<Q',b[:8])[0];hdr=json.loads(b[8:8+n]);start=8+n;offset=0;net={}
    assert set(hdr)=={'network.w1','network.b1','network.w2','network.b2'}
    for key,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]:
        r=hdr['network.'+key];count=math.prod(shape);assert r=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+count*4]}
        a=np.frombuffer(b,dtype='<f4',count=count,offset=start+offset).reshape(shape).astype(np.float64)
        assert np.isfinite(a).all();net[key]=a;offset+=count*4
    assert start+offset==len(b)
    return net

def main():
    began=time.perf_counter();OUT.mkdir(exist_ok=False);protocol=j('PROTOCOL_FROZEN.json')
    for manifest,prefix in [('SOURCE_MANIFEST.json',''),('INPUT_MANIFEST.json','')]:
        for r in j(manifest)['files']:
            b=raw(prefix+r['path']);assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
    for file,key in [('SOURCE_MANIFEST.json','source_manifest_sha256'),('INPUT_MANIFEST.json','input_manifest_sha256'),('NUMERIC_PROFILE_FROZEN.json','numeric_profile_sha256')]:
        assert hashlib.sha256(raw(file)).hexdigest()==protocol[key]
    p=z('output/PROBLEM_NUMERIC.npz');sol=z('output/SOLVER_OUTPUT.npz');coef=j('output/EXACT_COEFFICIENTS.json.gz')
    cont=j('output/CONTINUOUS_PRIMAL_DUAL_EXACT.json');rounded=j('output/ROUNDED_DEPLOYMENT_PRIMAL_EXACT.json');bound=j('output/ROUNDING_BOUND.json')
    frozen=j('output/CANDIDATE_FREEZE.json');model=j('output/CANDIDATE_MODEL.private.json.gz');continuous=j('output/CONTINUOUS_MODEL.private.json.gz')
    net=tensor_file('output/CANDIDATE_FROZEN.safetensors');parent_net=tensor_file('inputs/f32_artifacts/parent_f32.safetensors')
    assert READS['output/CANDIDATE_FROZEN.safetensors']['sha256']==frozen['sha256']
    for k in net:
        np.testing.assert_array_equal(net[k],model['network'][k]);np.testing.assert_array_equal(net[k],np.asarray(continuous['network'][k]).astype(np.float32).astype(np.float64))
    np.testing.assert_array_equal(head(continuous),sol['theta']);np.testing.assert_array_equal(head({'network':parent_net}),p['parent'])
    reference=j('inputs/models/reference_fp64.json.gz');np.testing.assert_array_equal(head(reference),p['reference'])
    assert all(model[k]==reference[k] for k in model if k!='network')
    theta=list(map(ff,sol['theta']));cast=list(map(ff,head(model)));ref=list(map(ff,p['reference']));par=list(map(ff,p['parent']))
    errors=[abs(a-b) for a,b in zip(theta,cast)];epsilon=F(1,2**22);solve_margin=F(1,2**14);deploy_margin=F(1,2**15)
    assert max(map(abs,theta))<8 and max(errors)<=epsilon
    assert max(errors)==F(bound['maximum_actual_head_cast_error_exact']) and 98*epsilon==F(bound['maximum_exact_score_difference_perturbation_bound'])
    assert solve_margin-98*epsilon==F(bound['ideal_score_margin_after_bound_exact'])>=deploy_margin
    H=z('output/F32_HIDDEN.private.npz');assert np.isfinite(H['hidden49']).all() and np.max(np.abs(H['hidden49']))<=1
    groups=[];cover=[];interval_checks=0;rho=F(coef['rho'])
    with localcontext() as ctx:
        ctx.prec=90
        for gi,c in enumerate(coef['centers']):
            h=list(map(ff,p['H'][gi]));iv={k:F(v) for k,v in c['interval'].items()};members=c['members'];cover.extend(members)
            np.testing.assert_array_equal(H['hidden49'][members],np.broadcast_to(p['H'][gi],(len(members),49)))
            assert iv['z0']==dot(h,ref[147:]) and list(map(F,c['reference_q']))==[dot(h,ref[a*49:(a+1)*49]) for a in range(3)]
            for label in ('t','g'):
                assert iv[label+'_mid']==(iv[label+'_lo']+iv[label+'_hi'])/2
            assert iv['eps0']==(iv['t_hi']-iv['t_lo'])/2 and iv['eps1']==(iv['g_hi']-iv['g_lo'])/2
            e=dec(iv['z0']).exp();t=(e-1)/(e+1);g=(1-t*t)/2
            assert dec(iv['t_lo'])<=t<=dec(iv['t_hi']) and dec(iv['g_lo'])<=g<=dec(iv['g_hi'])
            assert abs(iv['z0'])+rho<700;interval_checks+=1;groups.append((h,iv,c))
    assert sorted(cover)==list(range(13452))
    arms={}
    for label,x,margin,claim in [('continuous',theta,solve_margin,cont),('rounded',cast,deploy_margin,rounded)]:
        dt=[a-b for a,b in zip(x,ref)];dp=[a-b for a,b in zip(x,par)];norm=dot(dp,dp);values=[];states=[]
        for h,iv,c in groups:states.append((dot(h,dt[147:]),[dot(h,x[a*49:(a+1)*49]) for a in range(3)]))
        for row in coef['rows']:
            h,iv,c=groups[row['group_index']];d,q=states[row['group_index']];w,u=row['witness'],row['unsafe'];beta=[0,0,0,0,-1,1][w]-[0,0,0,0,-1,1][u]
            assert w==c['witness'] and u in set(c['legal'])-set(c['safe']) and F(row['margin'])==solve_margin and row['beta']==beta
            qa=lambda a:q[a-1] if a in (1,2,3) else F(0)
            values.append(qa(w)-qa(u)+beta*(iv['t_mid']+iv['g_mid']*d)-abs(beta)*(iv['eps0']+rho*iv['eps1']+d*d/10)-margin)
        nr=len(values)
        for d,q in states:values.extend([rho-d,rho+d])
        values.append(F(coef['head_radius_squared'])-norm)
        assert len(values)==36348 and min(values)>=0
        assert min(values[:nr])==F(claim['minimum_comparison_slack_exact']) and min(values[nr:-1])==F(claim['minimum_trust_slack_exact'])
        assert values[-1]==F(claim['radius_slack_exact']) and norm==F(claim['head_norm_squared_exact'])
        reference_norm=dot([a-b for a,b in zip(ref,par)],[a-b for a,b in zip(ref,par)])
        assert reference_norm/2==F(claim['reference_objective_exact']) and norm<=reference_norm
        arms[label]={'slacks':values,'states':states,'delta_parent':dp,'head_norm':math.sqrt(float(norm))}
    support=sorted([i for i,x in enumerate(sol['multipliers']) if x>0],key=lambda i:(-sol['multipliers'][i],i))[:512]
    residual=arms['continuous']['delta_parent'].copy();complement=F(0);nr=len(coef['rows'])
    for i in support:
        lam=ff(sol['multipliers'][i]);grad=[F(0)]*196
        if i<nr:
            row=coef['rows'][i];h,iv,c=groups[row['group_index']];d,_=arms['continuous']['states'][row['group_index']];beta=row['beta']
            for a,sign in [(row['witness'],1),(row['unsafe'],-1)]:
                if a in (1,2,3):
                    for k,v in enumerate(h):grad[49*(a-1)+k]+=sign*v
            grad[147:]=[(beta*iv['g_mid']-abs(beta)*d/5)*v for v in h]
        elif i<nr+2*len(groups):
            gi,sign=divmod(i-nr,2);grad[147:]=[(1 if sign else -1)*v for v in groups[gi][0]]
        else:grad=[-2*v for v in arms['continuous']['delta_parent']]
        residual=[a-lam*b for a,b in zip(residual,grad)];complement+=lam*arms['continuous']['slacks'][i]
    residual2=dot(residual,residual);gap=complement+residual2/2
    assert complement==F(cont['dual_complementarity_exact']) and residual2==F(cont['dual_residual_norm_squared_exact'])
    assert gap==F(cont['objective_gap_upper_exact']) and gap<=F(1,10**8)
    choices=j('inputs/REFERENCE_GROUP_CHOICES_PRIVATE.json');group_of=np.full(13452,-1,dtype=int)
    for gi,((h,iv,c),choice) in enumerate(zip(groups,choices)):
        for key in ('members','safe','witness'):assert c[key]==choice[key]
        group_of[c['members']]=gi
    assert np.all(group_of>=0)
    intersection=[set(c['legal']) for h,iv,c in groups];offset=0;roots_equal=positive=bellman=0;changed_actions=0;actual_min=None;rows=[]
    for item in j('inputs/DESIGN_ORDER.json')['inputs']:
        prefix=f"{item['phase']}_{item['index']:02d}";assert item['phase'] in ('old','train','validation')
        world=j('inputs/worlds/'+prefix+'.json.gz');pred=z('output/replay.private/'+prefix+'.npz')
        values=j('output/replay.private/'+prefix+'.values.json.gz');refpred=z('inputs/reference/'+prefix+'.npz')
        n=len(world['states']);mask=np.asarray(world['masks']);q=pred['q'];actions=pred['actions']
        np.testing.assert_array_equal(np.where(mask,q,-np.inf).argmax(1),actions);np.testing.assert_array_equal(mask,H['masks'][offset:offset+n])
        changed=int(np.sum(actions!=refpred['candidate_actions']));changed_actions+=changed;world_positive=[]
        for i in range(n):
            c=groups[group_of[offset+i]][2];w=c['witness']
            for u in set(c['legal'])-set(c['safe']):
                margin=ff(q[i,w])-ff(q[i,u]);actual_min=margin if actual_min is None else min(actual_min,margin)
        for lawname in ('independent','learned'):
            law=world['raw_laws'][lawname];cv=list(map(F,values[lawname]['candidate']));rv=list(map(F,values[lawname]['reference']))
            assert all(a>=b for a,b in zip(cv,rv));assert cv[world['root']]==rv[world['root']];roots_equal+=1
            gain=sum(a>b for a,b in zip(cv,rv));positive+=gain;world_positive.append(gain)
            for i in range(n):
                qa={}
                for a in np.flatnonzero(mask[i]).tolist():
                    if a in (0,4,5):qa[a]=ff(law['terminal_rewards'][i][a])
                    else:
                        edges=law['edges'][i][a-1];mass=sum((ff(e[0]) for e in edges),F(0));assert mass>0
                        assert all(pr>=0 and fee>=0 and i<ch<n and world['states'][ch]['tick']==world['states'][i]['tick']+1 for pr,ch,fee in edges)
                        qa[a]=sum((ff(pr)/mass*(rv[ch]-ff(fee)) for pr,ch,fee in edges),F(0))
                assert qa[int(refpred['candidate_actions'][i])]==rv[i];bellman+=1
                a=int(actions[i]);assert a in qa and qa[a]>=rv[i]
                if a in (0,4,5):got=qa[a]
                else:
                    edges=law['edges'][i][a-1];mass=sum((ff(e[0]) for e in edges),F(0));got=sum((ff(pr)/mass*(cv[ch]-ff(fee)) for pr,ch,fee in edges),F(0))
                assert got==cv[i];bellman+=1;intersection[group_of[offset+i]]&={a for a,v in qa.items() if v>=rv[i]}
        rows.append({'world':prefix,'states':n,'changed_actions':changed,'positive_state_counts':world_positive});offset+=n
    assert offset==13452 and roots_equal==66 and actual_min>=deploy_margin
    assert all(s==set(c['safe']) for s,(h,iv,c) in zip(intersection,groups))
    result=j('output/RESULT.json');assert actual_min==F(result['actual_minimum_witness_unsafe_score_margin_exact'])
    report={'status':'independent_checks_passed','source_protocol_sha256':hashlib.sha256(raw('PROTOCOL_FROZEN.json')).hexdigest(),
        'safetensors_sha256':frozen['sha256'],'F32_storage_words':4324,'head_cast_error_exact':str(max(errors)),
        'continuous_constraints_verified':36348,'rounded_constraints_verified':36348,'continuous_dual_gap_exact':str(gap),'continuous_dual_gap_float':float(gap),
        'positive_dual_support':len(support),'continuous_head_norm':arms['continuous']['head_norm'],'rounded_head_norm':arms['rounded']['head_norm'],
        'score_perturbation_bound_exact':str(98*epsilon),'ideal_margin_lower_bound_exact':str(solve_margin-98*epsilon),
        'required_margin_exact':str(deploy_margin),'saved_Actor_min_margin_exact':str(actual_min),'saved_Actor_min_margin_float':float(actual_min),
        'exact_Bellman_substitutions':bellman,'root_equal_pairs':roots_equal,'strict_state_law_gains':positive,'changed_actions':changed_actions,
        'interval_decimal90_cross_checks':interval_checks,'interval_numeric_crosscheck_is_not_formal_proof':True,'worlds':rows,
        'new_Actor_calls':0,'new_solver_calls':0,'new_worlds':0,'new_randomness':0,'elapsed_seconds':time.perf_counter()-began,
        'scope':'F32 storage read by original F64 Actor; retained design33 only. No native F32 arithmetic, discrete lattice global optimum, fresh generalization or production claim.'}
    for name,obj in [('REVIEW.json',report),('READ_LEDGER.json',READS)]:
        with (OUT/name).open('x') as f:json.dump(obj,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k!='worlds'},indent=2),flush=True)

if __name__=='__main__':main()
