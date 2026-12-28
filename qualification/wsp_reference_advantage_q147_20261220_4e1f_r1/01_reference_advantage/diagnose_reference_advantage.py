#!/usr/bin/env python3
"""One fixed read-only exact-advantage diagnosis; no Actor/solver/new policy DP."""
import argparse,gzip,hashlib,importlib.util,json,os,platform,resource,signal,time,traceback
from collections import Counter
from datetime import datetime,timezone
from fractions import Fraction as F
from pathlib import Path
PROTOCOL_SHA='d0a7c65012d9e2c0d49db7bf22db953cc8594ca12f5b742a41504c735d96676d'
LAWS=('independent','learned')
TERMINAL=(0,4,5)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
    raw=Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)
def encode(x):
    if isinstance(x,F):return str(x)
    raise TypeError(type(x).__name__)
def write_new(path,value,compressed=False):
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,indent=None if compressed else 2,default=encode)+'\n').encode()
    if compressed:raw=gzip.compress(raw,mtime=0)
    with Path(path).open('xb') as f:f.write(raw)
    return {'bytes':len(raw),'sha256':sha(raw)}
def arrays(np,path,keys):
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in keys}
def action_q(law,V,i,a):
    if a in TERMINAL:return law['rewards'][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law['edges'][i][a]),F(0))
def reference_reach(law,actions,root,cost):
    n=law['n'];mass=[F(0)]*n;mass[root]=F(1);structural=[False]*n;structural[root]=True;exit_mass=F(0)
    for i,a in enumerate(actions):
        if a in TERMINAL:exit_mass+=mass[i];continue
        for p,ch,_ in law['edges'][i][a]:
            mass[ch]+=mass[i]*p
            if structural[i]:structural[ch]=True
    need(exit_mass==1,'Reference root probability does not terminate exactly')
    cost['reference_root_probability_passes']+=1
    return mass,structural,exit_mass
def safe_union_reach(law,common,root,cost):
    n=law['n'];positive=[False]*n;structural=[False]*n;positive[root]=structural[root]=True
    for i,actions in enumerate(common):
        for a in actions:
            if a in TERMINAL:continue
            for p,ch,_ in law['edges'][i][a]:
                if structural[i]:structural[ch]=True
                if positive[i] and p>0:positive[ch]=True
    cost['safe_union_support_passes']+=1
    return positive,structural
def first_group_entry(law,actions,root,global_groups,offset,gid,cost):
    reachable=[False]*law['n'];reachable[root]=True;entries=[]
    for i,a in enumerate(actions):
        if not reachable[i]:continue
        if global_groups[offset+i]==gid:entries.append(i);continue
        if a in TERMINAL:continue
        for p,ch,_ in law['edges'][i][a]:
            if p>0:reachable[ch]=True
    cost['reference_first_group_entry_support_passes']+=1
    return entries
def timeout(_signum,_frame):raise TimeoutError('Frozen 90-second diagnostic wall limit')
def compute(args,wall0,cpu0):
    out=Path(args.output);public=Path(__file__).resolve().parent;r3=Path(args.r3_root)
    protocol_raw=(public/'PROTOCOL.json').read_bytes();need(sha(protocol_raw)==PROTOCOL_SHA,'Protocol hash changed')
    protocol=json.loads(protocol_raw);freeze=read(public/'SOURCE_FREEZE.json')
    for name,pin in freeze['files'].items():
        raw=(public/name).read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'Source freeze mismatch: '+name)
    manifest_raw=(public/'INPUT_MANIFEST.json').read_bytes();need(sha(manifest_raw)==protocol['input_manifest_sha256'],'Input manifest changed')
    manifest=json.loads(manifest_raw)
    for pin in manifest['files']:
        rel=Path(pin['path']);need(not rel.is_absolute() and '..' not in rel.parts,'Invalid input path')
        raw=(r3/rel).read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'Input identity mismatch: '+str(rel))
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    permitted=sorted(os.sched_getaffinity(0));need(bool(permitted),'No permitted CPU');os.sched_setaffinity(0,{permitted[0]})
    import numpy as np
    need(np.__version__==protocol['numpy_version'] and platform.python_version()==protocol['python_version'],'Numeric decoder profile changed')
    spec=importlib.util.spec_from_file_location('frozen_value_core',public/'frozen_value_core.py')
    core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
    need(sha((public/'frozen_value_core.py').read_bytes())==protocol['frozen_evaluator_sha256'],'Original evaluator changed')
    base=r3/'inputs/base';prior=read(base/'results/design33/PRE_SOLVER_RECEIPT.json')
    choices=read(r3/'precheck_recompiled/REFERENCE_GROUP_CHOICES_PRIVATE.json')
    cached_safe=read(r3/'precheck_recompiled/REFERENCE_STATE_SAFE_SETS_PRIVATE.json.gz')
    rep=arrays(np,base/'diagnostics_v1/DESIGN_REPRESENTATIONS.npz',('hidden49','masks'))
    H,M=rep['hidden49'],rep['masks']
    need(H.shape==(13452,49) and M.shape==(13452,6) and np.isfinite(H).all(),'Representation extent/domain')
    need(H.dtype==np.dtype('float64') and M.dtype==np.dtype('bool'),'Representation dtype')
    need(len(choices)==8202 and len(cached_safe)==13452 and len(prior['inputs'])==33,'Design count changed')
    global_groups=[None]*13452;group_keys={};group_by_id={}
    for g in choices:
        gid=int(g['group']);members=list(map(int,g['members']));need(gid not in group_by_id and members,'Duplicate/empty group')
        key=(tuple(map(float,H[members[0]])),tuple(map(bool,M[members[0]])))
        need(key not in group_keys,'Group partition is not maximal by hidden/mask equality')
        group_keys[key]=gid;group_by_id[gid]=g
        for j in members:
            need(0<=j<13452 and global_groups[j] is None,'Invalid or duplicate group member')
            need((tuple(map(float,H[j])),tuple(map(bool,M[j])))==key,'Hidden/mask group mismatch');global_groups[j]=gid
    need(all(x is not None for x in global_groups),'Group partition incomplete')
    cost={'Actor_calls':0,'optimizer_calls':0,'new_policy_value_passes':0,'new_candidate_policies':0,'new_parameter_candidates':0,'training_updates':0,'new_worlds':0,'new_seeds':0,'test_worlds_read':0,'reference_root_probability_passes':0,'safe_union_support_passes':0,'reference_first_group_entry_support_passes':0,'reference_saved_argmax_rows':0,'R3_saved_action_comparison_rows':0,'R3_reference_value_comparison_rows':0,'state_law_action_advantage_evaluations':0,'zero_probability_edges_retained':0}
    rows=[];worlds=[];offset=0
    for wi,item in enumerate(prior['inputs']):
        phase,index=item['phase'],int(item['index']);need(phase in ('old','train','validation'),'Forbidden world phase')
        short=f'{phase}_{index:02d}';prefix=f'{wi:02d}_{short}'
        world=read(base/f'private/worlds/{short}_inputs.json.gz');n=len(world['states']);root=int(world['root'])
        need(0<=root<n,'Invalid root');mask=np.asarray(world['masks'],dtype=bool)
        need(np.array_equal(mask,M[offset:offset+n]),'World/mask order mismatch')
        rf=arrays(np,r3/f'inputs/reference/{short}_full_replay.npz',('candidate_q','candidate_actions'))
        sf=arrays(np,r3/f'replay/{prefix}_forward.npz',('actions',))
        q=rf['candidate_q'];a=rf['candidate_actions'];need(a.dtype.kind in 'iu','Noninteger reference actions')
        need(q.shape==(n,6) and np.isfinite(q).all() and np.array_equal(np.where(mask,q,-np.inf).argmax(1),a),'Saved reference first-argmax mismatch')
        actions=list(map(int,a));need(np.array_equal(sf['actions'],a),'R3 actually changed reference actions')
        cost['reference_saved_argmax_rows']+=n;cost['R3_saved_action_comparison_rows']+=n
        values=read(r3/f'inputs/reference/{short}_exact_values.json.gz');saved=read(r3/f'replay/{prefix}_values_PRIVATE.json.gz')
        wd={'world':wi,'phase':phase,'index':index,'n':n,'offset':offset,'root':root,'actions':actions,'laws':{},'V':{},'mass':{},'structural':{},'law_summary':{}}
        for name in LAWS:
            law=core.prepare_law(world['raw_laws'][name],world['states'],world['masks'],cost)
            V=list(map(F,values[name]['candidate_values']));need(len(V)==n,'Incomplete saved reference values')
            core.verify_baseline(law,actions,V,cost)
            need(V==list(map(F,saved[name]['reference']))==list(map(F,saved[name]['candidate'])),'Saved R3/reference values differ')
            cost['R3_reference_value_comparison_rows']+=n
            cost['zero_probability_edges_retained']+=sum(p==0 for es in law['edges'] for edge in es if edge is not None for p,_,_ in edge)
            mass,structural,terminal_mass=reference_reach(law,actions,root,cost)
            wd['laws'][name]=law;wd['V'][name]=V;wd['mass'][name]=mass;wd['structural'][name]=structural
            wd['law_summary'][name]={'reference_positive_reachable_states':sum(p>0 for p in mass),'reference_structural_reachable_states':sum(structural),'reference_zero_only_reachable_states':sum(s and p==0 for s,p in zip(structural,mass)),'reference_terminal_probability_exact':str(terminal_mass)}
        for i in range(n):
            legal=list(map(int,np.flatnonzero(mask[i])));rec={'global_state':offset+i,'world':wi,'state':i,'tick':int(world['states'][i]['tick']),'group':global_groups[offset+i],'reference_action':actions[i],'legal':legal,'laws':{}}
            for name in LAWS:
                V=wd['V'][name];Qs=[None]*6;advantages=[None]*6
                for act in legal:
                    Qs[act]=action_q(wd['laws'][name],V,i,act);advantages[act]=Qs[act]-V[i];cost['state_law_action_advantage_evaluations']+=1
                need(advantages[actions[i]]==0,'Reference advantage nonzero')
                rec['laws'][name]={'V_ref':V[i],'Q_ref':Qs,'advantage':advantages,'safe_actions':[act for act in legal if advantages[act]>=0],'reference_root_probability':wd['mass'][name][i],'reference_structural_reachable':wd['structural'][name][i]}
            rec['safe_both']=[act for act in legal if all(rec['laws'][name]['advantage'][act]>=0 for name in LAWS)]
            old=cached_safe[offset+i]
            need((old['world'],old['state'],old['reference_action'],old['safe_reference'])==(wi,i,actions[i],rec['safe_both']),'Original state safe-set cache mismatch')
            rows.append(rec)
        worlds.append(wd);offset+=n
    need(offset==13452 and cost['baseline_residual_rows']==26904 and cost['law_graphs_validated']==66 and cost['all_action_edges_validated']==29164,'Incomplete original graph/residual coverage')
    common_by_state=[None]*13452;group_rows=[];common_pairs=0;alternative_pairs=0
    for old in choices:
        gid=int(old['group']);members=list(map(int,old['members']))
        common=sorted(set.intersection(*(set(rows[j]['safe_both']) for j in members)))
        need(common==old['safe'] and old['witness'] in common,'Original common-safe set changed')
        need({rows[j]['reference_action'] for j in members}=={old['witness']},'Nonuniform group reference action')
        for j in members:common_by_state[j]=common
        common_pairs+=len(common);alternative_pairs+=len(common)-1
        group_rows.append({'group':gid,'members':members,'reference_action':int(old['witness']),'common_safe_actions':common,'options':[]})
    for wd in worlds:
        wi=wd['world'];offset=wd['offset'];common=common_by_state[offset:offset+wd['n']]
        wd['safe_positive']={};wd['safe_structural']={}
        for name in LAWS:
            positive,structural=safe_union_reach(wd['laws'][name],common,wd['root'],cost)
            wd['safe_positive'][name]=positive;wd['safe_structural'][name]=structural
            wd['law_summary'][name].update(safe_union_positive_reachable_states=sum(positive),safe_union_structural_reachable_states=sum(structural))
    marks={(wd['world'],name):{k:set() for k in ('strict','reference','safe_union','first_entry')} for wd in worlds for name in LAWS}
    strict_pairs=set();first_pairs=set();ref_pairs=set();union_pairs=set();strict_groups=set();strict_worlds=set();first_cache={}
    for group in group_rows:
        gid=group['group'];members=group['members']
        for act in group['common_safe_actions']:
            values=[rows[j]['laws'][name]['advantage'][act] for j in members for name in LAWS]
            need(all(x>=0 for x in values),'Unsafe common action')
            option={'action':act,'minimum_advantage_exact':min(values),'maximum_advantage_exact':max(values),'strict_member_law_witnesses':[]}
            pair=(gid,act)
            for j in members:
                rec=rows[j];wi=rec['world'];i=rec['state'];wd=worlds[wi]
                for name in LAWS:
                    advantage=rec['laws'][name]['advantage'][act]
                    if advantage<=0:continue
                    strict_pairs.add(pair);strict_groups.add(gid);strict_worlds.add(wi);marks[(wi,name)]['strict'].add(pair)
                    ref_reachable=wd['mass'][name][i]>0;union_reachable=wd['safe_positive'][name][i];first=False
                    if ref_reachable:
                        ref_pairs.add(pair);marks[(wi,name)]['reference'].add(pair);key=(wi,name,gid)
                        if key not in first_cache:first_cache[key]=set(first_group_entry(wd['laws'][name],wd['actions'],wd['root'],global_groups,wd['offset'],gid,cost))
                        first=i in first_cache[key]
                    if union_reachable:union_pairs.add(pair);marks[(wi,name)]['safe_union'].add(pair)
                    if first:first_pairs.add(pair);marks[(wi,name)]['first_entry'].add(pair)
                    option['strict_member_law_witnesses'].append({'global_state':j,'world':wi,'state':i,'law':name,'advantage_exact':advantage,'reference_positive_reachable':ref_reachable,'safe_union_positive_reachable':union_reachable,'reference_first_group_entry':first})
            option['strict_member_law_count']=len(option['strict_member_law_witnesses'])
            group['options'].append(option)
    local_strict_states=set();local_strict_groups=set();blocked_pairs=[]
    for rec in rows:
        j=rec['global_state']
        for act in rec['safe_both']:
            if not any(rec['laws'][name]['advantage'][act]>0 for name in LAWS):continue
            local_strict_states.add(j);local_strict_groups.add(rec['group'])
            if act not in common_by_state[j]:blocked_pairs.append((j,act))
    world_summaries=[]
    for wd in worlds:
        wi=wd['world'];subset=rows[wd['offset']:wd['offset']+wd['n']]
        summary={'world':wi,'phase':wd['phase'],'index':wd['index'],'states':wd['n'],'laws':wd['law_summary']}
        for name in LAWS:
            summary['laws'][name].update({k+'_group_action_pairs':len(v) for k,v in marks[(wi,name)].items()})
            summary['laws'][name]['states_with_any_legal_positive_advantage']=sum(any(rec['laws'][name]['advantage'][a]>0 for a in rec['legal']) for rec in subset)
            summary['laws'][name]['states_with_dual_safe_positive_advantage']=sum(any(rec['laws'][name]['advantage'][a]>0 for a in rec['safe_both']) for rec in subset)
        world_summaries.append(summary)
    def world_law_count(key):return sum(bool(d[key]) for d in marks.values())
    def world_count(key):return len({wi for (wi,_),d in marks.items() if d[key]})
    need(first_pairs<=ref_pairs<=union_pairs<=strict_pairs,'Reachability containment invariant failed')
    need(strict_groups<=local_strict_groups,'Shared/local opportunity containment failed')
    need(cost['state_law_action_advantage_evaluations']==2*sum(len(r['legal']) for r in rows),'Incomplete legal-action coverage')
    if not strict_pairs:classification='NO_COMMON_ONE_STEP_SAFE_STRICT_OPPORTUNITY'
    elif first_pairs:classification='COMMON_SAFE_STRICT_OPTIONS_WITH_FIRST_ENTRY_ROOT_WITNESSES'
    elif not union_pairs:classification='COMMON_SAFE_STRICT_OPTIONS_ONLY_OUTSIDE_SAFE_ROOT_REACHABILITY'
    else:classification='COMMON_SAFE_STRICT_OPTIONS_EXIST_ROOT_REALIZATION_UNRESOLVED'
    aggregate={'groups':8202,'states':13452,'worlds':33,'world_laws':66,
      'common_safe_group_action_pairs':common_pairs,'common_safe_alternative_group_action_pairs':alternative_pairs,
      'common_safe_strict_group_action_pairs':len(strict_pairs),'common_safe_neutral_group_action_pairs':common_pairs-len(strict_pairs),
      'groups_with_common_strict_action':len(strict_groups),'worlds_with_common_strict_action':len(strict_worlds),'world_laws_with_common_strict_action':world_law_count('strict'),
      'states_with_dual_safe_strict_action':len(local_strict_states),'groups_with_member_dual_safe_strict_action':len(local_strict_groups),
      'state_action_options_blocked_by_shared_group_intersection':len(blocked_pairs),'groups_with_local_strict_options_but_no_common_strict_option':len(local_strict_groups-strict_groups),
      'common_strict_group_action_pairs_with_reference_positive_reachable_witness':len(ref_pairs),'reference_positive_witness_worlds':world_count('reference'),'reference_positive_witness_world_laws':world_law_count('reference'),
      'common_strict_group_action_pairs_with_safe_union_positive_reachable_witness':len(union_pairs),'safe_union_witness_worlds':world_count('safe_union'),'safe_union_witness_world_laws':world_law_count('safe_union'),
      'common_strict_group_action_pairs_with_first_entry_root_witness':len(first_pairs),'first_entry_root_witness_worlds':world_count('first_entry'),'first_entry_root_witness_world_laws':world_law_count('first_entry'),
      'reference_safe_set_size_histogram':dict(sorted(Counter(str(len(r['safe_both'])) for r in rows).items())),
      'common_safe_set_size_histogram':dict(sorted(Counter(str(len(g['common_safe_actions'])) for g in group_rows).items()))}
    private=out/'private';need(out.resolve()==public.parent.resolve(),'Output event must contain frozen source')
    outputs={}
    outputs['STATE_ACTION_ADVANTAGES.private.json.gz']=write_new(private/'STATE_ACTION_ADVANTAGES.private.json.gz',{'schema':'hepta.reference-advantage.private-states.v1','states':rows},True)
    outputs['GROUP_OPPORTUNITIES.private.json.gz']=write_new(private/'GROUP_OPPORTUNITIES.private.json.gz',{'schema':'hepta.reference-advantage.private-groups.v1','groups':group_rows,'blocked_state_action_options':blocked_pairs},True)
    root_records=[]
    for wd in worlds:
        law_records={}
        for name in LAWS:
            law_records[name]={'reference_positive_probability':wd['mass'][name],'reference_structural_reachable':wd['structural'][name],'safe_union_positive_reachable':wd['safe_positive'][name],'safe_union_structural_reachable':wd['safe_structural'][name],'first_group_entry_support':{str(gid):sorted(entries) for (wi,ln,gid),entries in first_cache.items() if wi==wd['world'] and ln==name}}
        root_records.append({'world':wd['world'],'phase':wd['phase'],'index':wd['index'],'root':wd['root'],'laws':law_records})
    outputs['ROOT_REACHABILITY.private.json.gz']=write_new(private/'ROOT_REACHABILITY.private.json.gz',{'schema':'hepta.reference-advantage.private-root-reachability.v1','worlds':root_records},True)
    need(sum(x['bytes'] for x in outputs.values())<=protocol['output_bytes_cap'],'Frozen output byte cap exceeded')
    for pin in manifest['files']:need(sha((r3/pin['path']).read_bytes())==pin['sha256'],'Input changed during diagnosis')
    for name,pin in freeze['files'].items():need(sha((public/name).read_bytes())==pin['sha256'],'Frozen source changed during diagnosis')
    result={'schema':'hepta.reference-advantage.result.v1','status':classification,
      'scope':'same 33 already exposed Joint196 design worlds, exact fixed laws and reference, fixed hidden49/masks; no current-Trader or fresh-OOS claim',
      'protocol_sha256':PROTOCOL_SHA,'input_manifest_sha256':protocol['input_manifest_sha256'],'source_freeze_sha256':sha((public/'SOURCE_FREEZE.json').read_bytes()),
      'all_original_R3_actions_and_values_equal_reference':True,'all_reference_Bellman_equalities_exact':True,'all_saved_state_and_common_safe_sets_reproduced':True,'all_group_keys_distinct_and_members_exactly_equal':True,
      'aggregate':aggregate,'world_summaries':world_summaries,
      'mathematical_implications':{'every_common_safe_policy_preserves_all_state_values':True,'every_common_safe_policy_has_exactly_reference_values_if_no_strict_options':not bool(strict_pairs),'every_common_safe_policy_has_reference_root_values_if_no_safe_union_reachable_strict_option':not bool(union_pairs),'tabular_single_group_safe_root_improvement_has_first_entry_sufficient_witness':bool(first_pairs)},
      'limitations':['A common safe group action is not yet proven realizable by the joint196 weight family, norm/trust constraints, or original Actor.','Reference reachability alone is not a root-improvement proof if a changed group is encountered earlier; first-entry witnesses are reported separately.','Safe-union reachability relaxes shared-group action consistency and is only an upper bound.','No new scalar mean is defined as NDU; no optimality outside this one-step common-safe family is claimed.','No new policy value recurrence, model call, optimizer, candidate or fresh data.'],
      'private_output_identities':outputs,'inputs_and_source_unchanged':True,'cost':cost,
      'runtime':{'scientific_runs':1,'wall_seconds':time.perf_counter()-wall0,'cpu_seconds':time.process_time()-cpu0,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'python_version':platform.python_version(),'numpy_version':np.__version__,'cpu_affinity':sorted(os.sched_getaffinity(0)),'blas_threads':1,'arithmetic':'Fraction; NumPy only decodes and validates saved arrays/argmax; no neural forward'},
      'no_new_NDU_scalar_defined':True}
    write_new(public/'RESULT.json',result)
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--r3-root',required=True);p.add_argument('--output',required=True);args=p.parse_args()
    wall0,cpu0=time.perf_counter(),time.process_time();private=Path(args.output)/'private';private.mkdir(exist_ok=True)
    write_new(private/'RUN_STARTED.private.json',{'utc':datetime.now(timezone.utc).isoformat(),'pid':os.getpid(),'single_start_guard':True})
    signal.signal(signal.SIGALRM,timeout);signal.alarm(90)
    try:
        result=compute(args,wall0,cpu0)
        print(json.dumps({k:result[k] for k in ('status','aggregate','cost','runtime')},indent=2))
    except BaseException as exc:
        write_new(private/'FAILURE.private.json',{'error':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),'wall_seconds':time.perf_counter()-wall0,'cpu_seconds':time.process_time()-cpu0,'automatic_retry':False})
        raise
    finally:signal.alarm(0)
if __name__=='__main__':main()
