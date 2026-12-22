"""Post-outcome analysis of every observed rounding change; no new endpoint.

90 full Actor calls, 45 extra representation/hidden calls, 210 exact value DPs.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import hashlib,importlib.util,io,json,resource,signal,struct,sys,time,traceback
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
START,CPU=time.monotonic(),time.process_time()
NAMES=('target012_original_f64','target012_q147_RN32_read_f64','target012_network4324_RN32_read_f64')

def need(ok,why):
    if not ok:raise RuntimeError(why)

def decomposition(law,actions,parent,values,old,core):
    n=law['n'];mass=[F(0)]*n;unhit=[F(0)]*n;mass[0]=unhit[0]=F(1)
    total=first=F(0);changes=[]
    for i,a in enumerate(actions):
        d,pre=mass[i],unhit[i]
        advantage=(law['rewards'][i][a] if a in (0,4,5) else
            core.bounded(sum((prob*(old[j]-fee) for prob,j,fee in law['edges'][i][a]),F(0))))-old[i]
        term=core.bounded(d*advantage);total=core.bounded(total+term)
        if a!=parent[i]:
            conditional=core.bounded(values[i]-old[i]);first_term=core.bounded(pre*conditional)
            first=core.bounded(first+first_term)
            changes.append({'state':i,'old_action':int(parent[i]),'new_action':int(a),
                'new_policy_occupancy':str(d),'first_divergence_probability':str(pre),
                'old_policy_advantage':str(advantage),'occupancy_advantage_contribution':str(term),
                'conditional_new_minus_old_value':str(conditional),'first_divergence_contribution':str(first_term)})
            pre=F(0)
        if a not in (0,4,5):
            for prob,j,fee in law['edges'][i][a]:
                mass[j]=core.bounded(mass[j]+d*prob);unhit[j]=core.bounded(unhit[j]+pre*prob)
    difference=core.bounded(values[0]-old[0])
    need(total==first==difference,'both exact root difference identities')
    return {'root_difference':str(difference),'occupancy_advantage_sum':str(total),
        'first_divergence_sum':str(first),'both_identities_exact':True,
        'total_calls_from_occupancy':str(sum(mass,F(0))),'changes':changes},mass

def main():
    need(len(sys.argv)==3,'configuration path and SHA')
    raw=Path(sys.argv[1]).read_bytes();need(hashlib.sha256(raw).hexdigest()==sys.argv[2],'configuration identity')
    cfg=json.loads(raw);need(cfg['schema']=='target012-precision-posthoc-causal-v1','schema')
    helper=Path(cfg['helper']['path']);helper_raw=helper.read_bytes()
    need(len(helper_raw)==cfg['helper']['bytes'] and hashlib.sha256(helper_raw).hexdigest()==cfg['helper']['sha256'],'original helper')
    spec=importlib.util.spec_from_file_location('precision_io',helper);p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
    p.OUT=Path('/tmp/wsp601614-v91-target012-causal-20261220');os.umask(0o077);p.OUT.mkdir(mode=0o700)
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(60,61));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    def expired(*args):raise TimeoutError('fixed causal budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(90)
    sys.set_int_max_str_digits(0)
    counts=Counter();result={'schema':cfg['schema'],'completed':False,'posthoc_mechanism_analysis':True,
        'new_candidate_endpoints':0,'new_worlds':0,'solver_calls':0,'new_PMFs':0,'production_writes':0}
    try:
        p.save('CONFIGURATION.json',raw,True);p.save('causal_diagnostic_v1.py',p.read(Path(__file__).resolve(),cfg['source']),True)
        original_cfg=p.load(Path(cfg['precision_configuration']['path']),cfg['precision_configuration'])
        root=Path(cfg['precision_output_root']);original=p.load(root/'RESULT.json',cfg['original_result'])
        need(original['completed'] and original['baseline_replay_passed'],'complete original result')
        import numpy as np
        need(np.__version__==original_cfg['runtime']['numpy'] and sys.version==original_cfg['runtime']['python'],'same original versions')
        dr=Path(original_cfg['dataset_root']);mr=Path(original_cfg['materials_root'])
        d=p.load(dr/original_cfg['dataset']['file'],original_cfg['dataset'])
        manifest=p.load(mr/'MATERIALS_MANIFEST.json',original_cfg['materials_manifest'])
        for name,pin in manifest.items():
            if name.startswith(('source_closure/','evaluator/')) or name=='fresh_interfaces_4304.py':p.read(mr/name,pin)
        wrapper=p.module(mr/'fresh_interfaces_4304.py','causal_frozen_interfaces');I=wrapper.load_interfaces(np,root=mr/'source_closure')
        sys.path.insert(0,str(mr/'evaluator'));import value_core as core;import exact_graph as graph
        actions={}
        for name in NAMES:
            rel='actions/'+name+'.u8';actions[name]=p.read(root/rel,original['artifacts_before_result'][rel])
            need(len(actions[name])==76984,'whole original action vector')
        selected=[case for case in d['cases'] if any(actions[name][case['start']:case['start']+case['states']]!=actions[NAMES[0]][case['start']:case['start']+case['states']] for name in NAMES[1:])]
        need([c['name'] for c in selected]==cfg['worlds'] and len(selected)==35,'all and only predeclared changed worlds')
        need(sum(x!=y for x,y in zip(actions[NAMES[0]],actions[NAMES[1]]))==45,'fixed45 Q changes')
        need(sum(x!=y for x,y in zip(actions[NAMES[1]],actions[NAMES[2]]))==7,'fixed7 cross-endpoint differences')
        models={name:p.load(root/original['checkpoints'][name]['model']['file'],original['checkpoints'][name]['model']) for name in NAMES[:2]}
        actors={name:I.Actor(model) for name,model in models.items()}
        qtheta={name:np.column_stack((np.asarray(model['network']['w2'])[:3],np.asarray(model['network']['b2'])[:3])) for name,model in models.items()}
        summaries=[];all_score_rows=[];law_differences=Counter()
        for case in selected:
            need(time.monotonic()-START<90,'wall bound')
            name,start,n=case['name'],case['start'],case['states']
            world=p.load(dr/case['world']['file'],case['world'])
            prior_entry=original['artifacts_before_result']['worlds/'+name+'.json.gz']
            prior=p.load(root/'worlds'/(name+'.json.gz'),prior_entry)
            aa={key:action[start:start+n] for key,action in actions.items()}
            changed=[i for i in range(n) if aa[NAMES[1]][i]!=aa[NAMES[0]][i]]
            if changed:
                H=np.load(io.BytesIO(p.read(dr/case['features']['file'],case['features'])),allow_pickle=False)
                need(H.shape==(n,49) and np.isfinite(H).all() and np.all(H[:,48]==1),'original full hidden feature file')
                for i in changed:
                    state=world['states'][i];mask=np.asarray(world['masks'][i],dtype=bool)
                    returns={key:actor.predict(world['public'],state) for key,actor in actors.items()};counts['actual_full_Actor_calls']+=2
                    for key,r in returns.items():need(int(np.argmax(np.where(mask,r['q'],-np.inf)))==aa[key][i],'same saved changed-state actual action')
                    old_actor=actors[NAMES[0]];mass,bank,pub=old_actor.represent(world['public'],state)
                    h=np.tanh(old_actor.network['w1']@np.r_[pub,mass,bank]+old_actor.network['b1'])
                    counts['extra_original_represent_calls']+=1;counts['extra_original_hidden_layer_calls']+=1
                    need(h.astype('<f8').tobytes()==H[i,:48].astype('<f8').tobytes(),'actual hidden matches original feature row')
                    g,b=int(aa[NAMES[0]][i]),int(aa[NAMES[1]][i]);terms=[];exact=F(0)
                    for action,sign in ((g,1),(b,-1)):
                        if action not in (1,2,3):continue
                        for j in range(49):
                            old=F(float(qtheta[NAMES[0]][action-1,j]));new=F(float(qtheta[NAMES[1]][action-1,j]))
                            contribution=sign*(new-old)*F(float(H[i,j]));exact+=contribution
                            terms.append({'action':action,'coefficient':j,'field':'bias' if j==48 else 'weight',
                                'old_F64_le':struct.pack('<d',float(old)).hex(),'stored_F64_le':struct.pack('<d',float(new)).hex(),
                                'hidden_F64_le':struct.pack('<d',float(H[i,j])).hex(),'signed_gap_contribution_exact':str(contribution)})
                    counts['exact_weight_hidden_contributions']+=len(terms)
                    oldgap=F(returns[NAMES[0]]['q'][g])-F(returns[NAMES[0]]['q'][b])
                    newgap=F(returns[NAMES[1]]['q'][g])-F(returns[NAMES[1]]['q'][b])
                    entry={'world':name,'state_index':i,'global_state':start+i,'state':state,
                        'old_action':g,'new_action':b,'old_score_gap_exact':str(oldgap),'new_score_gap_exact':str(newgap),
                        'exact_storage_gap_shift':str(exact),'actual_gap_shift':str(newgap-oldgap),
                        'F64_arithmetic_gap_shift_residual':str(newgap-oldgap-exact),
                        'original_hidden_all48_words_match':True,'actual_returns':returns,'all_storage_contributions':terms}
                    all_score_rows.append(entry)
            laws={}
            for lawname in ('learned','independent'):
                rawlaw=world['raw_laws'][lawname];posterior=[F(v) for v in rawlaw['posterior']]
                law=graph.posterior_canonical(core.parse_law(rawlaw,world['states'],world['masks']),posterior)
                counts['original_law_parses']+=1;values={};calls={}
                for key in NAMES:
                    values[key],hit,calls[key],continuation=core.evaluate_policy(law,aa[key],set());counts['full_value_DPs']+=1
                    need(values[key][0]==F(prior['laws'][lawname][key]['value']) and calls[key][0]==F(prior['laws'][lawname][key]['calls']),
                         'new DP matches original complete PMF exactly')
                parts={};occupancies={}
                for key in NAMES[1:]:
                    parts[key],occupancies[key]=decomposition(law,aa[key],aa[NAMES[0]],values[key],values[NAMES[0]],core)
                    need(F(parts[key]['total_calls_from_occupancy'])==calls[key][0],'exact occupancy calls')
                    counts['root_difference_identity_checks']+=2
                differences=[i for i in range(n) if aa[NAMES[1]][i]!=aa[NAMES[2]][i]]
                cross=[{'state':i,'q147_action':int(aa[NAMES[1]][i]),'network_action':int(aa[NAMES[2]][i]),
                    'q147_occupancy':str(occupancies[NAMES[1]][i]),'network_occupancy':str(occupancies[NAMES[2]][i]),
                    'state_value_network_minus_q147':str(values[NAMES[2]][i]-values[NAMES[1]][i])} for i in differences]
                laws[lawname]={'decompositions':parts,'rounded_endpoints_differing_states':cross,
                    'root_network_minus_q147':str(values[NAMES[2]][0]-values[NAMES[1]][0]),
                    'all_rounded_endpoint_differences_unreachable_under_both':all(occupancies[k][i]==0 for k in NAMES[1:] for i in differences)}
                for key in NAMES[1:]:law_differences[lawname+'_'+key+'_negative_roots']+=values[key][0]<values[NAMES[0]][0]
            row={'world':name,'states':n,'laws':laws};summaries.append(row);p.save('worlds/'+name+'.json.gz',row)
        need(counts['actual_full_Actor_calls']==90 and counts['extra_original_represent_calls']==45 and len(all_score_rows)==45,'complete changed-state diagnostic')
        need(counts['full_value_DPs']==210 and counts['original_law_parses']==70 and counts['root_difference_identity_checks']==280,'complete exact causal workload')
        result.update(completed=True,changed_worlds=35,changed_q147_states=45,
            score_rows=p.save('ALL45_ACTUAL_MARGIN_AND_WEIGHT_CONTRIBUTIONS.json.gz',all_score_rows),
            summary=p.save('ALL35_EXACT_CAUSAL_SUMMARIES.json.gz',summaries),
            all_saved_hidden_words_match_current_original_Actor=True,all_DP_roots_match_original_PMFs=True,
            all_280_policy_difference_identities_exact=True,
            all_rounded_endpoint_differences_unreachable=all(v['all_rounded_endpoint_differences_unreachable_under_both'] for r in summaries for v in r['laws'].values()),
            negative_root_counts=dict(law_differences),max_absolute_F64_pair_arithmetic_residual=max(float(abs(F(x['F64_arithmetic_gap_shift_residual']))) for x in all_score_rows))
    except BaseException as error:result.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        try:
            for path,identity in p.READS.items():need(list(p.token(Path(path).lstat()))==identity['stat_token'],'final input identity')
            result['observed_inputs_unchanged']=True
        except BaseException as error:result.update(completed=False,input_error=repr(error))
        result['inputs']=p.save('INPUT_READS.json',p.READS)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START,
            artifacts_before_result=p.OUTPUTS.copy(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        p.save('RESULT.json',result)
        print(json.dumps({k:result.get(k) for k in ('completed','error_type','error','counts','CPU_seconds','wall_seconds','all_280_policy_difference_identities_exact','all_rounded_endpoint_differences_unreachable')},sort_keys=True),flush=True)
    return 0 if result['completed'] else 2

if __name__=='__main__':raise SystemExit(main())
