"""Independent saved JSON/Fraction verification, no scientific source imports."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from decimal import Decimal, localcontext
from pathlib import Path
import hashlib, json

BASE=Path('/workspace/scratch/722d298732ac/.audit_tmp/recursive_mixture_monotonic_v1/actual_local_one')
OUT=Path(__file__).resolve().parent
C=Counter(); READS=[]
def ck(k,b):
    C[k]+=1
    if not b: raise ValueError(k)
def identity(b):
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def read(p,pin=None):
    p=Path(p);a=p.stat();b=p.read_bytes();z=p.stat()
    ck('stable_read',(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns))
    READS.append(dict(path=str(p),**identity(b)))
    if pin is not None:ck('whole_pin',identity(b)=={k:pin[k] for k in ('bytes','sha256','git_blob')})
    return b
def unique(rows):
    d={}
    for k,v in rows:
        if k in d:raise ValueError('duplicate key')
        d[k]=v
    return d
def parse(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rat(x):
    ck('pair_shape',type(x) is list and len(x)==2 and all(type(s) is str and len(s)<2500 for s in x))
    n,d=map(int,x);ck('pair_domain',d>0 and max(abs(n).bit_length(),d.bit_length())<=8192)
    f=F(n,d);ck('canonical_pair',[str(f.numerator),str(f.denominator)]==x);return f
def pair(x):return [str(x.numerator),str(x.denominator)]
def dec(x):
    with localcontext() as c:
        c.prec=25;return str(Decimal(x.numerator)/Decimal(x.denominator))
def physical(path,counts):
    if path==['STOP']:return F(counts[0][4],16),None
    ck('first_path',len(path) in (3,4) and path[0] in range(4) and path[1] in (-1,1))
    n=1+2*path[0]+int(path[1]==1);reach=F(counts[0][path[0]],32)
    if len(path)==3:
        ck('STOP_path',path[2]=='STOP');return reach*F(counts[n][4],16),n
    ck('last_path',path[2] in range(4) and path[3] in (-1,1));return reach*F(counts[n][path[2]],32),n
PROFILES={'mean':(F(),F(),F(),F(1,8)),'recursive_mean_variance':(F(1,4),F(),F(),F(1,8)),'implicit_cubic_q8over9':(F(1,4),F(1),F(1,8),F(1,8))}

names={'SOURCE.original.py','INPUT.original.json','RESULT.json','RECEIPT.json','ARTIFACT_MANIFEST.json'}
ck('exact5_namespace',{p.name for p in BASE.iterdir()}==names)
raw={n:read(BASE/n) for n in sorted(names)}
ck('102815_actual_bytes',sum(map(len,raw.values()))==102815)
spec,res,receipt,manifest=[parse(raw[n]) for n in ('INPUT.original.json','RESULT.json','RECEIPT.json','ARTIFACT_MANIFEST.json')]
entries={r['name']:r for r in manifest['files']}
ck('manifest4_complete',manifest['complete'] is True and len(entries)==len(manifest['files'])==4 and set(entries)==names-{'ARTIFACT_MANIFEST.json'})
for n,r in entries.items():ck('manifest_full_identity',identity(raw[n])=={k:r[k] for k in ('bytes','sha256','git_blob')})
for n,pin in [('SOURCE.original.py','4ac47870d2a8e6890ee9a21ef946bff1126232f7'),('INPUT.original.json','e8e5e7979a28acf6923b4f4c6e26f159090df95c'),('RESULT.json','70cdc192a8db428cfeb1748d09fa0daa8c813209')]:ck('frozen_version',identity(raw[n])['git_blob']==pin)
ck('receipt_source_input',receipt['complete'] is True and receipt['source']==identity(raw['SOURCE.original.py']) and receipt['input']==identity(raw['INPUT.original.json']))
ck('receipt3',set(receipt['files'])=={'SOURCE.original.py','INPUT.original.json','RESULT.json'})
for n,p in receipt['files'].items():ck('receipt_file_pin',p==identity(raw[n]))
ck('publication_count',receipt['checks']==56300 and receipt['checks']+1+10+1==56312)
ck('observed_time',0<receipt['cpu_seconds_before_publication']<60 and 0<receipt['wall_seconds_before_publication']<100)
inp={n:parse(read(p['path'],p)) for n,p in spec['files'].items()}
ck('5_input_roles',set(inp)=={'controller','audit','mapping','recursive_input','recursive_result'})
ctrl,audit,mapping,oldinput,oldresult=[inp[n] for n in ('controller','audit','mapping','recursive_input','recursive_result')]
ck('fixed677d',res['fixed_checkpoint']==spec['fixed_checkpoint']==ctrl['generator_checkpoint_sha256']==oldinput['current_checkpoint']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8')
ck('old95899_floor',spec['floor_checkpoint']==ctrl['original_floor_checkpoint_sha256']==oldinput['floor_checkpoint']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')
ck('controller_id',res['controller_id']==ctrl['controller_id']==oldresult['controller_id']=='2822b5d26937267563e28107b0663f3f173c4db52ecab4c45c39061822418214')
canonical=dict(ctrl);canonical.pop('controller_id');b=(json.dumps(canonical,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
ck('controller_full_content',hashlib.sha256(b).hexdigest()==ctrl['controller_id'])
profiles={n:dict(zip(('alpha','beta','cubic','dt'),map(pair,v))) for n,v in PROFILES.items()}
ck('fixed3profiles',profiles==spec['profiles']==oldinput['profiles']==oldresult['profiles'])
ck('no_dev',spec['development_used'] is False and oldinput['development_used'] is False)
for n in ('controller','audit','mapping'):ck('same_recursive_inputs',all(spec['files'][n][k]==oldinput['files'][n][k] for k in ('bytes','sha256','git_blob')))
trees={i:parse(read(oldinput['files'][f'tree_{i:02}']['path'],oldinput['files'][f'tree_{i:02}'])) for i in range(8)}
aroots={(r['domain'],r['context_for_audit_only']):r for r in audit['roots']};results={(r['domain'],r['context_for_audit_only']):r for r in res['roots']}
ck('16roots',len(results)==len(res['roots'])==len(aroots)==16 and set(results)==set(aroots))
ck('584leaves',len(mapping['leaves'])==584)
fields=('domain','context_for_audit_only','scenario','evaluator_information','profile')
previous={tuple(r[k] for k in fields):r for r in oldresult['records']}
ck('old288_complete',oldresult['complete'] is True and oldresult['record_count']==len(oldresult['records'])==len(previous)==288)
floors={(r['context'],r['modality']):rat(r['rhs']) for r in mapping['greater_equal_inequalities'] if r['kind']=='quality'}
ck('32floors',len(floors)==32)
root_evidence=[];totals=defaultdict(F);double=0;groups_checked=0
for key in sorted(aroots):
    domain,context=key;ar=aroots[key];r=results[key];tree=trees[context]
    rootkey=ar['root_public_key'];cr=ctrl['domains'][domain][rootkey]
    public=ctrl['domains']['public_history'][rootkey]['observations'];ownobs=cr['observations']
    ck('nine_observations',len(public)==len(ownobs)==len(tree['policy_nodes'])==9)
    for node,ob in zip(tree['policy_nodes'],public):ck('public_raw_history_hash',hashlib.sha256(bytes.fromhex(ob)).hexdigest()==node['public_history_sha256'])
    leaves=mapping['leaves'][73*context:73*(context+1)]
    ck('saved_tree_full',tree['leaf_scores']==len(tree['leaves'])==73 and tree['failure_probability_count']==0)
    for li,(leaf,old) in enumerate(zip(leaves,tree['leaves'])):
        ck('leaf_identity',leaf['context']==context and leaf['leaf']==li and leaf['path']==old['path'] and leaf['reward_q32_raw']==old['reward_q32_raw'])
        ck('quality_saved_payload_origin',[rat(q) for q in leaf['quality']]==[rat(tree['payloads'][p]['quality']) for p in old['payload_ids']])
        ck('reward_domain',0<=leaf['reward_q32_raw']<=2**32)
    kappa=[floors[context,m] for m in range(4)]
    ck('original_kappa',kappa==list(map(rat,ar['original_kappa'])))
    cols=[]
    for col in cr['columns']:
        counts=col['counts'];ck('9count_rows',len(counts)==9);seen={}
        for ob,row in zip(ownobs,counts):
            ck('positive_D16',len(row)==5 and sum(row)==16 and all(type(x) is int and x>=1 for x in row))
            if ob in seen:ck('declared_alias_counts',seen[ob]==row)
            seen[ob]=row
        probs=[];gg=defaultdict(lambda:[F(),F(),F()]);quality=[F()]*4
        for leaf in leaves:
            p,node=physical(leaf['path'],counts);probs.append(p);y=F(leaf['reward_q32_raw'],2**32)
            for m,q in enumerate(leaf['quality']):quality[m]+=p*rat(q)
            if node is not None:
                g=gg[public[node]];g[0]+=p;g[1]+=p*y;g[2]+=p*y*y
        ck('full73_positive_law',len(probs)==73 and min(probs)>0 and sum(probs,F())==1)
        cols.append(dict(counts=counts,p=probs,groups=dict(gg),quality=quality))
    ck('column_count',r['columns']==len(cols) and len(cols) in (1,2))
    p64=rat(cr['success_probability_A'])
    for name,weights in [('successful_uniform_word',[F(1)] if len(cols)==1 else [p64,1-p64]),('arbitrary_preaction_reported_errors',[F(1)]+[F()]*(len(cols)-1))]:
        mass=[sum((w*x['p'][i] for w,x in zip(weights,cols)),F()) for i in range(73)]
        quality=[sum((w*x['quality'][m] for w,x in zip(weights,cols)),F()) for m in range(4)]
        oldlaw=ar['laws'][name]
        ck('actual_audit_mass',mass==list(map(rat,oldlaw['leaf_probabilities_in_original_order'])))
        ck('actual_audit_quality',quality==list(map(rat,oldlaw['quality'])))
        ck('all_four_endpoint_floors',all(q>=k for q,k in zip(quality,kappa)))
    if len(cols)==1:
        ck('single_column_record',r==dict(domain=domain,context_for_audit_only=context,columns=1,mixture_parameter_irrelevant=True,new_policy_search=False))
        root_evidence.append(dict(domain=domain,context=context,columns=1,floors_passed=True));continue
    double+=1;A,B=cols;ga,gb=A['groups'],B['groups'];qa,qb=A['quality'],B['quality']
    ck('equal_root_counts',A['counts'][0]==B['counts'][0]);ck('equal_STOP_mass',A['p'][0]==B['p'][0])
    ck('equal_positive_public_reach',set(ga)==set(gb) and all(ga[g][0]==gb[g][0]>0 for g in ga))
    L,U=F(),F(1);qr=[]
    for av,bv,k in zip(qa,qb,kappa):
        d=av-bv
        if d>0:L=max(L,(k-bv)/d)
        elif d<0:U=min(U,(k-bv)/d)
        else:ck('constant_quality_floor',bv>=k)
        qr.append(dict(A=pair(av),B=pair(bv),kappa=pair(k),slope=pair(d)))
    ck('exact_quality_constraints',r['quality_constraints']==qr)
    ck('nonempty_interval_U1',0<=L<=U==1)
    ck('reported_interval',r['feasible_probability_A_interval']==[pair(L),pair(U)])
    N=2**64;threshold=-((-L.numerator*N)//L.denominator);pd=F(threshold,N)
    ck('smallest_dyadic',L<=pd<=U and 0<=pd-L<F(1,N) and (threshold==0 or F(threshold-1,N)<L))
    ck('u32_u64_threshold',r['minimal_feasible_u64_threshold']==threshold==(cr['threshold_u32'][0]<<32)+cr['threshold_u32'][1])
    ck('same_controller_probability',pd==p64==rat(r['minimal_feasible_dyadic_probability']) and rat(ar['original_exact_probability_A'])==L)
    ck('error_family_quality_endpoint_proof',all(pd*av+(1-pd)*bv>=k and av>=k for av,bv,k in zip(qa,qb,kappa)))
    ck('root_established_flags',r['same_first_action_and_public_reach'] is True and r['all_error_rate_family_quality_feasible'] is True and r['existing_controller_matches_continuous_and_dyadic_boundary'] is True)
    ev=dict(domain=domain,context=context,columns=2,L=pair(L),U=pair(U),p64=pair(pd),threshold=threshold,rounding=pair(pd-L),profiles={})
    for profile,(alpha,beta,cubic,dt) in PROFILES.items():
        pr=r['profiles'][profile];reported={g['public_key_sha256']:g for g in pr['groups']}
        ck('group_namespace',len(reported)==len(pr['groups'])==len(ga) and set(reported)=={hashlib.sha256(bytes.fromhex(g)).hexdigest() for g in ga})
        weighted_bound=F();strict=0;derivatives=[]
        for g,(reach,ta,sa) in ga.items():
            tb,sb=gb[g][1:];ma,mb,aa,bb=ta/reach,tb/reach,sa/reach,sb/reach
            ck('moments_domain',0<=ma<=1 and ma*ma<=aa<=ma and 0<=mb<=1 and mb*mb<=bb<=mb)
            dm,ds=ma-mb,aa-bb;d0=dm-alpha*ds+2*alpha*dm*mb;d1=dm-alpha*ds+2*alpha*dm*ma
            ck('affine_derivative_slope',d1-d0==2*alpha*dm*dm>=0);ck('all_p_nonincreasing',d1<=0)
            strict+=d1<0;bound=max(abs(d0),abs(d1));weighted_bound+=reach*bound
            gid=hashlib.sha256(bytes.fromhex(g)).hexdigest()
            exact=dict(public_key_sha256=gid,reach=pair(reach),mean_A=pair(ma),mean_B=pair(mb),second_A=pair(aa),second_B=pair(bb),rhs_derivative_at_zero=pair(d0),rhs_derivative_at_one=pair(d1),rhs_derivative_abs_bound=pair(bound))
            ck('every_group_field',reported[gid]==exact);groups_checked+=1;derivatives.append(d1)
        ck('strict_positive_reach_group',strict>0)
        q=1/(1+dt*beta);lip=q*q*(1+2*alpha)*weighted_bound;gap=lip*(pd-L)
        ck('q_lipschitz',rat(pr['inverse_lipschitz'])==q and rat(pr['root_probability_lipschitz_bound'])==lip)
        ck('valid_optimality_gap',rat(pr['candidate_rounding_expression'])==gap==rat(pr['continuous_optimum_minus_dyadic_value_upper_bound']))
        ck('all_profile_guards',all(pr[k] is True for k in ('all_child_rhs_nonincreasing','some_positive_reach_group_uniformly_strict','strict_decrease_both_declared_filtrations_established','frozen_controller_dyadic_optimum_established')))
        totals[domain,profile]+=gap/8
        ev['profiles'][profile]=dict(groups=len(ga),strict_groups=strict,lipschitz=pair(lip),gap=pair(gap),decimal_gap=dec(gap),max_derivative_at_one=pair(max(derivatives)))
    root_evidence.append(ev)
ck('6double10single',double==6 and len(root_evidence)==16)
cohorts={(r['domain'],r['profile'],r['evaluator_information']):r for r in res['cohort_bounds']}
ck('12cohort_bounds',len(cohorts)==len(res['cohort_bounds'])==12);cohort_evidence=[]
for key,row in sorted(cohorts.items()):
    domain,profile,vis=key
    def mean_endpoint(scenario,side):
        return sum((rat(previous[domain,i,scenario,vis,profile]['value'][side]) for i in range(8)),F())/8
    lo=mean_endpoint('all_preaction_errors_A',0);hi=mean_endpoint('successful_uniform_word',1)
    gain=lo-mean_endpoint('incumbent',1);gap=totals[domain,profile]
    ck('cohort_all_error_family',row['value_enclosure_for_any_input_conditional_error_rates']==[pair(lo),pair(hi)] and 0<=lo<=hi<=1)
    ck('positive_saved_gain',rat(row['gain_lower_bound_same_profile_incumbent'])==gain>0)
    ck('cohort_gap_average_once',rat(row['candidate_rounding_expression'])==gap==rat(row['cohort_continuous_to_dyadic_optimality_gap_upper_bound']))
    ck('cohort_established_guards',row['optimality_gap_established'] is True and row['all_error_rates_bound_established'] is True)
    cohort_evidence.append(dict(domain=domain,profile=profile,information=vis,all_error_rate_value_interval=[pair(lo),pair(hi)],gain_lower=pair(gain),decimal_gain_lower=dec(gain),family_rounding_gap=pair(gap),decimal_family_rounding_gap=dec(gap)))
ck('overall_established',res['complete'] is True and res['all_declared_monotonicity_conditions_established'] is True)
ck('information_kernel_contract',res['preaction_outcome_preserves_future_action_and_physical_kernels_required'] is True and res['same_declared_evaluator_filtration_required'] is True and res['additional_error_status_or_word_disclosure_allowed'] is False)
ck('no_cost_global_NN_overclaim',res['extra_source_cost_or_utility_time_included'] is False and res['new_model_codec_optimizer_exp_log_random_or_recursive_inverse_calls']==0 and res['general_global_policy_optimum_or_shared_NN_claimed'] is False and res['new_controller_or_checkpoint_installed'] is False)
for row in READS:ck('all_originals_unchanged_after',identity(Path(row['path']).read_bytes())=={k:row[k] for k in ('bytes','sha256','git_blob')})
report=dict(schema='hepta.independent.recursive-mixture-monotonic.actual-peer.v1',passed=True,
 checks=sum(C.values()),check_categories=dict(C),actual_originals=[dict(name=n,**identity(b)) for n,b in sorted(raw.items())],
 actual_bytes=sum(map(len,raw.values())),input_reads=READS,sixteen_root_evidence=root_evidence,
 profile_group_rows_verified=groups_checked,cohort_bounds=cohort_evidence,saved_receipt=receipt,
 root_reported_normal_terminal=dict(chunk='a0d56a',exit_code=0,stdout=dict(complete=True,established=True,roots=16,two_column_roots=6,files=5,checks=56312),independently_observed_here=False),
 previous_recursive_actual_peer='1139a6a76bfae0f14d59952afaeb7155415598e4',
 reader_history=[dict(stage='exploratory_schema_print',error='KeyError: roots',cause='controller.domains[domain] directly maps full root keys, with no extra roots member',corrected_before_formal_reader=True,original_bytes_changed=False,scientific_source_executed=False)],
 scope=dict(saved_bytes_and_finite_fraction_only=True,original_producer_import_or_execution=False,new_profile_evaluation_or_inverse=False,
 DP_LP_optimizer=False,controller_model_codec=False,sampling_exp_log_AST_remote_ref=False,
 original_tree_quality_from_saved_records_not_media_rescoring=True,singleton_optimality_only_within_single_column_family=True,
 two_column_optimality_not_shared_NN_or_global_policy=True))
b=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode();(OUT/'REPORT.json').write_bytes(b)
print(json.dumps(dict(passed=True,checks=report['checks'],roots=16,double_roots=double,group_rows=groups_checked,actual_bytes=report['actual_bytes'],report=identity(b)),sort_keys=True))
