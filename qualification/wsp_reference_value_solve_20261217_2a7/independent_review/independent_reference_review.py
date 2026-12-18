"""Read-only independent arithmetic audit; no imported project execution code."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
from io import BytesIO
import gzip,hashlib,json,math,time
import numpy as np

ROOT=Path('/tmp/hepta-reference-value-solve-2a7-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/reference_review')
OUT.mkdir(exist_ok=True)
READS={}
def raw(rel):
    p=ROOT/rel;b=p.read_bytes();READS[rel]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)};return b
def j(rel):
    b=raw(rel);return json.loads(gzip.decompress(b) if rel.endswith('.gz') else b)
def z(rel):
    with np.load(BytesIO(raw(rel)),allow_pickle=False) as a:return {k:a[k].copy() for k in a.files}
def ff(x):return F.from_float(float(x))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def dec(f):return Decimal(f.numerator)/Decimal(f.denominator)
def head(d):return np.c_[d['network']['w2'],d['network']['b2']].ravel()

def main():
    began=time.perf_counter();protocol=j('PROTOCOL_FROZEN.json')
    for manifest,base in [('SOURCE_MANIFEST.json',''),('INPUT_MANIFEST.json','inputs/')]:
        for row in j(manifest)['files']:
            rel=base+row['path'];b=raw(rel)
            assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256'],rel
    for path,key in [('SOURCE_MANIFEST.json','source_manifest_sha256'),('INPUT_MANIFEST.json','input_manifest_sha256'),('NUMERIC_PROFILE_FROZEN.json','numeric_profile_sha256')]:
        assert hashlib.sha256(raw(path)).hexdigest()==protocol[key]
    assert protocol['test_worlds_read']==0 and protocol['design_worlds']==33
    p=z('output/PROBLEM_NUMERIC.npz');solution=z('output/SOLVER_OUTPUT.npz')
    coef=j('output/EXACT_COEFFICIENTS.json.gz');claim=j('output/PRIMAL_DUAL_EXACT.json')
    result=j('output/RESULT.json');frozen=j('output/CANDIDATE_FREEZE.json')
    model=j('output/CANDIDATE_FROZEN_PRIVATE.json.gz')
    assert READS['output/CANDIDATE_FROZEN_PRIVATE.json.gz']['sha256']==frozen['sha256']
    parent=j('inputs/base/private/source/private/fit_53_A.json.gz')
    reference=j('inputs/base/factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz')
    np.testing.assert_array_equal(head(model),solution['theta'])
    np.testing.assert_array_equal(head(parent),p['parent'])
    np.testing.assert_array_equal(head(reference),p['reference'])
    for k,v in model['network'].items():
        if k not in ('w2','b2'):assert v==reference['network'][k],k
    for k,v in model.items():
        if k!='network':assert v==reference[k],k
    theta=list(map(ff,solution['theta']));ref=list(map(ff,p['reference']));par=list(map(ff,p['parent']))
    dt=[x-y for x,y in zip(theta,ref)];dp=[x-y for x,y in zip(theta,par)]
    norm2=dot(dp,dp);refnorm2=dot([x-y for x,y in zip(ref,par)],[x-y for x,y in zip(ref,par)])
    rho=F(coef['rho']);curvature=F(1,10);beta_by_action=[0,0,0,0,-1,1]
    groups=[];slacks=[];cover=[];decimal_checks=0
    all_repr=z('inputs/base/diagnostics_v1/DESIGN_REPRESENTATIONS.npz')
    with localcontext() as ctx:
      ctx.prec=90
      for i,c in enumerate(coef['centers']):
        hf=list(map(ff,p['H'][i]));interval={k:F(v) for k,v in c['interval'].items()}
        d=dot(hf,dt[147:]);q=[dot(hf,theta[a*49:(a+1)*49]) for a in range(3)]
        qr=[dot(hf,ref[a*49:(a+1)*49]) for a in range(3)]
        assert interval['z0']==dot(hf,ref[147:])
        assert qr==list(map(F,c['reference_q']))
        assert interval['t_mid']==(interval['t_lo']+interval['t_hi'])/2
        assert interval['g_mid']==(interval['g_lo']+interval['g_hi'])/2
        assert interval['eps0']==(interval['t_hi']-interval['t_lo'])/2
        assert interval['eps1']==(interval['g_hi']-interval['g_lo'])/2
        e=dec(interval['z0']).exp();t=(e-1)/(e+1);g=(1-t*t)/2
        assert dec(interval['t_lo'])<=t<=dec(interval['t_hi'])
        assert dec(interval['g_lo'])<=g<=dec(interval['g_hi']);decimal_checks+=1
        assert abs(interval['z0'])+rho<700 and abs(d)<=rho
        members=c['members'];cover.extend(members)
        assert np.array_equal(all_repr['hidden49'][members],np.broadcast_to(p['H'][i],(len(members),49)))
        assert np.array_equal(all_repr['masks'][members],np.broadcast_to(all_repr['masks'][members[0]],(len(members),6)))
        assert c['legal']==np.flatnonzero(all_repr['masks'][members[0]]).tolist()
        assert c['witness'] in c['safe'] and set(c['safe'])<=set(c['legal'])
        groups.append((hf,d,q,interval,c))
    assert sorted(cover)==list(range(13452))
    for r in coef['rows']:
        hf,d,q,iv,c=groups[r['group_index']];w,u=r['witness'],r['unsafe'];beta=beta_by_action[w]-beta_by_action[u]
        assert r['group']==c['group'] and w==c['witness'] and u in set(c['legal'])-set(c['safe'])
        margin=F(1,2**20) if u<w else F(0)
        assert F(r['margin'])==margin and r['beta']==beta
        qa=lambda a:q[a-1] if a in (1,2,3) else F(0)
        slack=qa(w)-qa(u)+beta*(iv['t_mid']+iv['g_mid']*d)-abs(beta)*(iv['eps0']+rho*iv['eps1']+curvature*d*d)-margin
        slacks.append(slack)
    nr=len(slacks)
    for hf,d,q,iv,c in groups:slacks.extend([rho-d,rho+d])
    slacks.append(F(coef['head_radius_squared'])-norm2)
    assert len(slacks)==36348 and min(slacks)>=0
    assert min(slacks[:nr])==F(claim['minimum_comparison_slack_exact'])
    assert min(slacks[nr:-1])==F(claim['minimum_trust_slack_exact'])
    assert slacks[-1]==F(claim['radius_slack_exact'])
    assert norm2==F(claim['head_norm_squared_exact']) and refnorm2/2==F(claim['reference_objective_exact'])
    multipliers=solution['multipliers'];support=sorted([i for i,x in enumerate(multipliers) if x>0],key=lambda i:(-multipliers[i],i))[:512]
    residual=dp.copy();complement=F(0)
    for i in support:
        lam=ff(multipliers[i]);assert lam>0
        grad=[F(0)]*196
        if i<nr:
            r=coef['rows'][i];hf,d,q,iv,c=groups[r['group_index']];w,u,beta=r['witness'],r['unsafe'],r['beta']
            for a,sign in [(w,1),(u,-1)]:
                if a in (1,2,3):
                    for k,h in enumerate(hf):grad[49*(a-1)+k]+=sign*h
            factor=beta*iv['g_mid']-2*abs(beta)*curvature*d
            grad[147:]=[factor*h for h in hf]
        elif i<nr+2*len(groups):
            gi,sign=divmod(i-nr,2);grad[147:]=[(1 if sign else -1)*h for h in groups[gi][0]]
        else:grad=[-2*x for x in dp]
        residual=[x-lam*g for x,g in zip(residual,grad)];complement+=lam*slacks[i]
    residual2=dot(residual,residual);gap=complement+residual2/2
    assert complement==F(claim['dual_complementarity_exact'])
    assert residual2==F(claim['dual_residual_norm_squared_exact'])
    assert gap==F(claim['objective_gap_upper_exact']) and gap<=F(1,10**8)
    print(json.dumps({'stage':'exact_polynomial_and_dual_verified','gap':float(gap)}),flush=True)
    # Independently check saved original Actor first-max decisions and exact
    # Bellman substitutions. Never call project Actor, solver or world generator.
    prior=j('inputs/base/results/design33/PRE_SOLVER_RECEIPT.json')
    offset=0;root_equal=0;all_values=0;bellman_checks=0;rows=[];ties=0;strictstates=0;zeroedges=0
    for item in prior['inputs']:
        phase,index=item['phase'],item['index'];assert phase in ('old','train','validation')
        prefix=f'{phase}_{index:02d}'
        world=j(f'inputs/base/private/worlds/{prefix}_inputs.json.gz')
        pred=z(f'output/replay/{prefix}_forward.private.npz')
        oldpred=z(f'inputs/reference/{prefix}_full_replay.npz')
        vals=j(f'output/replay/{prefix}_values.private.json.gz')
        n=len(world['states']);mask=np.asarray(world['masks']);q=pred['q'];actions=pred['actions']
        assert q.shape==(n,6) and np.isfinite(q).all()
        np.testing.assert_array_equal(np.where(mask,q,-np.inf).argmax(1),actions)
        ties+=int(np.sum(np.sum((q==np.where(mask,q,-np.inf).max(1)[:,None])&mask,axis=1)>1))
        safe_by_state={}
        for name in ('independent','learned'):
            rawlaw=world['raw_laws'][name];cv=list(map(F,vals[name]['candidate']));rv=list(map(F,vals[name]['reference']));pv=list(map(F,vals[name]['parent']))
            assert len(cv)==len(rv)==len(pv)==n
            assert all(c>=r>=p for c,r,p in zip(cv,rv,pv))
            root=world['root'];assert cv[root]==rv[root];root_equal+=1
            strictstates+=sum(c>r for c,r in zip(cv,rv));all_values+=n
            safes=[]
            for i in range(n):
                qa={}
                for a in np.flatnonzero(mask[i]).tolist():
                    if a in (0,4,5):qa[a]=ff(rawlaw['terminal_rewards'][i][a])
                    else:
                        edges=rawlaw['edges'][i][a-1];mass=sum((ff(e[0]) for e in edges),F(0));assert mass>0
                        for pr,ch,fee in edges:
                            assert pr>=0 and fee>=0 and i<ch<n and world['states'][ch]['tick']==world['states'][i]['tick']+1
                            zeroedges+=int(pr==0)
                        qa[a]=sum((ff(pr)/mass*(rv[ch]-ff(fee)) for pr,ch,fee in edges),F(0))
                a=int(actions[i]);ar=int(oldpred['candidate_actions'][i])
                assert qa[ar]==rv[i];bellman_checks+=1
                if a in (0,4,5):got=qa[a]
                else:
                    edges=rawlaw['edges'][i][a-1];mass=sum((ff(e[0]) for e in edges),F(0))
                    got=sum((ff(pr)/mass*(cv[ch]-ff(fee)) for pr,ch,fee in edges),F(0))
                assert got==cv[i];bellman_checks+=1
                safes.append(set(a for a,x in qa.items() if x>=rv[i]))
            safe_by_state[name]=safes
            for i,a in enumerate(actions):assert int(a) in safes[i]
        rows.append({'phase':phase,'world':index,'states':n,'changed_actions':int(np.sum(actions!=oldpred['candidate_actions']))})
        for hf,d,qq,iv,c in groups:
            # Group-wide intersection is checked after all worlds through the
            # saved state offsets; no value function is re-solved here.
            pass
        for name,safes in safe_by_state.items():
            for i,safe in enumerate(safes):
                safe_by_state[name][i]=sorted(safe)
        for c in coef['centers']:
            inside=[i-offset for i in c['members'] if offset<=i<offset+n]
            for i in inside:
                common=set(safe_by_state['independent'][i])&set(safe_by_state['learned'][i])
                assert set(c['safe'])<=common
        offset+=n
    assert offset==13452 and root_equal==66 and all_values==26904
    w1p=np.asarray(parent['network']['w1']);w1c=np.asarray(model['network']['w1'])
    fixed=sum((ff(a)-ff(b))**2 for a,b in zip(w1c.ravel(),w1p.ravel()))
    assert fixed==F(frozen['fixed_w1_edit_norm_squared_exact'])
    report={'status':'independent_checks_passed','protocol_sha256':hashlib.sha256(raw('PROTOCOL_FROZEN.json')).hexdigest(),
            'source_manifest_files':9,'input_manifest_files':131,'constraints_verified':len(slacks),
            'comparison_constraints':nr,'trust_constraints':2*len(groups),'minimum_comparison_slack_exact':str(min(slacks[:nr])),
            'dual_gap_upper_exact':str(gap),'dual_gap_upper_float':float(gap),'dual_nonnegative_support':len(support),
            'head_norm_reference':math.sqrt(float(refnorm2)),'head_norm_candidate':math.sqrt(float(norm2)),
            'head_norm_relative_reduction':1-math.sqrt(float(norm2/refnorm2)),
            'total_w1_plus_head_norm_reference':math.sqrt(float(refnorm2+fixed)),
            'total_w1_plus_head_norm_candidate':math.sqrt(float(norm2+fixed)),
            'exact_bellman_substitutions':bellman_checks,'both_law_state_pairs':all_values,'root_equal_pairs':root_equal,
            'states_with_strict_value_gain_over_reference_across_two_laws':strictstates,'actual_argmax_tie_states':ties,
            'changed_actions_total':sum(r['changed_actions'] for r in rows),'worlds':rows,
            'interval_cross_checks_decimal90':decimal_checks,'interval_cross_check_is_numerical_not_proof':True,
            'new_solver_calls':0,'new_Actor_calls':0,'new_worlds':0,'new_randomness':0,'fresh_worlds_read':0,
            'read_file_count':len(READS),'elapsed_seconds':time.perf_counter()-began,
            'scope':'Existing 33 design worlds, exact normalized stored-law DAGs, fixed witness conservative QCQP and saved original F64 Actor output. Not future performance, production trading utility or global neural/NDU optimality.'}
    (OUT/'READ_LEDGER.json').write_text(json.dumps(READS,indent=2)+'\n')
    (OUT/'REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
