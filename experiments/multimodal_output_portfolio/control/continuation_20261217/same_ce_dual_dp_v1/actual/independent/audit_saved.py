"""Saved-data audit; no scientific imports or function execution."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'same_ce_dual_dp_v1'
P = ROOT / 'actual_local_one'
checks = []
def ck(name, ok):
    if not ok:
        raise AssertionError(name)
    checks.append({'name': name, 'passed': True})
def sha(b):
    return hashlib.sha256(b).hexdigest()
def git(b):
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(b):
    return {'bytes': len(b), 'sha256': sha(b), 'git_blob': git(b)}
def unique(pairs):
    x = {}
    for k, v in pairs:
        if k in x:
            raise ValueError('duplicate key')
        x[k] = v
    return x
def parse(b):
    return json.loads(b, object_pairs_hook=unique)
def rat(p):
    if type(p) is not list or len(p) != 2:
        raise TypeError('rational pair')
    a, b = map(int, p)
    if list(map(str, (a, b))) != p or b <= 0:
        raise ValueError('canonical rational pair')
    return F(a, b)
def endpoint(p):
    if set(p) != {'numerator', 'denominator'}:
        raise TypeError('CE endpoint object')
    return rat([p['numerator'], p['denominator']])
def pair(x):
    return [str(x.numerator), str(x.denominator)]
def display(x, places=15):
    v = abs(x.numerator) * 10 ** places // x.denominator
    return ('-' if x < 0 else '') + str(v // 10 ** places) + '.' + str(v % 10 ** places).zfill(places)

raw = {q.name: q.read_bytes() for q in P.iterdir() if q.is_file()}
manifest = parse(raw['ARTIFACT_MANIFEST.json'])
pins = {r['name']: r for r in manifest['files']}
ck('13 manifest entries plus self14', len(pins) == len(manifest['files']) == 13 and set(raw) == set(pins) | {'ARTIFACT_MANIFEST.json'})
for name, pin in pins.items():
    b = raw[name]
    ck('bytes '+name, len(b) == pin['bytes'])
    ck('SHA '+name, sha(b) == pin['sha256'])
    ck('Git '+name, git(b) == pin['computed_git_object'])
ck('manifest total', sum(len(raw[n]) for n in pins) == manifest['total_before_manifest'])
ck('all14 bytes', sum(map(len, raw.values())) == 1285835)
expected = {
 'source.original.py':'3b0171e0e2e7536327334c4da1776d69988c61f4',
 'input.original.json':'c62fe40373b6dd983e73793d1b15dd303e6ebcc2',
 'mapping.original.json':'65a2eaf2c33de1966550cf7c0e3637001e1339d6',
 'interval_core.original.py':'e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40',
 'baseline_interval.original.json':'ea858d5db9ee87d40e69c72cdadef427bd39c784'}
for name, wanted in expected.items():
    ck('frozen '+name, git(raw[name]) == wanted)
data = {n: parse(b) for n,b in raw.items() if n.endswith('.json')}
mapping, spec = data['mapping.original.json'], data['input.original.json']
admission, cache_data = data['ADMISSION.json'], data['EXP_INTERVALS.json']
old, replay = data['baseline_interval.original.json'], data['BASELINE_REPLAY.json']
zero, final = data['ZERO_CERTIFICATES.json'], data['FINAL_CERTIFICATES.json']
result, receipt = data['RESULT.json'], data['RECEIPT.json']
launch_raw = (ROOT / 'ROOT_ACTUAL_LAUNCH.json').read_bytes()
launch = parse(launch_raw)
ck('actual argv', launch['argv'][:2] == ['python3','-B'] and len(launch['argv']) == 8)
ck('actual SHA args', launch['argv'][3] == sha(raw['source.original.py']) and launch['argv'][5] == sha(raw['input.original.json']))
ck('actual output path', launch['argv'][-1] == str(P))
ck('no invented outer watchdog', launch['external_watchdog_enforced'] is False and receipt['external_watchdog_enforced'] is False and receipt['self_hard_exit_seconds'] == 175)
ck('source input pair', spec['source_sha256'] == sha(raw['source.original.py']))
ck('cache dimensions', len(cache_data['rows']) == 408 and cache_data['grid_bits'] == 192 and cache_data['core_sha256'] == sha(raw['interval_core.original.py']))
GRID = 1 << 192
cache = {}
for i,v in enumerate(cache_data['rows']):
    reward = v['reward_q32_raw']
    ck('unique cache '+str(i), reward not in cache)
    lo, hi = int(v['lower_grid_integer']), int(v['upper_grid_integer'])
    ck('positive ordered cache '+str(i), 0 < lo <= hi <= GRID)
    cache[reward] = (F(lo,GRID),F(hi,GRID))
rewards = sorted({v['reward_q32_raw'] for v in mapping['leaves']})
ck('exact reward order', list(cache) == rewards and len(rewards) == 408)
center = F(mapping['center_q32_raw'],1 << 32)
ck('same center', mapping['center_q32_raw'] == cache_data['center_q32_raw'] == 2662452046 and center == endpoint(old['center']))
ck('zero exponent identity', cache[rewards[0]] == (F(1),F(1)))
ck('exponent range', rewards[0] == mapping['center_q32_raw'] and rewards[-1]-rewards[0] == 833634973 and F(833634973,1 << 32) < F(1,2))
lower, upper = [F(0)]*360, [F(0)]*360
for leaf in mapping['leaves']:
    lo,hi = cache[leaf['reward_q32_raw']]
    j,chance = leaf['variable'],rat(leaf['chance'])
    lower[j] += chance*lo
    upper[j] += chance*hi
x0 = list(map(rat,mapping['baseline_occupancy']))
atoms=[]
for i,leaf in enumerate(mapping['leaves']):
    count=x0[leaf['variable']]*rat(leaf['chance'])*1024
    ck('same original leaf count '+str(i),count.denominator==1 and count>0)
    atoms.append({'count':int(count),'reward_q32_raw':leaf['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
strict_bytes=json.dumps({'eta_f64_bits':'3ff0000000000000','atoms':atoms},sort_keys=True,separators=(',',':')).encode()
ck('original584 input identity',len(atoms)==584 and sum(a['count'] for a in atoms)==8192 and sha(strict_bytes)==old['input_sha256']==admission['input_members']['train_candidate/interval_input.json']['sha256'])
pl = sum((v*x for v,x in zip(lower,x0)),F())/8
pu = sum((v*x for v,x in zip(upper,x0)),F())/8
ck('baseline partition lower', pl == endpoint(old['partition_interval']['lower']) == rat(replay['partition'][0]))
ck('baseline partition upper', pu == endpoint(old['partition_interval']['upper']) == rat(replay['partition'][1]))
for i,k in enumerate(('lower','upper')):
    ck('baseline CE '+k, endpoint(old['ce_interval'][k]) == rat(replay['CE'][i]))
ck('old provenance remains limited', old['input_provenance_verified'] is False and old['population_error_bound'] is None)
fraw = (HERE.parent/'feature_policy_lp_control_v1'/'FEATURE_RAW_MATRIX.json').read_bytes()
ck('independent feature matrix', git(fraw) == '6ac5ddb9c48a6a62870afe7edf0d375ca18a0473')
feature = parse(fraw)
DOMAINS = ('public_history','actor_feature')
matrices = {'public_history':mapping,'actor_feature':feature}
blocks = {}
def dot(terms,x):
    return sum((rat([a,b])*x[j] for j,a,b in terms),F())
floors = parse(spec['embedded_originals']['run_bound'])['generator_continuation']['quality_floors']
recovery = parse(spec['embedded_originals']['recovery_quality'])
ck('original32 floor unchanged', floors == recovery['fixed_floors'])
for domain,m in matrices.items():
    for kind,rs in (('E',m['equalities']),('F',m['greater_equal_inequalities'])):
        for i,rr in enumerate(rs):
            ck('one-context row '+domain+kind+str(i), len({j//45 for j,_,_ in rr['terms']})==1)
    for c in range(8):
        eq,ge = [],[]
        for source,dest in ((m['equalities'],eq),(m['greater_equal_inequalities'],ge)):
            for rr in source:
                contexts = {j//45 for j,_,_ in rr['terms']}
                if contexts != {c}:
                    continue
                dest.append({**rr,'terms':[[j-45*c,a,b] for j,a,b in rr['terms']]})
        ck('block shape '+domain+str(c), len(eq)==(14 if domain=='public_history' else 29) and len(ge)==49)
        blocks[domain,c] = (eq,ge)
        base = x0[45*c:45*c+45]
        for i,rr in enumerate(eq):
            ck('baseline E '+domain+str(c)+':'+str(i), dot(rr['terms'],base)==rat(rr['rhs']))
        for i,rr in enumerate(ge):
            ck('baseline F '+domain+str(c)+':'+str(i), dot(rr['terms'],base)>=rat(rr['rhs']))
            if rr['kind']=='quality':
                mode=rr['modality']
                ck('original kappa '+domain+str(c)+str(mode), rr['rhs']==floors['rows'][c]['policy_law_quality_floor'][mode])
                ck('baseline mean '+domain+str(c)+str(mode), dot(rr['terms'],base)==rat(recovery['candidate']['contexts'][c]['policy_weighted_quality'][mode]))

cert_summary = []
def verify_cert(stage,domain,c,cert):
    tag=stage+':'+domain+':'+str(c)
    eq,ge=blocks[domain,c]
    ck('cert identity '+tag, cert['domain']==domain and cert['context']==c and cert['neural_realization'] is None)
    ys=list(map(rat,cert['equal_y'])); mus=list(map(rat,cert['greater_lambda']))
    lam=list(map(rat,cert['quality_lambda']))
    ck('cert dimensions '+tag, len(ys)==len(eq) and len(mus)==len(ge) and len(lam)==4)
    ck('quality multipliers '+tag, lam[0]==0 and all(0<=v<=65536 for v in lam))
    cols=[F(0)]*45; obj=F()
    for kind,rs,weights in (('E',eq,ys),('F',ge,mus)):
        for i,(rr,w) in enumerate(zip(rs,weights)):
            if kind=='F':
                ck('nonnegative dual '+tag+':'+str(i),w>=0)
            obj+=rat(rr['rhs'])*w
            for j,a,b in rr['terms']:
                cols[j]+=rat([a,b])*w
            if rr['kind']=='quality':
                ck('quality lambda row '+tag+':'+str(i),w==lam[rr['modality']])
    for j in range(45):
        ck('dual exact column '+tag+':'+str(j),cols[j]==lower[45*c+j])
    ck('dual exact objective '+tag,obj==rat(cert['value']))
    menus=cert['relaxed_D16_counts']; x=[]
    ck('nine witness menus '+tag,len(menus)==9)
    for h,ks in enumerate(menus):
        ck('witness count domain '+tag+':'+str(h),len(ks)==5 and all(type(v)is int for v in ks) and min(ks)==1 and max(ks)==12 and sum(ks)==16)
        reach=F(1) if h==0 else F(menus[0][(h-1)//2],32)
        x.extend(reach*F(v,16) for v in ks)
    for i,rr in enumerate(eq):
        ck('witness E '+tag+':'+str(i),dot(rr['terms'],x)==rat(rr['rhs']))
    means=[F()]*4; residual=[F()]*4
    for i,rr in enumerate(ge):
        if rr['kind']=='minmass':
            ck('witness minmass '+tag+':'+str(i),dot(rr['terms'],x)>=rat(rr['rhs']))
        else:
            mode=rr['modality']; means[mode]=dot(rr['terms'],x); residual[mode]=means[mode]-rat(rr['rhs'])
    ck('witness means '+tag,list(map(pair,means))==cert['witness_quality_means'])
    ck('witness residuals '+tag,list(map(pair,residual))==cert['witness_floor_residuals'])
    feasible=all(v>=0 for v in residual)
    ck('witness floor flag '+tag,feasible==cert['witness_satisfies_this_context_four_floors'])
    lo=sum((lower[45*c+j]*x[j] for j in range(45)),F())
    hi=sum((upper[45*c+j]*x[j] for j in range(45)),F())
    ck('witness cost interval '+tag,[pair(lo),pair(hi)]==cert['witness_cost_interval'])
    ck('modified primal dual equality '+tag,lo-sum((l*r for l,r in zip(lam,residual)),F())==obj)
    baseline=sum((lower[45*c+j]*x0[45*c+j] for j in range(45)),F())
    ck('valid lower versus feasible incumbent '+tag,obj<=baseline)
    minima=list(map(rat,cert['node_minima']))
    for i,rr in enumerate(eq):
        if rr['kind']=='flow':
            node={j//5 for j,a,b in rr['terms'] if rat([a,b])==1}
            ck('saved flow value '+tag+':'+str(i),len(node)==1 and ys[i]==minima[next(iter(node))])
    cert_summary.append({'stage':stage,'domain':domain,'context':c,'lambda':cert['quality_lambda'],
      'dual_value':pair(obj),'witness_cost_interval':[pair(lo),pair(hi)],'witness_floor_residuals':list(map(pair,residual)),
      'witness_all_floors':feasible,'original_lower_cost_minus_dual':pair(lo-obj),
      'root_counts':menus[0],'claimed_NN_realization':None})

for stage,container in (('zero',zero),('final',final)):
    ck('two cert domains '+stage,set(container['certificates'])==set(DOMAINS))
    for domain in DOMAINS:
        ck('eight certs '+stage+domain,len(container['certificates'][domain])==8)
        for c,cert in enumerate(container['certificates'][domain]):
            verify_cert(stage,domain,c,cert)
            if stage=='zero':
                ck('zero lambda '+domain+str(c),list(map(rat,cert['quality_lambda']))==[F()]*4)

logs=[parse(line) for line in raw['SEARCH.jsonl'].splitlines()]
ck('1265 records',len(logs)==1+16+1248)
ck('search header',logs[0]['domains']==list(DOMAINS) and logs[0]['same_current_checkpoint']==spec['current_checkpoint_sha256'])
at=1; best={}; seen={}; improvements=[]
for domain in DOMAINS:
    for c in range(8):
        rr=logs[at]; at+=1; cert=zero['certificates'][domain][c]
        ck('zero search order '+domain+str(c),rr['stage']=='zero' and rr['domain']==domain and rr['context']==c)
        ck('zero search value '+domain+str(c),rr['value']==cert['value'] and rr['all_original_dual_columns_checked'] is True)
        best[domain,c]=(rat(cert['value']),[F()]*4,cert['witness_satisfies_this_context_four_floors'])
        seen[domain,c,tuple([F()]*4)]=(rat(cert['value']),cert['witness_satisfies_this_context_four_floors'])
grid=list(map(rat,spec['multiplier_grid']))
ck('fixed grid26',grid==[F()]+[F(1,1 << -k) if k<0 else F(1 << k) for k in range(-8,17)])
for domain in DOMAINS:
    for c in range(8):
        for mode in (1,2,3):
            start=list(best[domain,c][1])
            for gi,g in enumerate(grid):
                rr=logs[at]; at+=1; tag=str(at-1)
                lam=list(start);lam[mode]=g
                ck('trial frozen order '+tag,(rr['stage'],rr['domain'],rr['context'],rr['modality'],rr['grid_index'])==('finite_grid',domain,c,mode,gi))
                ck('trial lambda '+tag,list(map(rat,rr['lambda']))==lam)
                value=rat(rr['dual_cost_lower']); flag=rr['abstract_witness_quality_feasible']
                ck('trial schema flags '+tag,rr['original_sparse_dual_verified'] is True and type(flag)is bool)
                improved=value>best[domain,c][0]
                ck('saved strict selection '+tag,rr['strictly_improved_bound'] is improved)
                key=domain,c,tuple(lam)
                if key in seen:
                    ck('repeated saved input consistency '+tag,seen[key]==(value,flag))
                seen[key]=(value,flag)
                if improved:
                    best[domain,c]=(value,lam,flag)
                    improvements.append({'record':at-1,'domain':domain,'context':c,'lambda':list(map(pair,lam)),'value':pair(value)})
        cert=final['certificates'][domain][c]
        ck('final selected scalar '+domain+str(c),best[domain,c][0]==rat(cert['value']))
        ck('final selected lambda '+domain+str(c),best[domain,c][1]==list(map(rat,cert['quality_lambda'])))
        ck('final witness flag '+domain+str(c),best[domain,c][2]==cert['witness_satisfies_this_context_four_floors'])
        ck('result strongest scalar '+domain+str(c),result['strongest_completed_conditional_cost_bounds'][domain][c]==cert['value'])
ck('complete search consumed',at==len(logs))

bound_summary=[]
def verify_bound(stage,domain,record,values):
    tag=stage+':'+domain
    L=sum(values,F())/8
    ck('one global prior '+tag,L==rat(record['scaled_cost_lower']))
    ck('feasible incumbent cost '+tag,F(1,8192)<=L<=pl<=1)
    ll=rat(record['strict_log_lower']); up=center-ll
    ck('saved log endpoint grid '+tag,(ll*GRID).denominator==1 and ll<=0)
    ck('CE upper arithmetic '+tag,up==rat(record['same_Q32_CE_upper']))
    oldlo=endpoint(old['ce_interval']['lower'])
    ck('incumbent lower same '+tag,rat(record['actual677d_CE_lower'])==oldlo)
    ck('Q32 gain direction '+tag,up>=oldlo and up-oldlo==rat(record['NN_actor_only_Q32_gain_upper']))
    ck('two rounding errors '+tag,up-oldlo+F(1,1 << 32)==rat(record['unquantized_gain_upper_with_two_rounding_errors']))
    ck('no optimization adoption claim '+tag,record['optimality_claim'] is False and record['new_neural_policy_or_weights'] is None)
    bound_summary.append({'stage':stage,'domain':domain,'scaled_cost_lower':pair(L),'CE_upper':pair(up),'Q32_gain_upper':pair(up-oldlo),'display_truncated_CE_upper':display(up),'display_truncated_Q32_gain_upper':display(up-oldlo),'transcendental_endpoint_recomputed':False})

origins=[]
for domain in DOMAINS:
    zvals=[rat(c['value']) for c in zero['certificates'][domain]]
    ck('zero bound copies '+domain,zero['bounds'][domain]==result['zero_bounds'][domain])
    verify_bound('zero',domain,zero['bounds'][domain],zvals)
    vals=[]
    for c in range(8):
        own=rat(final['certificates'][domain][c]['value'])
        ck('nondecreasing verified value '+domain+str(c),own>=zvals[c])
        if domain=='actor_feature':
            other=rat(final['certificates']['public_history'][c]['value'])
            vals.append(max(own,other));origins.append('public' if other>own else 'native_feature')
        else:
            vals.append(own)
    verify_bound('final',domain,result['bounds'][domain],vals)
    ck('actual final tighter '+domain,rat(result['bounds'][domain]['same_Q32_CE_upper'])<=rat(zero['bounds'][domain]['same_Q32_CE_upper']))
ck('inheritance exact sources',origins==final['feature_bound_origins']==result['feature_bound_origins'])
ck('feature bound no weaker',rat(result['bounds']['actor_feature']['scaled_cost_lower'])>=rat(result['bounds']['public_history']['scaled_cost_lower']))
ck('complete status',result['status']==receipt['status']=='BOUNDED_DUAL_MENU_COMPLETE' and receipt['exit_code']==0)
ck('complete flags',result['finite_menu_complete'] and result['final_bounds_complete'] and not result['uncomputed_final_log_after_resource_stop'])
ck('exact schedule counts',result['finite_trials_completed']==1248 and result['completed_zero_roots']=={d:8 for d in DOMAINS})
for counters in (result['counters'],receipt['counters']):
    ck('actual primitive counts '+str(counters['wall_seconds']),counters['dp_calls']==1264 and counters['exp_calls']==408 and counters['log_calls']==7 and counters['interval_work']=={'exp_terms':407*40,'exp_squares':0,'log_terms':7*96})
    ck('actual finite budget '+str(counters['wall_seconds']),counters['work_units']==3362113<8000000 and counters['peak_DP_rational_bits']==259<512 and counters['CPU_seconds']<150 and counters['wall_seconds']<165 and counters['maxrss_bytes']==84987904)
ck('no global optimum claimed',result['global_continuous_optimum_computed'] is False and result['shared_NN_optimum_computed'] is False and result['production_adopted'] is False and result['new_neural_policy_or_checkpoint'] is None)
ck('actual reported model calls zero',result['model_codec_actor_optimizer_library_calls']==0 and result['dev_selection'] is False)
for name,b in raw.items():
    ck('unchanged after audit '+name,(P/name).read_bytes()==b)
ck('launch unchanged',(ROOT/'ROOT_ACTUAL_LAUNCH.json').read_bytes()==launch_raw)
ck('feature matrix unchanged',(HERE.parent/'feature_policy_lp_control_v1'/'FEATURE_RAW_MATRIX.json').read_bytes()==fraw)
source=Path(__file__).read_bytes()
report={'schema':'hepta.same-ce-dual-dp.independent-saved-data-audit.v1',
 'all_passed':True,'check_count':len(checks),'reader':ident(source),
 'originals':{n:ident(b) for n,b in sorted(raw.items())},
 'launch':{'identity':ident(launch_raw),'record':launch},
 'independent_feature_matrix':ident(fraw),'all14_bytes':sum(map(len,raw.values()))}
report.update(cache_rows=408,dual_certificates_verified=32,dual_columns_verified=32*45,
 full_sparse_certificate_scope='16 zero plus16 final only; intermediate trial multipliers not saved.',
 search_rows_verified=1265,finite_sequence_rows_verified=1248,
 search_scope='Frozen order/lambda/scalar comparisons and final state from saved records; no intermediate DP value recomputation.',
 strict_interval_scope='Saved exp/log endpoints only; original e51 proof/source binding relied on, no transcendental recomputation.',
 same_center=pair(center),baseline_partition=[pair(pl),pair(pu)],
 baseline_CE=[pair(endpoint(old['ce_interval'][k])) for k in ('lower','upper')],
 conditional_coefficients={'lower':list(map(pair,lower)),'upper':list(map(pair,upper))},
 certificates=cert_summary,bounds=bound_summary,saved_strict_improvements=improvements,
 actual_receipt_counters_prepublication=receipt['counters'],
 normal_terminal_scope='ROOT reported normal exit0; audit reads receipt/originals without a new process query.',
 transcendental_DP_optimizer_model_codec_AST_H_CI_calls=0,new_policy_or_weights=None,adoption=False,
 source_metadata_delta='Receipt outer180 replaced by self175/external_watchdog=false; actual3b017/inputc62fe versus preflight cb1ccd/9ce26.',
 reader_preexecution_correction='argv count corrected from draft9 to actual8 before this audit ran.')
def save(name,obj):
    b=(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
    if len(b)>4*1024*1024:
        raise ValueError('audit output cap')
    with (HERE/name).open('xb') as out:
        out.write(b)
    return ident(b)
rp=save('REPORT.json',report)
cp=save('CHECKS.json',{'schema':'hepta.same-ce-dual-dp.independent-checks.v1','all_passed':True,'count':len(checks),'checks':checks})
print(json.dumps({'all_passed':True,'checks':len(checks),'REPORT':rp,'CHECKS':cp,'bounds':bound_summary,'source':ident(source)},sort_keys=True))

