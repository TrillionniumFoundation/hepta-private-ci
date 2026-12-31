"""Exact arithmetic corollary from archived finite-model results, no solver."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import argparse,copy,gzip,hashlib,json,resource,signal,time,traceback,zipfile
import common_policy as cp

def need(ok,why):
    if not ok:raise ValueError(why)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def f(x):return F(x['exact']) if isinstance(x,dict) else F(x)
def exact(x):return {'exact':str(x),'display':float(x)}
def cvar(d,tau):
    need(sum(d.values())==1 and all(p>=0 for p in d.values()),'PMF')
    left,total=tau,F(0)
    for r,p in sorted(d.items()):
        v=min(left,p);left-=v;total-=v*r
        if not left:break
    need(left==0,'tail');return total/tau
def decode_pmf(d):return {F(r):f(p) for r,p in d.items()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--inventory',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    cpu=time.process_time();wall=time.monotonic();here=Path(__file__).resolve().parent;pr=json.loads((here/'PROTOCOL.public.json').read_bytes());out=Path(a.output);out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(15,16));resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    def alarm(*unused):raise TimeoutError('wall cap')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(30);r={'completed':False}
    try:
        raw=Path(a.archive).read_bytes();need(pin(raw)['sha256']==pr['archive_sha256'],'archive pin');invraw=Path(a.inventory).read_bytes();need(pin(invraw)['sha256']==pr['inventory_result_sha256'],'inventory pin');inv=json.loads(invraw);need(inv['completed'],'inventory completed')
        privraw=(Path(a.inventory).parent/'INVENTORY.private.json').read_bytes();need(pin(privraw)==inv['private_inventory'],'private inventory pin');private=json.loads(privraw)
        with zipfile.ZipFile(Path(a.archive)) as z:
            manifest=json.loads(z.read('MANIFEST.json'))
            def load(name):
                b=z.read(name);need(pin(b)==manifest[name],'member '+name);return json.loads(gzip.decompress(b) if name.endswith('.gz') else b)
            old=load('PROTOCOL.json');need(old['world_weights']==pr['world_weights'] and old['constraints']==['mean>=parent_mean','completion>=parent_completion','calls<=parent_calls','pooled_loss_CVaR<=parent_pooled_loss_CVaR'],'old constraints')
            need(old['tail']==pr['risk_tail'] and old['development_cases']==pr['worlds'],'old risk and context mixture')
            source=load('results/learned_k2_c1/RESULT.json');need(source['completed'] and len(source['result']['best_columns'])==1,'existing deterministic immediate policy');policy=source['result']['best_columns'][0]['policies'];actions=[row[0] for row in policy];need(actions==[4,5],'fixed inherited root choices')
            policy_sha=hashlib.sha256(bytes(a for row in policy for a in row)).hexdigest();saved=next(x for x in inv['saved_policy_summary'] if x['policy_sha256']==policy_sha);need(saved['complete_observation_alias_conflicts']==saved['complete_primitive_alias_conflicts']==0,'saved map aliases')
            worlds=[load('inputs/'+name+'/world.json.gz') for name in pr['worlds']];bindings=[];groups=defaultdict(list);offset=0
            for name,w,action in zip(pr['worlds'],worlds,actions):
                root=w['root'];encoded=cp.primitive_bytes(w['public'],w['states'][root],w['masks'][root]);bindings.append((encoded,action))
                for j,(i,fee) in enumerate(private[name]['fee_nodes']):groups[cp.primitive_bytes(w['public'],w['states'][i],w['masks'][i])].append(offset+j)
                offset+=len(private[name]['fee_nodes'])
            need(bindings[0][0]!=bindings[1][0] and len(groups)==inv['primitive_input_classes']==507,'common primitive identity')
            for pol in private['saved_policies'].values():need(all(len({pol['actions'][i] for i in idx})==1 for idx in groups.values()),'saved full primitive equal-action')
            policy_function_checks=0
            for name,w,act in zip(pr['worlds'],worlds,actions):
                root=w['root'];parent_bytes=z.read('inputs/'+name+'/e6_actions.bin');need(pin(parent_bytes)==manifest['inputs/'+name+'/e6_actions.bin'],'parent actions')
                need(cp.select(w['public'],w['states'][root],w['masks'][root],bindings,parent_bytes[root])==act,'common action');policy_function_checks+=1
                p2=copy.deepcopy(w['public']);p2['id']='ignored-id';p2['packets']=['ignored']*6;p2['packet_sha256']=['0'*64]*6;p2['law']='ignored-law';p2['hidden_endpoint']='ignored'
                need(cp.select(p2,w['states'][root],w['masks'][root],bindings,parent_bytes[root])==act,'no metadata law or endpoint read');policy_function_checks+=1
                for i,state in enumerate(w['states']):
                    if state['tick']>0:need(cp.select(w['public'],state,w['masks'][i],bindings,parent_bytes[i])==parent_bytes[i],'nonroot parent fallback');policy_function_checks+=1
            weights=list(map(F,pr['world_weights']));tau=F(pr['risk_tail']);k=F(pr['risk_price']);cost=F(pr['inclusive_call_price']);laws={};gains=[];uppers=[];phase_counts={}
            for lname in pr['laws']:
                pooled=defaultdict(F);atoms=[]
                for w,weight,action in zip(worlds,weights,actions):
                    state=w['states'][w['root']];need(state['tick']==0 and state['charges']==0 and w['masks'][w['root']][action],'zero-fee legal root');positive=F(w['raw_laws'][lname]['posterior'][w['root']]);good=positive if action==5 else 1-positive
                    d={F(1):good,F(-1):1-good};atoms.append({str(x):str(y) for x,y in d.items()})
                    for payoff,mass in d.items():pooled[payoff]+=weight*mass
                saved=load('results/'+lname+'_k2_c1/RESULT.json');need(dict(pooled)==decode_pmf(saved['result']['best']['pmf']),'same saved terminal PMF')
                original=load('results/'+lname+'_k1_c1/RESULT.json');job=original['job'];need(original['completed'],'old upper completed')
                need(job in old['jobs'] and job['law']==lname and job['id']==lname+'_k1_c1' and F(job['kappa'])==k and F(job['call_cost'])==cost,'actual old objective coefficients')
                rr=original['result'];par=rr['parent'];pd=decode_pmf(par['pmf']);mean=sum(x*y for x,y in pooled.items());risk=cvar(pooled,tau);calls=F(1);complete=F(1);pm=sum(x*y for x,y in pd.items());risk0=cvar(pd,tau);calls0=f(par['calls']);comp0=f(par['completion']);need(pm==f(par['mean']) and risk0==f(rr['risk_cap']),'saved parent metrics')
                checks=[mean>=pm,risk<=risk0,calls<=calls0,complete>=comp0];need(all(checks),'four own-law constraints')
                parent_j=pm-k*risk0-cost*calls0;j=mean-k*risk-cost*calls;gain=j-parent_j
                active=[];excluded=0
                for row in rr['eta_bounds']:
                    if row['excluded']:
                        need(any('upper' in q and f(q['upper'])<0 for q in row['phase']),'saved negative exclusion');excluded+=1
                    else:active.append(f(row['upper']))
                upper=f(rr['upper']);need(active and max(active)==upper and len(rr['eta_bounds'])==rr['knots']==462 and rr['open_phase_thresholds']==0,'saved full-eta upper aggregation');need(upper>=j,'attained policy within inherited bound')
                need(f(rr['lower'])<=upper and f(rr['gap'])==upper-f(rr['lower']),'stored gap')
                phase_counts[lname]={'saved_thresholds':len(rr['eta_bounds']),'saved_excluded_thresholds':excluded,'active_thresholds':len(active)}
                laws[lname]={'old_job':job,'parent':{key:exact(v) for key,v in {'mean':pm,'CVaR95':risk0,'calls':calls0,'completion':comp0,'J':parent_j}.items()},'common_policy':{key:exact(v) for key,v in {'mean':mean,'CVaR95':risk,'calls':calls,'completion':complete,'J':j}.items()},'improvements':{key:exact(v) for key,v in {'mean':mean-pm,'risk':risk0-risk,'calls':calls0-calls,'completion':complete-comp0,'J':gain}.items()},'inherited_absolute_J_upper':exact(upper),'inherited_relative_J_upper':exact(upper-parent_j),'all_four_constraints':True,'root_atom_PMFS':atoms,'pooled_PMF':{str(x):str(y) for x,y in pooled.items()},'saved_result_identity':manifest['results/'+lname+'_k1_c1/RESULT.json']};gains.append(gain);uppers.append(upper-parent_j)
            lower=min(gains);upper=min(uppers);need(lower==upper,'common robust improvement exact closure')
            bind_raw=(json.dumps({'entries':[{'primitive_bytes_hex':encoded.hex(),'action':act} for encoded,act in bindings],'runtime_reads_law_or_endpoint':False,'full_byte_equality':True},sort_keys=True,indent=2)+'\n').encode();(out/'ROOT_BINDINGS.private.json').write_bytes(bind_raw)
            r.update(completed=True,common_policy_existing_map_sha256=policy_sha,root_actions=actions,root_bindings=pin(bind_raw),primitive_classes=len(groups),policy_function_evaluations=policy_function_checks,saved_policy_alias_checks=len(private['saved_policies'])*len(groups),laws=laws,saved_upper_record_checks=phase_counts,robust_minimum_own_parent_J_improvement={'lower':exact(lower),'upper':exact(upper),'gap':'0'},scope='two fixed equal-weight development worlds; exact frozen finite laws; shared observable deterministic policy; inherited single-law global upper',unrestricted_absolute_or_weighted_J_optimum_claim=False,neural_weight_realizability_proved=False,population_generalization=False,all_world_implementation_proof=False,independent_repricing_of_old_upper=False,new_Actor_represent=0,new_world_entropy=0,new_LP_MILP_valueDP=0,new_graph_PMF_propagations=0,root_terminal_atom_distributions_formed=4,two_world_terminal_mixtures=2,inherited_upper_source_files={name:manifest[name] for name in ['PROTOCOL.json','THEORY.md','risk_cap.py','constrained.py','oracle.py','pinned_value_core.py']})
    except BaseException as e:r['failure']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0);r.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,source=pin(Path(__file__).read_bytes()),policy_source=pin((here/'common_policy.py').read_bytes()),protocol=pin((here/'PROTOCOL.public.json').read_bytes()));b=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode();need(len(b)+sum(x.stat().st_size for x in out.iterdir())<1<<20,'output limit');(out/'RESULT.private.json').write_bytes(b)
    print(json.dumps({'completed':r['completed'],'result':pin(b),'CPU_seconds':r['CPU_seconds']}))
    if not r['completed']:raise SystemExit(1)
if __name__=='__main__':main()
