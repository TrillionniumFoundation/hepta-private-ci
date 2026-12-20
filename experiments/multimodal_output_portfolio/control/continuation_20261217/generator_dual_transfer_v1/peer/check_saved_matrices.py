"""Read saved JSON and perform exact rational checks; no source imports/DP/exp/log."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

B = Path('/workspace/scratch/722d298732ac/.audit_tmp/same_ce_dual_dp_v1/actual_local_one')
O = Path('/workspace/scratch/722d298732ac/.audit_tmp/generator_dual_transfer_peer_v1')
P = Path('/workspace/scratch/722d298732ac/.audit_tmp/generator_dual_transfer_v1/GENERATOR_DUAL_TRANSFER_ZH.md')
checks, identities = [], {}

def ident(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), git_blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())

def ck(name, value, n=1):
    checks.append(dict(name=name, passed=bool(value), exact_comparisons=n))
    assert value, name

def rat(x):
    return F(int(x[0]), int(x[1]))

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def get(name):
    b=(B/name).read_bytes(); identities[name]=ident(b)
    return json.loads(b)

manifest=get('ARTIFACT_MANIFEST.json')
ck('13 manifest originals plus manifest', len(manifest['files'])==13)
for item in manifest['files']:
    z=ident((B/item['name']).read_bytes()); identities[item['name']]=z
    ck('identity '+item['name'], z['bytes']==item['bytes'] and z['sha256']==item['sha256'] and z['git_blob']==item['computed_git_object'], 3)
ck('manifest sum', sum(x['bytes'] for x in manifest['files'])==manifest['total_before_manifest'])
proof=P.read_bytes(); identities['proof']=ident(proof)
ck('130-line proof identity', proof.count(b'\n')==130 and identities['proof']['git_blob']=='2da6dd4dcd5d55045fe9d997088ceb201f792e95', 2)
s=get('input.original.json'); m=get('mapping.original.json'); a=get('ADMISSION.json')
f=get('FINAL_CERTIFICATES.json'); r=get('RESULT.json'); e=get('EXP_INTERVALS.json')
ck('fixed source/input', identities['source.original.py']['git_blob']=='3b0171e0e2e7536327334c4da1776d69988c61f4' and identities['input.original.json']['git_blob']=='c62fe40373b6dd983e73793d1b15dd303e6ebcc2', 2)
ck('mapping pin', identities['mapping.original.json']==s['mapping_identity'])
ck('360 variables and584 leaves', len(m['variables'])==360 and len(m['leaves'])==584, 2)
ck('72 exact node coordinates', {(v['context'],v['node']) for v in m['variables']}=={(c,h) for c in range(8) for h in range(9)}, 72)
ck('prior1/8 and common Q32 center', rat(m['global_context_probability'])==F(1,8) and m['Q']==1<<32 and m['center_q32_raw']==2662452046, 3)
ck('saved exponent scale', e['center_q32_raw']==m['center_q32_raw'] and e['grid_bits']==192 and len(e['rows'])==408, 3)
ck('different current/floor centers', s['current_checkpoint_sha256']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8' and s['floor_checkpoint_sha256']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2', 2)
floor=json.loads(s['embedded_originals']['run_bound'])['generator_continuation']['quality_floors']
ck('original32 floor dictionary', floor==json.loads(s['embedded_originals']['recovery_quality'])['fixed_floors'])
cache={t['reward_q32_raw']:F(int(t['lower_grid_integer']),1<<192) for t in e['rows']}
ck('408 unique saved exponents', len(cache)==408)
cost=[F(0)]*360; mass=[F(0)]*360; quality=[[F(0)]*360 for _ in range(4)]; terms=[[] for _ in range(360)]
for l in m['leaves']:
    j=l['variable']; p=rat(l['chance']); cost[j]+=p*cache[l['reward_q32_raw']]; mass[j]+=p
    terms[j].append([l['index'],*pair(p/8)])
    for mode in range(4): quality[mode][j]+=p*rat(l['quality'][mode])
ck('all584 positive chance coefficients', all(rat(l['chance']) in (F(1),F(1,2)) for l in m['leaves']),584)
ck('global objective exactly one prior factor', terms==m['objective_terms_by_variable'],360)
ck('public eight sibling aliases', a['public_alias_pairs']==[[c,1,2] for c in range(8)],8)
ck('feature32 sibling aliases', a['feature_alias_pairs']==[[c,h-1,h] for c in range(8) for h in (2,4,6,8)],32)

def matrix(c, domain):
    eq, ge=[],[]
    for src,dst in ((m['equalities'],eq),(m['greater_equal_inequalities'],ge)):
        for rr in src:
            if {int(t[0])//45 for t in rr['terms']}!={c}: continue
            q=dict(rr); q['terms']=[(int(j)-45*c,F(int(n),int(d))) for j,n,d in rr['terms']]; q['rhs']=rat(rr['rhs']); dst.append(q)
    if domain=='actor_feature':
        public={tuple(x) for x in a['public_alias_pairs']}
        for cc,old,new in a['feature_alias_pairs']:
            if cc==c and (cc,old,new) not in public:
                for action in range(5): eq.append(dict(kind='alias',terms=[(5*old+action,F(-1)),(5*new+action,F(1))],rhs=F(0)))
    return eq,ge

def cols(rows, ws):
    v=[F(0)]*45
    for rr,t in zip(rows,ws):
        for j,q in rr['terms']: v[j]+=t*q
    return v

blocks={}; matrix_summary=[]; lambdas=[]
for domain in ('public_history','actor_feature'):
    for c in range(8):
        eq,ge=matrix(c,domain); tag=domain+':'+str(c); cc=f['certificates'][domain][c]
        k=[F(int(rr['kind']=='flow')) for rr in eq]; w=mass[45*c:45*(c+1)]
        ck(tag+' dimensions', len(eq)==(14 if domain=='public_history' else 29) and len(ge)==49 and sum(k)==9,3)
        ck(tag+' E^T k=w', cols(eq,k)==w,45)
        ck(tag+' b^T k=1', sum(rr['rhs']*kk for rr,kk in zip(eq,k))==1)
        ck(tag+' w root-refine0 others1', w==[F(0)]*4+[F(1)]*41,45)
        ck(tag+' alias k/rhs0', all(kk==0 and rr['rhs']==0 for rr,kk in zip(eq,k) if rr['kind']=='alias'))
        x=list(map(rat,m['baseline_occupancy'][45*c:45*(c+1)]))
        ck(tag+' saved baseline E', all(sum(x[j]*q for j,q in rr['terms'])==rr['rhs'] for rr in eq),len(eq))
        y=list(map(rat,cc['equal_y'])); mu=list(map(rat,cc['greater_lambda'])); lam=list(map(rat,cc['quality_lambda']))
        ck(tag+' multiplier dimensions', len(y)==len(eq) and len(mu)==len(ge) and len(lam)==4,3)
        ck(tag+' nonnegative inequality multipliers', all(t>=0 for t in mu),len(mu))
        ck(tag+' actual audio lambda0',lam[2]==0)
        lambdas.append(dict(domain=domain,context=c,quality_lambda=list(map(pair,lam))))
        for pos,rr in enumerate(ge):
            if rr['kind']!='quality': continue
            mode=rr['modality']; v=[F(0)]*45
            for j,q in rr['terms']: v[j]+=q
            ck(tag+' conditional Q mode'+str(mode),v==quality[mode][45*c:45*(c+1)],45)
            ck(tag+' original kappa mode'+str(mode),rr['rhs']==rat(a['contexts'][c]['floors'][mode])==rat(floor['rows'][c]['policy_law_quality_floor'][mode]),2)
            ck(tag+' quality multiplier placement'+str(mode),mu[pos]==lam[mode])
        oldcols=[x+y for x,y in zip(cols(eq,y),cols(ge,mu))]; oldcost=cost[45*c:45*(c+1)]
        ck(tag+' original dual all columns',oldcols==oldcost,45)
        D=sum(rr['rhs']*v for rr,v in zip(eq,y))+sum(rr['rhs']*v for rr,v in zip(ge,mu))
        ck(tag+' original dual objective',D==rat(cc['value']))
        blocks[(domain,c)]=(eq,ge,y,mu,lam,k,oldcost,D,w)
        matrix_summary.append(dict(domain=domain,context=c,columns=45,flow_rows=9,alias_rows=len(eq)-9,b_dot_k=pair(F(1)),w=[int(t) for t in w],D=pair(D)))
ck('16 audio multipliers exactly0',len(lambdas)==16 and all(rat(t['quality_lambda'][2])==0 for t in lambdas),16)
center=F(m['center_q32_raw'],1<<32)
for domain in ('public_history','actor_feature'):
    bs=r['bounds'][domain]; vals=[blocks[(domain,c)][7] for c in range(8)]
    if domain=='actor_feature': vals=[max(vals[c],blocks[('public_history',c)][7]) for c in range(8)]
    ck(domain+' global saved lower',sum(vals)/8==rat(bs['scaled_cost_lower']))
    ck(domain+' saved center-log subtraction',center-rat(bs['strict_log_lower'])==rat(bs['same_Q32_CE_upper']))
    ck(domain+' saved two-rounding difference',rat(bs['unquantized_gain_upper_with_two_rounding_errors'])-rat(bs['NN_actor_only_Q32_gain_upper'])==F(1,1<<32))
up=rat(r['bounds']['actor_feature']['same_Q32_CE_upper']); dec=-((-up.numerator*10**18)//up.denominator)
ck('0.768499552961384322 is upward18decimal',dec==768499552961384322 and F(dec-1,10**18)<up<=F(dec,10**18),3)

examples=[]
for domain in ('public_history','actor_feature'):
    c=1; eq,ge,y,mu,lam,k,oldcost,D,w=blocks[(domain,c)]
    for name,s_e,s_q in [('nonzero_video_lambda',F(1,4096),F(1,1<<20)),('negative_Delta',F(-1,2048),F(0))]:
        delta=s_e+lam[3]*s_q; nc=[F(0)]*45; nq=[[F(0)]*45 for _ in range(4)]; changes=[]; valid=True
        for l in (z for z in m['leaves'] if z['context']==c):
            j=l['variable']-45*c; p=rat(l['chance']); en=cache[l['reward_q32_raw']]-s_e; qo=list(map(rat,l['quality'])); qn=qo[:]; qn[3]+=s_q
            valid=valid and en>0 and all(0<=q<=1 for q in qn)
            changes.append(cache[l['reward_q32_raw']]-en+sum(t*(n-o) for t,n,o in zip(lam,qn,qo)));nc[j]+=p*en
            for mode in range(4): nq[mode][j]+=p*qn[mode]
        ck(domain+name+' coefficient-domain',valid,73*5)
        ck(domain+name+' exact max-leafDelta',max(changes)==delta)
        nge=[]
        for rr in ge:
            nr=dict(rr)
            if rr['kind']=='quality': nr['terms']=list(enumerate(nq[rr['modality']]))
            nge.append(nr)
        yn=[t-delta*kk for t,kk in zip(y,k)]; ncols=[aa+bb for aa,bb in zip(cols(eq,yn),cols(nge,mu))]
        ck(domain+name+' all45 transferred columns',ncols==nc,45)
        dn=sum(rr['rhs']*t for rr,t in zip(eq,yn))+sum(rr['rhs']*t for rr,t in zip(nge,mu))
        ck(domain+name+' Dnew=D-Delta',dn==D-delta)
        root_y=[t-(delta if rr['kind']=='flow' and rr['rhs']==1 else 0) for t,rr in zip(y,eq)]
        rootcols=[aa+bb for aa,bb in zip(cols(eq,root_y),cols(nge,mu))]; bad=[j for j in range(45) if rootcols[j]>nc[j]]
        if delta>0: ck(domain+name+' root-only violates40childcolumns',bad==list(range(5,45)),40)
        examples.append(dict(domain=domain,context=c,kind=name,old_minus_new_e=pair(s_e),video_quality_increase=pair(s_q),video_lambda=pair(lam[3]),Delta=pair(delta),objective_difference=pair(dn-D),transferred_columns=45,root_only_violating_columns=bad,actual_generator_or_exponent_claim=False))
q0=[F(1),F(1),F(1,4),F(1)];q1=[F(1),F(1),F(1,2),F(1)];g=lambda q:sum(q)/8+min(q)/2
ck('audio one-sided5/8 sharp example',g(q1)-g(q0)==F(5,8)*F(1,4))
h=F(1,1<<32);ro=F(5,2)*h;rn=F(7,2)*h;qo=round(ro/h)*h;qn=round(rn/h)*h
ck('two RNE half-cell errors sharp',qn-qo-(rn-ro)==h and qo-ro==-h/2 and qn-rn==h/2,3)
codec=Path('/workspace/scratch/722d298732ac/.audit_tmp/realization_inputs/codec.py').read_bytes();identities['codec_constants']=ident(codec)
ck('actual audio mode2',identities['codec_constants']['git_blob']=='1e6ede5207f0a41ab642e5d551460e025e1b5f97' and b'MODES = ("text", "image", "audio", "video")' in codec,2)
report=dict(schema='hepta.generator-dual-transfer.independent-saved-rational-review.v1',passed=True,inputs=identities,assertion_groups=len(checks),exact_comparisons=sum(t['exact_comparisons'] for t in checks),checks=checks,matrix_summary=matrix_summary,actual_sixteen_quality_multipliers=lambdas,coefficient_only_examples=examples,actual_feature_CE_upper=pair(up),upward18decimal='0.768499552961384322',exponent_center=pair(center),context_prior=pair(F(1,8)),rounding_example=dict(old_true=pair(ro),new_true=pair(rn),old_q32=pair(qo),new_q32=pair(qn),extra=pair(h)),scope=dict(proof_full_lines=130,saved_source_read_ranges=[[344,550],[623,748]],source_full_semantic_read=False,codec_read_ranges=[[8,8],[277,291]],saved_exponent_log_enclosures_recomputed=False,new_model_DP_solver_exp_log_calls=0,candidate_import_AST_H_CI_ref=False),reader_notes=['Initial broad JSON display was truncated; bounded reads followed.','Two guessed local directory names were absent; matrix located via actual INPUT.','Delegation unavailable due thread limit; no subagent result is claimed.'])
O.mkdir(parents=True,exist_ok=True);body=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode();(O/'SAVED_RATIONAL_CHECKS.json').write_bytes(body)
print(json.dumps(dict(passed=True,assertion_groups=len(checks),exact_comparisons=report['exact_comparisons'],report=ident(body),examples=examples),ensure_ascii=False))
