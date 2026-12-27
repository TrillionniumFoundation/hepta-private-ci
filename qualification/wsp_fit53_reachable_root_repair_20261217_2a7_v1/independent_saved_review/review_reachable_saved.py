"""Independent saved values and constraints; no Actor, policy DP or solver."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
from collections import defaultdict
from io import BytesIO
import argparse,gzip,hashlib,json,math,struct,tarfile,time
import numpy as np
ROOT=Path('/tmp/hepta-reachable-root-repair-2a7-v1')
PROTOCOL='202bec78bee62913d845d619fb31fd7c11870f3749053a422d84037f0ea34e91'
LAWS=('independent','learned')
def sha(x):return hashlib.sha256(x).hexdigest()
def ff(x):return F(float(x))
def hf(x):return F(int(x[0],16),int(x[1],16))
def dot(x,y):return sum((a*b for a,b in zip(x,y)),F(0))
def arr(b):
    with np.load(BytesIO(b),allow_pickle=False) as f:return {k:f[k].copy() for k in f.files}
def decode(raw):
    n=struct.unpack('<Q',raw[:8])[0];h=json.loads(raw[8:8+n]);net={};offset=0
    for name,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]:
        count=math.prod(shape);r=h['network.'+name]
        assert r=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+4*count]}
        net[name]=np.frombuffer(raw,dtype='<f4',count=count,offset=8+n+offset).reshape(shape).astype(np.float64)
        assert np.isfinite(net[name]).all();offset+=4*count
    assert len(h)==4 and offset//4==4324 and offset+8+n==len(raw)
    return net
def head(net):return np.c_[net['w2'],net['b2']].ravel()

def main(arm,output):
    began=time.monotonic();reads={};cost=defaultdict(int)
    def raw(path):
        b=(ROOT/path).read_bytes();reads[str(path)]={'bytes':len(b),'sha256':sha(b)};return b
    def j(path):
        b=raw(path);return json.loads(gzip.decompress(b) if str(path).endswith('.gz') else b)
    def z(path):return arr(raw(path))
    assert sha(raw('PROTOCOL_FROZEN.json'))==PROTOCOL
    protocol=j('PROTOCOL_FROZEN.json')
    for row in j('INPUT_MANIFEST.json')['files']:
        b=raw(row['path']);assert (len(b),sha(b))==(row['bytes'],row['sha256'])
    for name,pin in protocol['source_pins'].items():assert sha(raw(name))==pin
    base=Path('output')/arm;arm_result=j(base/'ARM_RESULT.json');attempts=arm_result['attempts']
    assert 1<=len(attempts)<=4 and [x['round'] for x in attempts]==list(range(1,len(attempts)+1))
    parent=decode(raw('inputs/models/parent.safetensors'));initial=decode(raw('inputs/models/robust_f32.safetensors'))
    H=z('output/FIXED_HIDDEN49.private.npz')['hidden49'];assert H.shape==(71433,49)
    assert np.isfinite(H).all() and np.max(np.abs(H))<=1 and np.all(H[:,-1]==1)
    candidates=[];selected=set();previous_own=None
    for attempt in attempts:
        d=base/('candidate_'+str(attempt['round']).zfill(2));assert attempt['root_quality_evaluated']
        pre=j(d/'PRECEDING_CANDIDATE_REACH.private.json.gz');ids={x['global_state'] for x in pre['counterexamples']}
        new=ids-selected;selected|=ids
        assert len(new)==attempt['new_states'] and len(selected)==attempt['accumulated_states']
        if previous_own is not None:assert pre==previous_own
        own=j(d/'CANDIDATE_OWN_REACH.private.json.gz');previous_own=own
        payload=j(d/'STATE_CONSTRAINTS.private.json.gz');assert payload['ids']==sorted(selected)
        frozen=j(d/'CANDIDATE_FREEZE.json');b=raw(d/'CANDIDATE_FROZEN.safetensors');assert sha(b)==frozen['sha256']
        net=decode(b)
        for k in ('w1','b1'):assert net[k].tobytes()==initial[k].tobytes()
        sol=z(d/'SOLVER_OUTPUT.npz');p=z(d/'PROBLEM_NUMERIC.npz');coef=j(d/'EXACT_COEFFICIENTS.json.gz')
        continuous=j(d/'CONTINUOUS_PRIMAL_DUAL_EXACT.json');rounded=j(d/'ROUNDED_PRIMAL_EXACT.json')
        assert np.array_equal(sol['theta'].reshape(4,49).astype(np.float32).astype(np.float64),np.c_[net['w2'],net['b2']])
        assert np.array_equal(p['reference'],head(initial)) and np.array_equal(p['parent'],head(initial))
        center=list(map(ff,head(initial)));theta=list(map(ff,sol['theta']));cast=list(map(ff,head(net)))
        eps=F(1,2**22);assert max(abs(a-b) for a,b in zip(theta,cast))<=eps and max(map(abs,theta))<8
        assert F(1,2**14)-98*eps>F(1,2**15)
        groups=[];cover=[]
        with localcontext() as ctx:
            ctx.prec=90
            for gi,c in enumerate(coef['centers']):
                h=list(map(ff,p['H'][gi]));iv={k:F(v) for k,v in c['interval'].items()}
                members=c['members'];global_members=[payload['ids'][m] for m in members];cover+=members
                assert np.array_equal(H[global_members],np.broadcast_to(p['H'][gi],(len(members),49)))
                assert iv['z0']==dot(h,center[147:]) and abs(iv['z0'])+1<700
                dec=lambda f:Decimal(f.numerator)/Decimal(f.denominator)
                e=dec(iv['z0']).exp();t=(e-1)/(e+1);g=(1-t*t)/2
                assert dec(iv['t_lo'])<=t<=dec(iv['t_hi']) and dec(iv['g_lo'])<=g<=dec(iv['g_hi'])
                assert iv['t_mid']==(iv['t_lo']+iv['t_hi'])/2 and iv['g_mid']==(iv['g_lo']+iv['g_hi'])/2
                assert iv['eps0']==(iv['t_hi']-iv['t_lo'])/2 and iv['eps1']==(iv['g_hi']-iv['g_lo'])/2
                groups.append((h,iv,c));cost['interval_decimal90_crosschecks']+=1
        assert sorted(cover)==list(range(len(payload['ids'])))
        certificates={}
        for label,x,margin,claim in [('continuous',theta,F(1,2**14),continuous),('rounded',cast,F(1,2**15),rounded)]:
            delta=[a-b for a,b in zip(x,center)];norm=dot(delta,delta);gs=[];slacks=[]
            for h,iv,c in groups:gs.append((dot(h,delta[147:]),[dot(h,x[49*k:49*(k+1)]) for k in range(3)]))
            for row in coef['rows']:
                h,iv,c=groups[row['group_index']];dl,q=gs[row['group_index']];w,u=row['witness'],row['unsafe']
                assert w==c['witness'] and u in set(c['legal'])-set(c['safe'])
                beta=[0,0,0,0,-1,1][w]-[0,0,0,0,-1,1][u];assert beta==row['beta']
                qa=lambda a:q[a-1] if a in (1,2,3) else F(0)
                slacks.append(qa(w)-qa(u)+beta*(iv['t_mid']+iv['g_mid']*dl)-abs(beta)*(iv['eps0']+iv['eps1']+dl*dl/10)-margin)
            nr=len(slacks)
            for dl,_q in gs:slacks.extend([1-dl,1+dl])
            slacks.append(16-norm)
            assert len(slacks)==claim['constraint_count']==payload['total_constraints'] and min(slacks)>=0
            assert min(slacks[:nr])==F(claim['minimum_comparison_slack_exact']) and min(slacks[nr:-1])==F(claim['minimum_trust_slack_exact'])
            assert norm==F(claim['head_norm_squared_exact']) and 16-norm==F(claim['radius_slack_exact'])
            assert claim['primal_pass'] and F(claim['reference_objective_exact'])==0
            certificates[label]={'constraints':len(slacks),'head_norm_from_initial_robust':math.sqrt(float(norm)),
                'head_norm_squared_exact':str(norm),'minimum_comparison_slack_exact':str(min(slacks[:nr]))}
            cost[label+'_exact_constraints']+=len(slacks)
        assert F(frozen['head_update_squared_norm_from_initial_robust'])==F(certificates['rounded']['head_norm_squared_exact'])
        norm_parent=sum((dot(list(map(ff,(net[k]-parent[k]).ravel())),list(map(ff,(net[k]-parent[k]).ravel()))) for k in net),F(0))
        candidates.append({'attempt':attempt,'dir':d,'payload':payload,'own':own,'pre':pre,
            'own_by_world':{w['world']:w for w in own['reachable']},'negative':[],
            'law_negative':dict.fromkeys(LAWS,0),'union_negative':dict.fromkeys(LAWS,0),'actual_margins':[],
            'root_results':[],'strata':{},'full':j(d/'replay/FULL_REPLAY_RESULT.json'),
            'certificate':certificates,'candidate_sha256':sha(b),'norm_from_parent':math.sqrt(float(norm_parent))})
    scope=j('WORLD_SCOPE.json')['worlds'];initial_negative=[];initial_reach_rows=[]
    initial_law_negative=dict.fromkeys(LAWS,0);initial_union_negative=dict.fromkeys(LAWS,0)
    for ws in scope:
        key,stratum,offset=ws['key'],ws['stratum'],ws['offset']
        if stratum=='new128':
            with tarfile.open(fileobj=BytesIO(raw('inputs/new128/'+key+'.tar.gz')),mode='r:gz') as t:
                items={m.name:t.extractfile(m).read() for m in t.getmembers()}
            w=json.loads(gzip.decompress(items['INPUTS.private.json.gz']));forward=arr(items['FULL_FORWARD.private.npz'])
            table=[hf(x) for x in json.loads(gzip.decompress(items['EXACT_VALUE_TABLE.private.json.gz']))['table']]
            vi=arr(items['EXACT_VALUE_INDICES.private.npz'])
            baseline={l:{a:[table[int(i)] for i in vi[a+'__'+l]] for a in ('parent','robust_f32','robust_duallaw_gate')} for l in LAWS}
            initial_q=forward['robust_f32__q']
        else:
            w=j('inputs/old33/worlds/'+key+'.json.gz');v=j('inputs/old33/values/'+key+'.values.json.gz')
            initial_q=z('inputs/old33/forward/'+key+'.npz')['q']
            baseline={l:{'parent':list(map(F,v[l]['parent'])),'robust_f32':list(map(F,v[l]['candidate']))} for l in LAWS}
        n=len(w['states']);root=w['root'];mask=np.asarray(w['masks'],bool)
        assert n==ws['states'] and root==ws['root']
        floor={l:max(baseline[l]['parent'][root],baseline[l]['robust_f32'][root]) for l in LAWS}
        teacher={l:(baseline[l]['parent'] if baseline[l]['parent'][root]>baseline[l]['robust_f32'][root] else baseline[l]['robust_f32']) for l in LAWS}
        if arm=='saved_gate':teacher={l:baseline[l]['robust_duallaw_gate' if stratum=='new128' else 'robust_f32'] for l in LAWS}
        prepared={}
        for l in LAWS:
            law=w['raw_laws'][l];edges={}
            for i in range(n):
                for a in (1,2,3):
                    if not mask[i,a]:continue
                    row=law['edges'][i][a-1];total=sum((ff(p) for p,ch,fee in row),F(0));assert total>0
                    assert all(p>=0 and fee>=0 and i<ch<n and w['states'][ch]['tick']==w['states'][i]['tick']+1 for p,ch,fee in row)
                    edges[i,a]=[(ff(p)/total,ch,ff(fee)) for p,ch,fee in row]
            prepared[l]=(law,edges)
        def qa(l,V,i,a):
            law,edges=prepared[l]
            return ff(law['terminal_rewards'][i][a]) if a in (0,4,5) else sum((p*(V[ch]-fee) for p,ch,fee in edges[i,a]),F(0))
        initial_actions=np.where(mask,initial_q,-np.inf).argmax(1).astype(int).tolist();initial_reach={}
        for l in LAWS:
            seen={root}
            for i in range(root,n):
                if i not in seen or initial_actions[i] in (0,4,5):continue
                for p,ch,fee in prepared[l][1][i,initial_actions[i]]:
                    if p>0:seen.add(ch)
            initial_reach[l]=seen;cost['saved_boolean_reach_passes']+=1
        union=initial_reach[LAWS[0]]|initial_reach[LAWS[1]]
        initial_reach_rows.append({'world':key,'per_law':{l:sorted(initial_reach[l]) for l in LAWS},'union':sorted(union)})
        for i in sorted(union):
            adv={l:qa(l,teacher[l],i,initial_actions[i])-teacher[l][i] for l in LAWS}
            for l in LAWS:
                initial_law_negative[l]+=i in initial_reach[l] and adv[l]<0;initial_union_negative[l]+=adv[l]<0
            if any(v<0 for v in adv.values()):initial_negative.append((key,i,offset+i,initial_actions[i],adv,{l:i in initial_reach[l] for l in LAWS}))
        for c in candidates:
            pred=z(c['dir']/('replay/'+key+'.npz'));q=pred['q'];a=pred['actions'].astype(int).tolist()
            assert q.shape==(n,6) and np.isfinite(q).all()
            assert np.where(mask,q,-np.inf).argmax(1).tolist()==a
            assert np.array_equal(q[:,4],1-2*pred['belief']) and np.array_equal(q[:,5],2*pred['belief']-1)
            cost['saved_legal_argmax']+=n
            vs=j(c['dir']/('replay/'+key+'.values.private.json.gz'));tab=list(map(hf,vs['table']))
            values={l:[tab[i] for i in vs['indices'][l]] for l in LAWS}
            expected_world=next(x for x in c['full']['worlds'] if x['world']==key)
            reach={};rootrow={'world':key,'stratum':stratum,'laws':{}}
            for l in LAWS:
                V=values[l];assert len(V)==n
                for i in range(n):assert qa(l,V,i,a[i])==V[i]
                cost['saved_Bellman_substitutions']+=n
                rootdelta=V[root]-floor[l]
                assert rootdelta==hf(expected_world['laws'][l]['root_floor_delta']['exact'])
                assert V[root]==hf(expected_world['laws'][l]['root_value']['exact'])
                summary=c['strata'].setdefault(stratum,{}).setdefault(l,{'worlds':0,'root_below_floor':0,'root_below_parent':0,
                    'root_below_initial_robust':0,'states_below_parent':0,'states_below_initial_robust':0,'parent_sum':F(0),'robust_sum':F(0)})
                summary['worlds']+=1;summary['root_below_floor']+=rootdelta<0
                for bn,stat in [('parent','parent'),('robust_f32','initial_robust')]:
                    deltas=[x-y for x,y in zip(V,baseline[l][bn])];claim=expected_world['laws'][l]['baselines'][bn]
                    assert sum(x<0 for x in deltas)==claim['negative_states'] and sum(x>0 for x in deltas)==claim['positive_states']
                    assert min(deltas)==hf(claim['minimum_delta']['exact']) and deltas[root]==hf(claim['root_delta']['exact'])
                    summary['states_below_'+stat]+=sum(x<0 for x in deltas);summary['root_below_'+stat]+=deltas[root]<0
                    summary['parent_sum' if bn=='parent' else 'robust_sum']+=deltas[root]
                    cost['saved_state_comparisons']+=n
                seen={root};edges=prepared[l][1]
                for i in range(root,n):
                    if i not in seen or a[i] in (0,4,5):continue
                    for p,ch,fee in edges[i,a[i]]:
                        if p>0:seen.add(ch)
                reach[l]=seen;cost['saved_boolean_reach_passes']+=1
                assert sorted(seen)==c['own_by_world'][key]['per_law'][l]
                rootrow['laws'][l]={'below_floor':rootdelta<0,'delta_floor':float(rootdelta),'delta_parent':float(V[root]-baseline[l]['parent'][root]),
                    'delta_initial_robust':float(V[root]-baseline[l]['robust_f32'][root]),'delta_teacher':float(V[root]-teacher[l][root]),
                    'absolute_root':float(V[root]),'reachable_states':len(seen)}
            union=reach[LAWS[0]]|reach[LAWS[1]];assert sorted(union)==c['own_by_world'][key]['union']
            for i in sorted(union):
                adv={l:qa(l,teacher[l],i,a[i])-teacher[l][i] for l in LAWS}
                cost['teacher_current_action_law_checks']+=2
                for l in LAWS:
                    c['law_negative'][l]+=i in reach[l] and adv[l]<0;c['union_negative'][l]+=adv[l]<0
                if any(x<0 for x in adv.values()):c['negative'].append((key,i,offset+i,a[i],adv,{l:i in reach[l] for l in LAWS}))
            selected_local={g-offset:g for g in c['payload']['ids'] if offset<=g<offset+n}
            for i,g in selected_local.items():
                state_row=next(x for x in c['payload']['states'] if x['global_state']==g);safe=[]
                for action in np.flatnonzero(mask[i]).astype(int).tolist():
                    adv={l:qa(l,teacher[l],i,action)-teacher[l][i] for l in LAWS}
                    claim=next(x for x in state_row['advantages'] if x['action']==action)
                    for l in LAWS:assert adv[l]==hf(claim['advantage'][l]['exact'])
                    if all(x>=0 for x in adv.values()):safe.append(action)
                    cost['selected_safe_action_law_checks']+=2
                assert safe==state_row['safe']
            for choice in c['payload']['choices']:
                present=[g for g in choice['global_members'] if offset<=g<offset+n]
                if not present:continue
                representative=present[0]-offset;legal=set(np.flatnonzero(mask[representative]).astype(int).tolist())
                safe=set(choice['safe']);eligible=safe.copy()
                if 0 in eligible and {4,5}<=legal and not ({4,5}&safe):eligible.remove(0)
                assert eligible and choice['witness']==min(eligible,key=lambda x:(-float(initial_q[representative,x]),x))
                for g in present:
                    i=g-offset;assert set(np.flatnonzero(mask[i]).astype(int).tolist())==legal and a[i] in safe
                    for u in legal-safe:c['actual_margins'].append(ff(q[i,choice['witness']])-ff(q[i,u]))
            c['root_results'].append(rootrow)
    pre=candidates[0]['pre']
    assert pre['reachable']==initial_reach_rows and pre['negative_on_actual_law_reach']==initial_law_negative
    assert pre['negative_on_union_reach']==initial_union_negative and len(pre['counterexamples'])==len(initial_negative)
    for (w,i,g,a,adv,r),saved in zip(initial_negative,pre['counterexamples']):
        assert (w,i,g,a)==(saved['world'],saved['state'],saved['global_state'],saved['action']) and r==saved['reachable']
        for l in LAWS:assert adv[l]==hf(saved['teacher_advantages'][l]['exact'])
    reports=[]
    for c in candidates:
        assert c['law_negative']==c['own']['negative_on_actual_law_reach'] and c['union_negative']==c['own']['negative_on_union_reach']
        assert len(c['negative'])==len(c['own']['counterexamples'])
        for (w,i,g,a,adv,r),saved in zip(c['negative'],c['own']['counterexamples']):
            assert (w,i,g,a)==(saved['world'],saved['state'],saved['global_state'],saved['action']) and r==saved['reachable']
            for l in LAWS:assert adv[l]==hf(saved['teacher_advantages'][l]['exact'])
        for choice in c['payload']['choices']:
            members=choice['global_members'];assert np.array_equal(H[members],np.broadcast_to(H[members[0]],(len(members),49)))
            intersection=set(range(6))
            for g in members:intersection&=set(next(x for x in c['payload']['states'] if x['global_state']==g)['safe'])
            assert sorted(intersection)==choice['safe']
        for st,ls in c['strata'].items():
            for l,s in ls.items():
                expected=c['full']['strata'][st][l]
                for k in list(s):
                    if k not in ('parent_sum','robust_sum'):assert s[k]==expected[k]
                for field,mean in [('parent_sum','mean_root_delta_parent'),('robust_sum','mean_root_delta_initial_robust')]:
                    value=s.pop(field)/s['worlds'];assert value==hf(expected[mean]['exact']);s[mean]=float(value)
        margin=min(c['actual_margins']);claim=j(c['dir']/'ACTUAL_MARGIN.json')
        assert margin==hf(claim['minimum_exact']) and margin>=F(1,2**15) and claim['pass']
        assert len(c['actual_margins'])==claim['comparisons'];cost['actual_margin_checks']+=len(c['actual_margins'])
        passed=all(not row['laws'][l]['below_floor'] for row in c['root_results'] for l in LAWS)
        assert passed==c['full']['all_161_by_2_root_floors_pass']==c['attempt']['root_floor_pass']
        reports.append({'round':c['attempt']['round'],'candidate_sha256':c['candidate_sha256'],'root_floor_pass':passed,
            'certificate':c['certificate'],'full_network_norm_from_original_parent':c['norm_from_parent'],
            'actual_margin_exact':str(margin),'actual_margin':float(margin),'own_reach_negative_advantages':c['law_negative'],
            'accumulated_states':len(c['payload']['ids']),'strata':c['strata'],'roots':c['root_results']})
    if arm_result['accepted'] is not None:
        first=next(c for c in reports if c['root_floor_pass'])
        assert first['round']==arm_result['accepted']['round']==len(reports)
        assert first['candidate_sha256']==arm_result['accepted']['candidate_sha256']
    report={'schema':'independent-saved-root-repair-audit-v1','status':'PASS_SAVED_EVIDENCE','arm':arm,'protocol_sha256':PROTOCOL,
        'candidates':reports,'cost':dict(cost),'new_Actor':0,'new_represent':0,'new_solver':0,'new_policy_DP':0,
        'new_worlds_or_entropy':0,'alpha':0,'original_modules_imported':False,'wall_seconds':time.monotonic()-began,
        'scope':['Frozen normalized binary64 DAGs; all exposed design data.',
            'Saved Actor scores checked for legal argmax and actual margin, not recomputed.',
            'Saved child values used in Bellman substitution; no new policy values generated.',
            'Decimal90 interval checks are numerical checks, not formal interval-proof replacement.',
            'Baseline values use already validated immutable caches; every new candidate value is checked here.',
            'Root preservation does not imply all-state preservation or unknown-law generalization.']}
    output.mkdir(exist_ok=False)
    for name,value in [('REVIEW.json',report),('READ_LEDGER.json',{'files':reads,'audit_source_sha256':sha(Path(__file__).read_bytes())})]:
        (output/name).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'arm':arm,'rounds':[{'round':c['round'],'pass':c['root_floor_pass'],
        'margin':c['actual_margin'],'states':c['accumulated_states']} for c in reports],'cost':dict(cost),'wall_seconds':report['wall_seconds']},sort_keys=True))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--arm',choices=['root_selected','saved_gate'],required=True)
    ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();main(a.arm,a.output)
