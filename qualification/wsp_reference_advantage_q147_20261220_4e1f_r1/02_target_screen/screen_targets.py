#!/usr/bin/env python3
"""One fixed exact necessary-bound screen; no parameter/policy construction."""
import argparse,gzip,hashlib,importlib.util,json,os,platform,resource,signal,sys,time,traceback
from datetime import datetime,timezone
from fractions import Fraction as F
from pathlib import Path
PROTOCOL_SHA='5e9d9c1d2b482bf684a6c1e4515a8f16f8688f46d9b82647484d276b713b1d0c'
BETA=(0,0,0,0,-1,1)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p):
    b=Path(p).read_bytes();return json.loads(gzip.decompress(b) if str(p).endswith('.gz') else b)
def encode(z):
    if isinstance(z,F):return str(z)
    raise TypeError(type(z).__name__)
def write(p,x,gz=False):
    b=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=None if gz else 2,default=encode)+'\n').encode()
    if gz:b=gzip.compress(b,mtime=0)
    with Path(p).open('xb') as f:f.write(b)
    return {'bytes':len(b),'sha256':sha(b)}
def arr(np,p,keys):
    with np.load(p,allow_pickle=False) as z:return {k:z[k].copy() for k in keys}
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def positive_path(law,actions,root,goal,offset,groups,gid):
    good=[False]*law['n'];good[goal]=True
    for i in range(goal-1,-1,-1):
        if groups[offset+i]==gid or actions[i] in (0,4,5):continue
        good[i]=any(p>0 and good[ch] for p,ch,_ in law['edges'][i][actions[i]])
    need(good[root],'Saved first-entry witness has no positive original path')
    path=[];i=root;prob=F(1)
    while i!=goal:
        a=actions[i];need(a in (1,2,3),'Path unexpectedly terminates')
        options=[(ch,k,p,fee) for k,(p,ch,fee) in enumerate(law['edges'][i][a]) if p>0 and good[ch]]
        ch,k,p,fee=min(options,key=lambda x:(x[0],x[1]));prob*=p
        path.append({'state':i,'group':groups[offset+i],'action':a,'edge_index':k,'child':ch,'probability':p,'fee':fee});i=ch
        need(len(path)<=6,'Path exceeds fixed clock')
    return path,prob
def timeout(_s,_f):raise TimeoutError('Frozen 60-second screen wall limit')
def scientific(args,wall0,cpu0):
    public=Path(__file__).resolve().parent;out=public.parent/'private';roots={'r3':Path(args.r3_root),'diagnostic':Path(args.diagnostic_root)}
    raw=(public/'PROTOCOL.json').read_bytes();need(sha(raw)==PROTOCOL_SHA,'Protocol identity');protocol=json.loads(raw)
    freeze=read(public/'SOURCE_FREEZE.json')
    for n,pin in freeze['files'].items():need(sha((public/n).read_bytes())==pin['sha256'],'Frozen source changed: '+n)
    raw=(public/'INPUT_MANIFEST.json').read_bytes();need(sha(raw)==protocol['input_manifest_sha256'],'Manifest identity');manifest=json.loads(raw)
    for pin in manifest['files']:
        raw=(roots[pin['root']]/pin['path']).read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'Input identity: '+pin['path'])
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    import numpy as np
    need(np.__version__==protocol['numpy_version'] and platform.python_version()==protocol['python_version'],'Decoder profile mismatch')
    sys.path.insert(0,str(public));jc=module('screen_compiler',public/'compiler.py');core=module('screen_core',public/'frozen_value_core.py')
    r3=roots['r3'];diagnostic=roots['diagnostic'];p=jc.load_problem(r3/'precheck_recompiled')
    old_result=read(r3/'RESULT.json');model=read(r3/'candidate/CANDIDATE_FROZEN_PRIVATE.json.gz');theta=list(map(jc.frac,jc.head(model)))
    parent=list(map(jc.frac,p['parent']));reference=list(map(jc.frac,p['reference']))
    nref=sum(((a-b)**2 for a,b in zip(reference,parent)),F(0));nbase=sum(((a-b)**2 for a,b in zip(theta,parent)),F(0))
    need(nref==F(old_result['reference_head_norm_squared_exact']) and nbase==F(old_result['candidate_head_norm_squared_exact']),'Parent/reference/R3 head identity')
    need(nbase<=nref<=jc.HEAD_RADIUS_SQUARED and old_result['exact_check']['primal_pass'],'Baseline caps/exact check')
    bnorm=sum(((a-b)**2 for a,b in zip(theta[147:],parent[147:])),F(0));radius2=nref-bnorm;need(radius2>0,'No Q147 radius')
    choices=read(diagnostic/'private/GROUP_OPPORTUNITIES.private.json.gz')['groups']
    groups=[None]*13452;gmap={}
    for g in choices:
        gmap[g['group']]=g
        for j in g['members']:need(groups[j] is None,'Overlapping groups');groups[j]=g['group']
    need(all(g is not None for g in groups) and len(gmap)==8202,'Incomplete groups')
    centers={int(g['group']):(i,g) for i,g in enumerate(p['centers'])};need(set(centers)==set(gmap),'Compiler group identity')
    prior=read(r3/'inputs/base/results/design33/PRE_SOLVER_RECEIPT.json');worlds=[];offset=0
    for wi,item in enumerate(prior['inputs']):
        short=f"{item['phase']}_{item['index']:02d}";world=read(r3/f'inputs/base/private/worlds/{short}_inputs.json.gz')
        forward=arr(np,r3/f'replay/{wi:02d}_{short}_forward.npz',('q','actions'));n=len(world['states'])
        need(forward['q'].shape==(n,6) and forward['actions'].shape==(n,),'Saved R3 forward shape')
        worlds.append({'world':world,'forward':forward,'offset':offset,'n':n});offset+=n
    need(offset==13452 and len(worlds)==33,'World scope')
    cost={'Actor_calls':0,'optimizer_calls':0,'new_policy_value_passes':0,'new_parameter_candidates':0,'new_worlds':0,'target_pairs_screened':0,'local_comparison_bounds':0,'positive_paths_checked':0}
    law_cache={};terms_cache={}
    def terms(gid):
        if gid not in terms_cache:
            gi,c=centers[gid];h=list(map(jc.frac,p['H'][gi]));d=dot(h,[a-b for a,b in zip(theta[147:],reference[147:])]);need(abs(d)<=jc.RHO,'R3 fixed Belief trust')
            z=jc.decode_interval(c['interval']);err=z['eps0']+jc.RHO*z['eps1']+jc.CURVATURE_REMAINDER*d*d;mean=z['t_mid']+z['g_mid']*d
            terms_cache[gid]=(gi,c,h,d,err,mean,[dot(h,parent[49*j:49*(j+1)]) for j in range(3)],[dot(h,theta[49*j:49*(j+1)]) for j in range(3)],dot(h,h))
        return terms_cache[gid]
    def comparison(gid,w,u,kind):
        gi,c,h,d,err,mean,qp,q0,hnorm2=terms(gid);beta=BETA[w]-BETA[u]
        lower=beta*mean-abs(beta)*err;pd=(qp[w-1] if w in (1,2,3) else F(0))-(qp[u-1] if u in (1,2,3) else F(0))
        bd=(q0[w-1] if w in (1,2,3) else F(0))-(q0[u-1] if u in (1,2,3) else F(0))
        rhs=jc.MARGIN-lower-pd;n2=(int(w in (1,2,3))+int(u in (1,2,3)))*hnorm2
        violation=max(F(0),jc.MARGIN-lower-bd);reason=None
        if n2==0 and rhs>0:reason='fixed_terminal_comparison_cannot_reach_required_margin'
        elif n2>0 and rhs>0 and rhs*rhs>radius2*n2:reason='individual_halfspace_disjoint_from_Q_norm_ball'
        lb=None if n2==0 and violation>0 else violation*violation/n2 if n2 else F(0)
        cost['local_comparison_bounds']+=1
        return {'group':gid,'group_index':gi,'witness':w,'unsafe':u,'beta':beta,'margin':str(jc.MARGIN),'origin':kind,'rhs_centered_parent_exact':rhs,'coefficient_norm_squared_exact':n2,'positive_R3_violation_exact':violation,'required_change_lower_bound_squared_exact':lb,'necessary_bound_failure':reason,'ball_support_squared_slack_exact':radius2*n2-rhs*rhs if rhs>0 else None}
    screens=[]
    for group in choices:
        gid=int(group['group'])
        for option in group['options']:
            witnesses=[w for w in option['strict_member_law_witnesses'] if w['reference_first_group_entry']]
            if not witnesses:continue
            witness=min(witnesses,key=lambda w:(int(w['world']),w['law'],int(w['state'])))
            wi,name,state=int(witness['world']),witness['law'],int(witness['state']);wd=worlds[wi];world=wd['world'];actions=list(map(int,wd['forward']['actions']))
            need(groups[wd['offset']+state]==gid and F(witness['advantage_exact'])>0,'Witness identity')
            act=int(option['action']);need(act in group['common_safe_actions'] and act!=group['reference_action'],'Invalid strict target')
            key=(wi,name)
            if key not in law_cache:law_cache[key]=core.prepare_law(world['raw_laws'][name],world['states'],world['masks'],cost)
            path,probability=positive_path(law_cache[key],actions,int(world['root']),state,wd['offset'],groups,gid);cost['positive_paths_checked']+=1
            protected=[];seen=set()
            for edge in path:
                pg=int(edge['group']);need(pg!=gid and edge['action']==gmap[pg]['reference_action'],'Protected prefix identity')
                if pg not in seen:protected.append((pg,int(edge['action'])));seen.add(pg)
            definitions=[(gid,act,'target')]+[(pg,pa,'protected_prefix') for pg,pa in protected]
            comparisons=[]
            for cg,win,kind in definitions:
                _,center=centers[cg]
                comparisons.extend(comparison(cg,win,int(u),kind) for u in center['legal'] if int(u)!=win)
            rejected=[j for j,row in enumerate(comparisons) if row['necessary_bound_failure']]
            finite=[row['required_change_lower_bound_squared_exact'] for row in comparisons if row['required_change_lower_bound_squared_exact'] is not None]
            lb=max(finite,default=F(0));scores=list(map(jc.frac,wd['forward']['q'][state]));legal=centers[gid][1]['legal'];gap=max(scores[int(u)]-scores[act] for u in legal)
            screen={'group':gid,'action':act,'group_index':centers[gid][0],'first_entry_witness':witness,'world_phase':prior['inputs'][wi]['phase'],'world_index':prior['inputs'][wi]['index'],'root':int(world['root']),'path':path,'positive_path_probability_exact':probability,'protected_group_winners':protected,'extra_comparisons':comparisons,'rejected_comparison_indices':rejected,'passes_individual_necessary_bounds':not rejected,'maximum_required_change_lower_bound_squared_exact':lb,'saved_original_Actor_target_gap_exact':gap}
            screens.append(screen);cost['target_pairs_screened']+=1
    need(len(screens)==114 and len({(r['group'],r['action']) for r in screens})==114,'Target domain changed')
    eligible=[r for r in screens if r['passes_individual_necessary_bounds']]
    eligible.sort(key=lambda r:(r['maximum_required_change_lower_bound_squared_exact'],r['saved_original_Actor_target_gap_exact'],r['group'],r['action']))
    records=write(out/'ALL_114_SCREEN_ROWS.private.json.gz',{'schema':'hepta.q147-value-screen.rows.v1','rows':screens},True)
    selected=None;selected_identity=None
    if eligible:
        selected=eligible[0]
        selected_identity=write(out/'UNIQUE_SELECTED_TARGET.private.json',{'schema':'hepta.q147-value-screen.selected.v1','protocol_sha256':PROTOCOL_SHA,'fixed_Belief':'R3','R3_checkpoint_sha256':old_result['candidate_freeze']['sha256'],'total_head_cap_squared_exact':nref,'fixed_Belief_norm_squared_exact':bnorm,'Q_radius_squared_exact':radius2,'selected':selected})
    failures={}
    for r in screens:
        for reason in sorted({x['necessary_bound_failure'] for x in r['extra_comparisons'] if x['necessary_bound_failure']}):failures[reason]=failures.get(reason,0)+1
    for pin in manifest['files']:need(sha((roots[pin['root']]/pin['path']).read_bytes())==pin['sha256'],'Input mutated')
    for n,pin in freeze['files'].items():need(sha((public/n).read_bytes())==pin['sha256'],'Source mutated')
    result={'schema':'hepta.q147-value-screen.result.v1','status':'UNIQUE_TARGET_SELECTED_NECESSARY_BOUNDS_ONLY' if selected else 'NO_TARGET_PASSED_THIS_FIXED_NECESSARY_SCREEN','protocol_sha256':PROTOCOL_SHA,'source_freeze_sha256':sha((public/'SOURCE_FREEZE.json').read_bytes()),'input_manifest_sha256':protocol['input_manifest_sha256'],'targets_screened':114,'targets_passing_individual_necessary_bounds':len(eligible),'targets_rejected':114-len(eligible),'rejection_reason_target_counts':failures,'selected_target_private_identity':selected_identity,'all_rows_private_identity':records,'selected_lower_bound_step_squared_exact':None if selected is None else selected['maximum_required_change_lower_bound_squared_exact'],'selected_saved_Actor_gap_exact':None if selected is None else selected['saved_original_Actor_target_gap_exact'],'Q_radius_squared_exact':radius2,'head_cap_squared_exact':nref,'R3_head_norm_squared_exact':nbase,'fixed_Belief_is_R3_not_reference':True,'global_feasibility_or_quality_claimed':False,'input_and_source_unchanged':True,'cost':cost,'runtime':{'wall_seconds':time.perf_counter()-wall0,'cpu_seconds':time.process_time()-cpu0,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scientific_screens':1,'numpy_version':np.__version__,'cpu_affinity':sorted(os.sched_getaffinity(0))},'history':{'prior_SLSQP_calls_not_erased':1,'prior_R3_Actor_calls_not_erased':13452,'prior_R3_DAG_passes_not_erased':66,'prior_R1_R2_resource_failures_preserved':True},'limitation':'Necessary bounds concern this exact fixed-Belief, strengthened-target/protected-path, reference-head-cap inner design. Passing is not global feasibility; rejecting is not a theorem about all weight edits or alternative paths. No target fallback.'}
    write(public/'RESULT.json',result);return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--r3-root',required=True);p.add_argument('--diagnostic-root',required=True);args=p.parse_args();wall0,cpu0=time.perf_counter(),time.process_time()
    out=Path(__file__).resolve().parent.parent/'private';out.mkdir(exist_ok=True)
    write(out/'RUN_STARTED.private.json',{'utc':datetime.now(timezone.utc).isoformat(),'pid':os.getpid(),'one_start':True});signal.signal(signal.SIGALRM,timeout);signal.alarm(60)
    try:
        result=scientific(args,wall0,cpu0);print(json.dumps(result,indent=2,default=str))
    except BaseException as exc:
        write(out/'FAILURE.private.json',{'error':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),'wall_seconds':time.perf_counter()-wall0,'automatic_retry':False});raise
    finally:signal.alarm(0)
if __name__=='__main__':main()
