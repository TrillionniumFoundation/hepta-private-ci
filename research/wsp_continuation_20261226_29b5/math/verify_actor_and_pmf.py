"""Pinned complete E6 Actor plus rational TRAIN distribution verification."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,importlib.util,io,json,time,zipfile
import numpy as np
import shared147_recovery_v2 as m
def fraction(v):return F(int(v['numerator']),int(v['denominator'])) if isinstance(v,dict) else F(v)
def module(name,path):
    sp=importlib.util.spec_from_file_location(name,path);out=importlib.util.module_from_spec(sp);sp.loader.exec_module(out);return out
def metrics(pmf):
    m.need(sum(pmf.values(),F())==1,'PMF_MASS')
    mean=sum((x*p for (x,c),p in pmf.items()),F());calls=sum((c*p for (x,c),p in pmf.items()),F())
    remaining=F(1,20);total=F();eta=None;loss=defaultdict(F)
    for (x,c),p in pmf.items():loss[-x]+=p
    for l,p in sorted(loss.items(),reverse=True):
        take=min(remaining,p);total+=take*l;remaining-=take
        if remaining==0:eta=l;break
    risk=20*total;hinge=sum((p*max(l-eta,F()) for l,p in loss.items()),F())
    m.need(risk==eta+20*hinge,'TAIL_IDENTITY')
    return {'mean':mean,'calls':calls,'risk':risk,'J':mean-risk/4-calls/100,'eta':eta,'hinge':hinge}
def forward(graph,actions,counts):
    level=[defaultdict(F) for _ in range(graph['n'])];level[0][F()]=F(1);pmf=defaultdict(F);calls=F();reached=set()
    for i,fees in enumerate(level):
        for fee,mass in fees.items():
            if not mass:continue
            reached.add(i);calls+=mass;a=actions[i];tick=graph['ticks'][i];m.need(graph['masks'][i][a],'LEGAL_FLOW')
            if a==0:pmf[-fee,tick+1]+=mass
            elif a in (4,5):
                p=graph['posterior'][i];correct=p if a==5 else 1-p
                pmf[1-fee,tick+1]+=mass*correct;pmf[-1-fee,tick+1]+=mass*(1-correct)
            else:
                for p,j,cost in graph['edges'][i][a]:
                    if p:level[j][fee+cost]+=mass*p
            counts['positive_state_fee_visits']+=1
    pmf={k:p for k,p in pmf.items() if p}
    m.need(sum(pmf.values(),F())==1 and calls==sum((c*p for (x,c),p in pmf.items()),F()),'COMPLETE_FLOW')
    counts['complete_world_PMFs']+=1;return pmf,reached
def encode(pmf):return [{'reward':str(x),'calls':c,'mass':str(p)} for (x,c),p in sorted(pmf.items())]
def main():
    p=argparse.ArgumentParser()
    for k in ('archive','original','candidate','direct_result','train_root','source_root','outdir'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();a.outdir.mkdir(parents=True,exist_ok=False);start,cpu=time.perf_counter(),time.process_time();counts=Counter();inputs={}
    archive_raw=a.archive.read_bytes();bank,targets,archive_pin=m.load(a.archive)
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        hits=[n for n in z.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')]
        m.need(len(hits)==1,'ONE_INPUT_INDEX');index=json.loads(z.read(hits[0]))
    original_raw=a.original.read_bytes();candidate_raw=a.candidate.read_bytes()
    m.need(m.pin(original_raw)=={'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'},'PARENT_PIN')
    direct_raw=a.direct_result.read_bytes();direct=json.loads(direct_raw);m.need(m.pin(candidate_raw)==direct['candidate_checkpoint'],'CANDIDATE_PIN')
    selected=[c for c in direct['cases'] if c['tick']==direct['selected_tick']][0]
    changed_expected={r['feature_ref']:r['actual'] for r in selected['all_changed_rows']}
    parent_obj=json.loads(gzip.decompress(original_raw));child_obj=json.loads(gzip.decompress(candidate_raw))
    for k in parent_obj:
        if k!='network':m.need(parent_obj[k]==child_obj[k],'PROTECTED_ARTIFACT_FIELD:'+k)
    for k in ('w1','b1'):m.need(parent_obj['network'][k]==child_obj['network'][k],'ENCODER_UNCHANGED')
    m.need(parent_obj['network']['w2'][3]==child_obj['network']['w2'][3] and parent_obj['network']['b2'][3]==child_obj['network']['b2'][3],'BELIEF_WORDS_UNCHANGED')
    loader=module('pinned_actor_loader',a.source_root/'actor_loader.py');raw={k:(a.source_root/'reference'/k).read_bytes() for k in loader.PINS}
    Policy,legal,argmax,source_receipt=loader.load(np,raw,counts);parent,child=Policy(parent_obj),Policy(child_obj)
    graphmod=module('pinned_source_graph',a.source_root/'reference/source_graph.py');byworld=defaultdict(list)
    for key in bank:
        world,_,i=key.split(':');byworld[world].append((int(i),key))
    pooled0=defaultdict(F);pooled1=defaultdict(F);saved=[];changes=[];score_mismatches=[];action_mismatches=[]
    for number in range(128):
        world=f'{number:04d}';wp=a.train_root/'worlds'/f'{world}.json.gz';npz=a.train_root/'worlds'/f'{world}.npz';wr=wp.read_bytes();nr=npz.read_bytes()
        for path,b,name in ((wp,wr,f'phases/train/worlds/{world}.json.gz'),(npz,nr,f'phases/train/worlds/{world}.npz')):
            observed=m.pin(b);m.need(observed==index['train_members'][name],'ORIGINAL_TRAIN_PIN:'+name);inputs[str(path)]=observed
        obj=graphmod.strict_json(gzip.decompress(wr));public=obj['public'];original_actions=graphmod.read_actions(nr,len(obj['states']),counts)
        new_actions=bytearray(original_actions);checked=set()
        for i,key in sorted(byworld[world]):
            state,mask=obj['states'][i],obj['masks'][i];m.need(list(legal(public,state))==mask,'ORIGINAL_MASK')
            yp=parent.predict(public,state);yc=child.predict(public,state);counts['complete_Actor_calls']+=2
            ap,ac=argmax(yp,mask),argmax(yc,mask)
            if tuple(F(float(v)) for v in yp['q'])!=bank[key]['scores']:score_mismatches.append(key)
            if ap!=original_actions[i] or ap!=bank[key]['original']:action_mismatches.append(key)
            m.need(ac==changed_expected.get(key,ap),'CANDIDATE_ACTUAL_ACTION_MISMATCH:'+key)
            m.need(float(yp['belief'])==float(yc['belief']),'BELIEF_FORWARD_UNCHANGED');new_actions[i]=ac;checked.add(i)
            if ac!=ap:changes.append({'feature_ref':key,'parent':ap,'candidate':ac,'tick':state['tick']})
        m.need(not action_mismatches and not score_mismatches,'PARENT_PROFILE_MATCH')
        graph=graphmod.parse_world(obj,original_actions,counts);pmf0,reached0=forward(graph,original_actions,counts);pmf1,reached1=forward(graph,new_actions,counts)
        m.need(reached0==checked and reached1<=reached0,'STOPPING_SUBSET_REACHABILITY')
        for key,value in pmf0.items():pooled0[key]+=value/128
        for key,value in pmf1.items():pooled1[key]+=value/128
        saved.append({'world':world,'parent':encode(pmf0),'candidate':encode(pmf1),'parent_reached':len(reached0),'candidate_reached':len(reached1)})
        counts['worlds_completed']+=1
    met0,met1=metrics(dict(pooled0)),metrics(dict(pooled1));baseline=direct['baseline']
    for k in ('mean','calls','risk','J','eta','hinge'):m.need(met0[k]==fraction(baseline[k]),'ORIGINAL_POOLED_BASELINE:'+k)
    delta={k:met1[k]-met0[k] for k in ('mean','calls','risk','J')};eta=met0['eta']
    h0=sum((p*max(-x-eta,F()) for (x,c),p in pooled0.items()),F());h1=sum((p*max(-x-eta,F()) for (x,c),p in pooled1.items()),F());dh=h1-h0
    for k,v in (('mean',delta['mean']),('calls',delta['calls']),('hinge',dh)):m.need(v==fraction(selected['pooled_exact_gains'][k]),'INDEPENDENT_GAIN_IDENTITY:'+k)
    m.need(delta['risk']<=20*dh and delta['J']>=fraction(selected['pooled_exact_gains']['J_lower']),'GLOBAL_RISK_J_BOUNDS')
    for path,identity in inputs.items():m.need(m.pin(Path(path).read_bytes())==identity,'INPUT_UNCHANGED_AFTER')
    pmfraw=gzip.compress((json.dumps(saved,sort_keys=True,separators=(',',':'))+'\n').encode(),mtime=0);(a.outdir/'TRAIN_PMF.private.json.gz').write_bytes(pmfraw)
    result={'schema':'hepta.wsp.safe-stop-full-actor-train-pmf.v1','passed':True,'source_script':m.pin(Path(__file__).read_bytes()),
       'original_checkpoint':m.pin(original_raw),'candidate_checkpoint':m.pin(candidate_raw),'proposal_result':m.pin(direct_raw),
       'source_receipt':source_receipt,'source_loader':m.pin((a.source_root/'actor_loader.py').read_bytes()),
       'source_graph':m.pin((a.source_root/'reference/source_graph.py').read_bytes()),'source_input_index':index['historical_input_index'],
       'numeric_profile':{'python':__import__('sys').version,'numpy':np.__version__},'counts':dict(counts),
       'parent_cached_score_mismatches':score_mismatches,'parent_cached_action_mismatches':action_mismatches,'changes':changes,
       'input_files':inputs,'inputs_unchanged':True,'parent_metrics':{k:str(v) for k,v in met0.items()},
       'candidate_metrics':{k:str(v) for k,v in met1.items()},'difference':{k:str(v) for k,v in delta.items()},
       'difference_display':{k:float(v) for k,v in delta.items()},'same_parent_threshold_hinge_difference':str(dh),'full_PMF_file':m.pin(pmfraw),
       'TEST_reads':0,'new_world_generation':0,'production_checkpoint_writes':0,'production_eligible':False,
       'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start}
    (a.outdir/'RESULT.private.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':True,'counts':dict(counts),'difference':result['difference_display'],'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}),flush=True)
if __name__=='__main__':main()
