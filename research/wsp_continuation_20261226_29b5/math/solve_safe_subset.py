"""Writeable stopping-only rank-one proposals for the unchanged E6 encoder.

Uses old TRAIN data only. LP is a proposal surrogate; all saved-support action
and component claims are independently verified with exact rational arithmetic.
"""
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,json,struct,time
import numpy as np
from scipy.optimize import linprog
import shared147_recovery_v2 as m

def load_inputs(archive,selected_path,checkpoint):
    bank,targets,identity=m.load(archive)
    raw=selected_path.read_bytes()
    m.need(len(raw)==184016 and hashlib.sha256(raw).hexdigest()=='40fd80b1abb5f8ec8505a98296b27aad6bef917753d61889a1474bd0e0388e58','GAIN_PROJECTION')
    selected=json.loads(gzip.decompress(raw));gains={}
    for r in selected['rows']:
        key=r['world']+':physical:'+str(r['physical_id'])
        m.need(key in bank and key not in gains,'GAIN_FEATURE_JOIN')
        a=r['selected_alternative'];q={k:F(a[k]) for k in ('mean','hinge','calls','J_lower')}
        m.need(a['locally_safe'] is True and q['mean']>=0 and q['hinge']<=0 and q['calls']<=0,'LOCAL_SAFETY')
        m.need(q['J_lower']==q['mean']-5*q['hinge']-q['calls']/100 and q['J_lower']>0,'LOCAL_NDU')
        m.need(bank[key]['original']==r['parent_action'] and a['action']==r['selected_action'],'ACTION_JOIN')
        gains[key]={**r,'exact':q,'probability':F(r['reach'])}
    cp=checkpoint.read_bytes()
    m.need(len(cp)==172222 and hashlib.sha256(cp).hexdigest()=='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d','CHECKPOINT')
    model=json.loads(gzip.decompress(cp));n=model['network']
    parent=np.c_[np.asarray(n['w2'])[:3],np.asarray(n['b2'])[:3]]
    m.need(parent.shape==(3,49),'HEAD_LAYOUT')
    return bank,gains,model,parent,identity,selected['pooled_original']['baseline']

def search(bank,gains,parent,tick):
    keys=sorted(bank);H=np.array([[float(v) for v in bank[k]['h']] for k in keys]);safe={}
    for k,g in gains.items():
        item=bank[k];terminal=min((a for a in (0,4,5) if a in item['legal']),key=lambda a:(-item['scores'][a],a))
        if g['tick']==tick and item['original'] in (1,2,3) and g['selected_action']==terminal:safe[k]=g
    count=len(safe);dim=98+count;M=[];upper=[]
    if not count:return {'tick':tick,'safe_targets':0,'proposal_generated':False},None
    targetkeys=sorted(safe);objective=np.zeros(dim)
    for i,k in enumerate(targetkeys):objective[98+i]=-float(safe[k]['probability']*safe[k]['exact']['J_lower'])
    for idx,k in enumerate(keys):
        row=np.zeros(dim);row[:49]=-H[idx];M.append(row);upper.append(0.)
        item=bank[k]
        if item['original'] in (1,2,3) and k not in safe:
            terminal=max(item['scores'][a] for a in (0,4,5) if a in item['legal'])
            gap=item['scores'][item['original']]-terminal;m.need(gap>=0,'CONTINUATION_GAP')
            row=np.zeros(dim);row[:49]=H[idx];M.append(row);upper.append(float(gap*F(1023,1024)))
    for i,k in enumerate(targetkeys):
        item=bank[k];g=item['scores'][item['original']]-item['scores'][safe[k]['selected_action']]
        m.need(g>0,'SAFE_GAP')
        row=np.zeros(dim);row[:49]=[-float(v) for v in item['h']];row[98+i]=float(g*F(1025,1024))
        M.append(row);upper.append(0.)
    for j in range(49):
        row=np.zeros(dim);row[j]=1;row[49+j]=-1;M.append(row);upper.append(0.)
        row=np.zeros(dim);row[j]=-1;row[49+j]=-1;M.append(row);upper.append(0.)
    row=np.zeros(dim);row[49:98]=1;M.append(row);upper.append(.5)
    begin=time.perf_counter()
    lp=linprog(objective,A_ub=np.asarray(M),b_ub=np.asarray(upper),
               bounds=[(None,None)]*49+[(0,None)]*49+[(0,1)]*count,method='highs',
               options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    case={'tick':tick,'safe_targets':count,'LP_calls':1,'LP_status':int(lp.status),
          'LP_message':lp.message,'LP_wall_seconds':time.perf_counter()-begin,'proposal_generated':False}
    if not lp.success:return case,None
    child=np.asarray(parent-lp.x[:49],dtype='<f8')
    delta=[[F(float(child[i,j]))-F(float(parent[i,j])) for j in range(49)] for i in range(3)]
    norm2=sum((v*v for row in delta for v in row),F())
    changed=[];violations=[];minimum_margin=None;total={k:F() for k in ('mean','hinge','calls','J_lower')}
    for key in keys:
        item=bank[key];scores=list(item['scores'])
        for i in range(3):scores[1+i]+=sum((delta[i][j]*item['h'][j] for j in range(49)),F())
        action=min(item['legal'],key=lambda a:(-scores[a],a))
        if action!=item['original']:
            if key not in safe or action!=safe[key]['selected_action']:
                violations.append({'feature_ref':key,'parent':item['original'],'actual':action})
            else:
                g=safe[key];changed.append({'feature_ref':key,'parent':item['original'],'actual':action,
                    'reach':str(g['probability']),'conditional_gain':{k:str(v) for k,v in g['exact'].items()}})
                for k in total:total[k]+=g['probability']*g['exact'][k]/128
        margin=min(scores[action]-scores[b] for b in item['legal'] if b!=action)
        minimum_margin=margin if minimum_margin is None else min(minimum_margin,margin)
    valid=not violations and norm2<=1 and bool(changed) and total['J_lower']>0
    case.update(proposal_generated=True,exact_old_support_verified=not violations,action_violations=violations,
       changed_rows=len(changed),all_changed_rows=changed,stored_delta_norm_squared=m.wf(norm2),
       stored_delta_norm_display=float(norm2)**.5,minimum_winning_margin=m.wf(minimum_margin),
       pooled_exact_gains={k:m.wf(v) for k,v in total.items()},pooled_gain_display={k:float(v) for k,v in total.items()},
       CVaR_difference_upper_bound=m.wf(20*total['hinge']),actual_child_3x49_f64le_hex=child.tobytes().hex(),
       candidate_valid_in_ideal_anchor=valid)
    return case,child if valid else None

def main():
    p=argparse.ArgumentParser()
    for name in ('archive','selected','checkpoint','outdir'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.outdir.mkdir(parents=True,exist_ok=False)
    start,cpu=time.perf_counter(),time.process_time()
    bank,gains,model,parent,archive,baseline=load_inputs(a.archive,a.selected,a.checkpoint)
    protocol={'schema':'hepta.wsp.safe-stopping-subset.protocol.v1','frozen_before_LP':True,
       'search_ticks':list(range(6)),'support':'original 1386 positive-baseline TRAIN rows',
       'family':'common affine reduction of three continuation rows; fixed encoder, belief, terminal decoder',
       'logical_coordinates':147,'independent_coordinates':49,'L1_v_budget':'1/2','actual_stored_L2_budget':'1',
       'safe_rule':'only archived locally safe continuation-to-fixed-terminal-winner targets at the selected tick',
       'objective':'original reach times conditional J_lower times bounded stop progress; proposal surrogate only',
       'relative_margin':'1/1024','selection':'largest exact pooled J lower bound; ties smaller norm then tick',
       'forbidden':['TEST reads','production writes'],'qualification':'all saved actions exact, full Actor still required'}
    (a.outdir/'PROTOCOL.json').write_text(json.dumps(protocol,indent=2,sort_keys=True)+'\n')
    cases=[];accepted=[]
    for tick in range(6):
        case,child=search(bank,gains,parent,tick);cases.append(case)
        print(json.dumps({'tick':tick,'safe_targets':case['safe_targets'],'changed_rows':case.get('changed_rows'),
          'valid':case.get('candidate_valid_in_ideal_anchor'),'violations':len(case.get('action_violations',[]))}),flush=True)
        if child is not None:
            g=case['pooled_exact_gains']['J_lower'];n=case['stored_delta_norm_squared']
            accepted.append((F(int(g['numerator']),int(g['denominator'])),-F(int(n['numerator']),int(n['denominator'])),-tick,child))
    selected=max(accepted,key=lambda x:x[:3]) if accepted else None
    result={'schema':'hepta.wsp.safe-stopping-subset.result.v1','protocol':m.pin((a.outdir/'PROTOCOL.json').read_bytes()),
       'source':m.pin(Path(__file__).read_bytes()),'source_archive':archive,'cases':cases,'baseline':baseline,
       'selected_tick':None if selected is None else -selected[2],'new_model_forwards':0,'new_PMF_calls':0,
       'TEST_reads':0,'production_checkpoint_writes':0,'actual_BLAS_verified':False,
       'new_world_quality_verified':False,'production_eligible':False,
       'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start}
    if selected is not None:
        tick=-selected[2];child=selected[3];n=model['network']
        original_belief=[list(n['w2'][3]),n['b2'][3]]
        for i in range(3):n['w2'][i]=child[i,:48].tolist();n['b2'][i]=float(child[i,48])
        m.need([n['w2'][3],n['b2'][3]]==original_belief,'BELIEF_UNCHANGED')
        proposal={'schema':'hepta.wsp.e6-head-stop-proposal.v1',
          'parent_sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d',
          'head_order':'WAIT,READ,REPAIR; each 48 W2 entries then B2','tick':tick,
          'new_head_f64le_hex':child.tobytes().hex(),'adoption_authorized':False}
        (a.outdir/'HEAD_STOP_PROPOSAL.private.json').write_text(json.dumps(proposal,indent=2)+'\n')
        candidate=gzip.compress((json.dumps(model,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode(),mtime=0)
        (a.outdir/'E6_STOP_SUBSET_CANDIDATE.private.json.gz').write_bytes(candidate)
        result['candidate_checkpoint']=m.pin(candidate)
    for path,pin0 in ((a.archive,archive),(a.selected,{'bytes':184016,'sha256':'40fd80b1abb5f8ec8505a98296b27aad6bef917753d61889a1474bd0e0388e58'}),
        (a.checkpoint,{'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'})):
        m.need(m.pin(path.read_bytes())==pin0,'INPUT_UNCHANGED')
    (a.outdir/'RESULT.private.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'selected_tick':result['selected_tick'],'CPU_seconds':result['CPU_seconds'],
                     'wall_seconds':result['wall_seconds'],'candidate_checkpoint':result.get('candidate_checkpoint')}),flush=True)

if __name__=='__main__':main()
