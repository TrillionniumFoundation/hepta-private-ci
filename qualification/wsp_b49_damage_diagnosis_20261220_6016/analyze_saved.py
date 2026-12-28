"""Exact additive analysis of fixed saved B49 results; no model execution."""
from pathlib import Path
import hashlib,json,math,os,resource,signal,stat,struct,time
from fractions import Fraction as F

ROOT=Path(__file__).resolve().parent
def pin(b): return hashlib.sha256(b).hexdigest()
def record(f): return {'numerator':str(f.numerator),'denominator':str(f.denominator),'display_float':float(f)}
def finite_word(b,offset=0):
    x=struct.unpack_from('<d',b,offset)[0]
    if not math.isfinite(x): raise ValueError('finite saved word required')
    return F.from_float(x)
def weights(raw):
    n=struct.unpack_from('<Q',raw)[0];h=json.loads(raw[8:8+n]);start=8+n
    assert h['network.w2']['shape']==[4,48] and h['network.b2']['shape']==[4]
    assert h['network.w2']['dtype']==h['network.b2']['dtype']=='F32'
    w=struct.unpack_from('<48f',raw,start+h['network.w2']['data_offsets'][0]+3*48*4)
    b=struct.unpack_from('<f',raw,start+h['network.b2']['data_offsets'][0]+3*4)[0]
    assert all(math.isfinite(x) for x in (*w,b))
    return [F.from_float(x) for x in (*w,b)]
def write_new(path,value):
    b=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'bytes':len(b),'sha256':pin(b)}
def main():
    for k,v in [(resource.RLIMIT_CPU,(8,9)),(resource.RLIMIT_AS,(268435456,268435456)),(resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
    def timeout(*_):raise TimeoutError('fixed analysis wall limit')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(12)
    wall,cpu=time.monotonic(),time.process_time()
    protocol=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_text())
    assert pin(Path(__file__).read_bytes())==protocol['worker_sha256']
    write_new(ROOT/'EXECUTION_CLAIM.json',{'key':protocol['key'],'new_model_calls':0,'automatic_retry':False})
    raw={}
    for name,r in protocol['inputs'].items():
        b=Path(r['path']).read_bytes();assert len(b)==r['bytes'] and pin(b)==r['sha256'];raw[name]=b
    original=json.loads(raw['result']);assert original['summary']=={'action_changes':91,'baseline_matches':2267,'both_incorrect':16,'candidate_matches':2186,'corrections':5,'regressions':86,'rows':2288}
    old,new=weights(raw['baseline_weights']),weights(raw['candidate_weights']);delta=[b-a for a,b in zip(old,new)]
    h=raw['hidden'];mask=raw['masks'];rows=[];summaries={};products=0
    for group,positions in [('corrections',original['correction_positions']),('regressions',original['regression_positions'])]:
        signed=[F(0)]*49;absolute=[F(0)]*49;transitions={};signs={k:0 for k in ['logit_positive','logit_negative','logit_zero','probability_positive','probability_negative','probability_zero']}
        residuals=[]
        for i in positions:
            contributions=[delta[j]*finite_word(h,(i*48+j)*8) for j in range(48)]+[delta[48]];products+=48
            exact=sum(contributions,F(0));saved=finite_word(raw['new_out'],(i*4+3)*8)-finite_word(raw['old_out'],(i*4+3)*8)
            pdiff=finite_word(raw['new_p'],i*8)-finite_word(raw['old_p'],i*8)
            for name,value in [('logit',saved),('probability',pdiff)]:signs[name+('_positive' if value>0 else '_negative' if value<0 else '_zero')]+=1
            legal=[a for a in range(6) if mask[6*i+a]];qa=[[finite_word(raw[name],(i*6+a)*8) for a in range(6)] for name in ['old_q','new_q']]
            actions=[max(legal,key=lambda a:q[a]) for q in qa]
            margin=[q[a]-max(q[c] for c in legal if c!=a) for q,a in zip(qa,actions)]
            key=str(actions[0])+'->'+str(actions[1]);transitions[key]=transitions.get(key,0)+1
            residuals.append(abs(saved-exact))
            for j,v in enumerate(contributions):signed[j]+=v;absolute[j]+=abs(v)
            rows.append({'group':group,'position':i,'action_before':actions[0],'action_after':actions[1],'exact_affine_delta':record(exact),'saved_logit_delta':record(saved),'floating_reduction_residual':record(saved-exact),'saved_probability_delta':record(pdiff),'winner_margin_before_after':[record(v) for v in margin],'coordinate_contributions':[record(v) for v in contributions]})
        coordinate=[{'coordinate':('b2[3]' if j==48 else f'w2[3,{j}]'),'index':j,'mean_signed':record(signed[j]/len(positions)),'mean_absolute':record(absolute[j]/len(positions))} for j in range(49)]
        order=sorted(range(49),key=lambda j:(-absolute[j],j))
        summaries[group]={'rows':len(positions),'transitions':transitions,'signs':signs,'all_coordinates_in_original_order':coordinate,'ranked_by_mean_absolute_contribution':order,'maximum_absolute_reduction_residual':record(max(residuals))}
    assert len(rows)==91 and products==4368 and {r['position'] for r in rows}==set(original['action_change_positions'])
    for name,r in protocol['inputs'].items():assert Path(r['path']).read_bytes()==raw[name]
    detail=write_new(ROOT/'PER_STATE_EXACT_CONTRIBUTIONS.json',{'rows':rows,'coordinate_order':[('b2[3]' if j==48 else f'w2[3,{j}]') for j in range(49)]})
    result={'schema':'hepta.b49-saved-damage-diagnosis.v1','status':'COMPLETE_SAVED_VALUE_ANALYSIS','summary':summaries,'exact_contribution_products':products,'changed_rows':91,'saved_winner_margins':182,'inputs_before_after_identical':True,'new_model_head_exp_optimizer_DP_calls':0,'quality_admission':False,'independent_quality_trial':False,'details':detail,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    write_new(ROOT/'RESULT.json',result);signal.alarm(0)
    print(json.dumps({'status':result['status'],'rows':91,'exact_products':products,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],'groups':{k:{'transitions':v['transitions'],'signs':v['signs'],'top5':v['ranked_by_mean_absolute_contribution'][:5]} for k,v in summaries.items()}},ensure_ascii=False))
if __name__=='__main__':main()
