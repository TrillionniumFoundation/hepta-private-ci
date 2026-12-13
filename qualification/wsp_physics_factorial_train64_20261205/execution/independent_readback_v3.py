"""Independent exact-DP/readout audit. No producer imports or model forwards."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import traceback

ROOT=Path(__file__).resolve().parent
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
ARMS=('LL','LR','RL','RR')
COUNTS=Counter();PINS={}


def check(ok,label):
    if not ok:raise AssertionError(label)
    COUNTS[label]+=1


def sha(raw):return hashlib.sha256(raw).hexdigest()


def read(path,expected=None):
    path=Path(path);raw=path.read_bytes();identity={'bytes':len(raw),'sha256':sha(raw)}
    if expected is not None:check(identity['bytes']==expected['bytes'] and identity['sha256']==expected['sha256'],'pinned_bytes')
    key=str(path)
    if key in PINS:check(PINS[key]==identity,'reread_identity')
    else:PINS[key]=identity
    return raw


def doc(path,expected=None):return json.loads(read(path,expected))


def floats(encoded,n):
    raw=bytes.fromhex(encoded);check(len(raw)==8*n,'encoded_width')
    v=struct.unpack('<'+'d'*n,raw);check(all(math.isfinite(x) for x in v),'finite_words');return v


def qs(encoded,n):return tuple(F(x) for x in floats(encoded,n))


def packed(values):return struct.pack('<'+'d'*len(values),*values)


def band(v):return F(v['lo']),F(v['hi'])


def minus(a,b):return a[0]-b[1],a[1]-b[0]


def plus(a,b):return a[0]+b[0],a[1]+b[1]


def intersection(a,b):
    c=max(a[0],b[0]),min(a[1],b[1]);check(c[0]<=c[1],'nonempty_coupled_intersection');return c


def simplex(prob,values,upper):
    # Dual breakpoints for continuous knapsack, independent of greedy fill.
    check(1<=len(prob)==len(values)<=3,'finite_branch_shape')
    check(all(0<=lo<=hi<=1 for lo,hi in prob),'probability_enclosures')
    residual=1-sum(p[0] for p in prob);capacity=[p[1]-p[0] for p in prob]
    check(0<=residual<=sum(capacity),'unit_simplex_feasible')
    v=[-x for x in values] if upper else values
    base=sum((p[0]*x for p,x in zip(prob,v)),F())
    optimum=max(t*residual-sum((c*max(F(),t-x) for c,x in zip(capacity,v)),F()) for t in set(v))
    return -(base+optimum) if upper else base+optimum


def propagate(edges,values,fees):
    probs=[p for j,p,f in edges]
    lo=[values[j][0]-(f if fees else 0) for j,p,f in edges]
    hi=[values[j][1]-(f if fees else 0) for j,p,f in edges]
    return simplex(probs,lo,False),simplex(probs,hi,True)


def terminal(node,action):
    lo,hi=node['p']
    if action==0:return F(),F()
    if action==4:return 1-2*hi,1-2*lo
    if action==5:return 2*lo-1,2*hi-1
    raise AssertionError('not a terminal action')


def qvalue(node,action,values):
    return terminal(node,action) if action in (0,4,5) else propagate(node['edges'][action],values,True)


def paired(nodes):
    n=len(nodes);old=[None]*n;new=[None]*n;delta=[None]*n
    order=sorted(range(n),key=lambda i:(nodes[i]['tick'],i),reverse=True)
    for i in order:
        node=nodes[i];a,b=node['old'],node['new'];old[i]=qvalue(node,a,old);new[i]=qvalue(node,b,new)
        direct=minus(new[i],old[i])
        if a==b:
            coupled=(F(),F()) if a in (0,4,5) else propagate(node['edges'][a],delta,False)
        elif a in (0,4,5) and b in (0,4,5):
            sign={0:0,4:-1,5:1};c=sign[b]-sign[a]
            endpoints=[c*(2*p-1) for p in node['p']];coupled=min(endpoints),max(endpoints)
        else:
            advantage=minus(qvalue(node,b,old),old[i])
            coupled=advantage if b in (0,4,5) else plus(advantage,propagate(node['edges'][b],delta,False))
        delta[i]=intersection(direct,coupled)
    return old,new,delta


def validate_rows(rows,oldrows,network):
    check(len(rows)==len(oldrows),'old_full_state_count');nodes=[]
    unchanged=('native_state_index','state','state_key_hex','state_sha256','legal','branches','reference_endpoint_f64_le_hex',
               'baseline_action','baseline_scores_f64_le_hex','feature_public_f64_le_hex','feature_mass_f64_le_hex',
               'feature_bank_f64_le_hex','feature_hidden_f64_le_hex','feature_out_f64_le_hex')
    for index,(row,prior) in enumerate(zip(rows,oldrows)):
        for k in unchanged:check(row[k]==prior[k],'old_environment_and_baseline_'+k)
        check(row['native_state_index']==index and sha(bytes.fromhex(row['state_key_hex']))==row['state_sha256'],'state_binding')
        check(row['feature_scores_bit_identical_to_native_node'] and row['candidate_feature_scores_bit_identical_to_native_node'],'native_trace_assertions')
        hidden=floats(row['candidate_hidden_f64_le_hex'],48);out=floats(row['candidate_out_f64_le_hex'],4)
        check(all(abs(h)<=1 for h in hidden),'hidden_bounded')
        calculated=[]
        for weights,bias in zip(network['w2'],network['b2']):
            total=0.
            for weight,x in zip(weights,hidden):total=total+weight*x
            calculated.append(total+bias)
        check(packed(calculated)==bytes.fromhex(row['candidate_out_f64_le_hex']),'actual_head_binary64_word_replay')
        p=1./(1.+math.exp(-max(-700.,min(700.,out[3]))))
        scores=[0.,out[0],out[1],out[2],1.-2.*p,2.*p-1.]
        check(packed(scores)==bytes.fromhex(row['candidate_scores_f64_le_hex']),'actual_score_binary64_word_replay')
        legal=row['legal'];check(len(legal)==6 and all(type(v) is bool for v in legal),'legal_mask')
        winner=max((a for a in range(6) if legal[a]),key=lambda a:(scores[a],-a))
        check(winner==row['candidate_action'],'candidate_legal_lex_argmax')
        check(legal[row['baseline_action']],'baseline_legal')
        for field,n in [('candidate_mass',33),('candidate_bank',9)]:floats(row[field+'_f64_le_hex'],n)
        check(packed(floats(row['candidate_policy_endpoint_f64_le_hex'],1))==packed([floats(row['candidate_bank_f64_le_hex'],9)[7]]),'candidate_endpoint_bank_binding')
        check(packed(floats(row['baseline_policy_endpoint_f64_le_hex'],1))==packed([floats(row['feature_bank_f64_le_hex'],9)[7]]),'baseline_endpoint_bank_binding')
        endpoint=qs(row['reference_endpoint_f64_le_hex'],2);check(0<=endpoint[0]<=endpoint[1]<=1,'endpoint_domain')
        edges=defaultdict(list)
        for edge in row['branches']:
            action=edge['action'];child=edge['next_native_state_index'];fee,=qs(edge['fee_f64_le_hex'],1)
            check(action in (1,2,3) and legal[action] and 0<=child<len(rows),'edge_domain')
            check(rows[child]['state']['tick']>row['state']['tick'],'strict_tick_DAG')
            check(fee>=0 and fee==F(rows[child]['state']['charges']-row['state']['charges']),'actual_fee_word')
            prob=qs(edge['normalized_probability_f64_le_hex'],2)
            edges[action].append((child,prob,fee))
        check(set(edges)=={a for a in (1,2,3) if legal[a]},'all_legal_edges')
        nodes.append({'tick':row['state']['tick'],'p':endpoint,'edges':edges,'old':row['baseline_action'],'new':winner})
    return nodes


def means(worlds):
    return tuple(sum((F(w['root_gain_exact'][i]) for w in worlds),F())/64 for i in (0,1))


def main():
    output=ROOT/'independent_v3';output.mkdir(mode=0o700)
    start=time.perf_counter();cpu=time.process_time();result={'schema':'hepta.physics-independent-readback.v1','status':'running','worlds':[],
        'neural_forwards':0,'optimization_calls':0,'new_draws':0,'producer_imports':False,'full_encoder_independently_replayed':False}
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('independent 210s wall cap')))
    signal.setitimer(signal.ITIMER_REAL,210)
    try:
        plan=doc(ROOT/'EXECUTION_PLAN_v3.json');check(plan['independent_readback_sha256']==sha(read(Path(__file__))),'preexecution_checker_seal')
        record=doc(ROOT/'native_v3/RESULT.json');check(record['status']=='PASS' and record['complete_planned_batch'],'complete_native_batch')
        check(record['execution_plan']['sha256']==sha(read(ROOT/'EXECUTION_PLAN_v3.json')),'native_execution_plan_identity')
        built=doc(plan['build_result']['path'],plan['build_result']);check(built['status']=='PASS','native_build_pass')
        read(built['binary']['path'],built['binary'])
        for item in built['source_identity']['files']:read(ROOT/'reader-stage'/item['path'],item)
        menu=doc(ROOT/'physics_menu.json');check(sha(read(ROOT/'physics_menu.json'))==plan['physics_menu_sha256'],'menu_seal')
        model=doc(ROOT/'inputs/TRAINED_MODEL.json');check(sha(read(ROOT/'inputs/TRAINED_MODEL.json'))==menu['original_sha256'],'true_trained_original')
        network=model['network'];original_words=packed([x for row in network['w1'] for x in row]+network['b1']+[x for row in network['w2'] for x in row]+network['b2'])
        check(len(original_words)==4324*8 and sha(original_words)==menu['network_f64le_sha256'],'network_word_identity')
        reference=read(ROOT/'inputs/ENVIRONMENT_REFERENCE.json');check(sha(reference)==menu['environment_reference_sha256'],'fixed_reference')
        oldraw=read(FEATURE/'extraction/RESULT.json');check(sha(oldraw)=='0cd5ee7a7988fd7426732e3ef8a939ef8f9495b3921d14198a7386776a10bbb5','old_extraction_receipt_pin')
        oldrecord=json.loads(oldraw);check(oldrecord['status']=='PASS' and oldrecord['worlds']==64,'old_complete_feature_qualification')
        oldcalls={c['ordinals'][0]:c for c in oldrecord['calls']}
        check(len(record['calls'])==128 and len(record['worlds'])==256,'fixed_batch_shape')
        callindex={(c['arm'],c['ordinals'][0]):c for c in record['calls']}
        check(len(callindex)==128,'no_duplicate_calls')
        primaryrows={(w['arm'],w['ordinal']):w for w in record['worlds']}
        for arm in ARMS:
            proposal=read(ROOT/f'proposals/{arm}.json');entry=next(c for c in menu['candidates'] if c['arm']==arm)
            check(sha(proposal)==entry['sha256'] and len(proposal)==entry['bytes'],'candidate_identity')
            proposal=json.loads(proposal);pn=proposal['network']
            proposal_words=packed([x for row in pn['w1'] for x in row]+pn['b1']+[x for row in pn['w2'] for x in row]+pn['b2'])
            check(proposal_words==original_words,'all_neural_parameter_words_protected')
            for first in range(0,64,2):
                call=callindex[arm,first];check(call['exit_code']==0 and call['child_reaped'] and call['error'] is None,'successful_reaped_child')
                raw=gzip.decompress(read(call['response']['compressed']['path'],call['response']['compressed']))
                check(sha(raw)==call['response']['raw_sha256'] and len(raw)==call['response']['raw_bytes'],'raw_response_identity')
                response=json.loads(raw)
                request=gzip.decompress(read(call['request']['compressed']['path'],call['request']['compressed']))
                check(sha(request)==call['request']['raw_sha256']==response['request_sha256'],'request_response_binding')
                request=json.loads(request)
                check(response['source_identity']==dict(built['source_identity'],schema='hepta.named-compiled-source.v1') and response['candidate_sha256']==entry['sha256'],'source_candidate_binding')
                check(request['expected_implementation_sha256']==built['source_identity']['implementation_sha256'],'request_source_binding')
                check(sha(request['original_json'].encode())==menu['original_sha256'] and sha(request['candidate_json'].encode())==entry['sha256'],'request_model_bytes')
                check(sha(request['environment_reference_json'].encode())==menu['environment_reference_sha256'],'request_reference_bytes')
                priorcall=oldcalls[first];priorraw=gzip.decompress(read(priorcall['response']['path'],priorcall['response']))
                check(sha(priorraw)==priorcall['response_sha256'],'old_raw_response_identity');prior=json.loads(priorraw)
                check(len(response['worlds'])==len(prior['worlds'])==2,'response_pair_shape')
                for offset,world in enumerate(response['worlds']):
                    ordinal=first+offset;oldworld=prior['worlds'][offset];quality=response['quality']['worlds'][offset];stored=primaryrows[arm,ordinal]
                    expected=menu['train_schedules'][ordinal];public=read(ROOT/f'inputs/TRAIN64_PUBLIC/train_fit53_{ordinal:04d}_PUBLIC.json')
                    check(sha(public)==expected['sha256']==world['public_sha256']==oldworld['public_sha256']==quality['public_sha256'],'public_ordinal_identity')
                    check(request['worlds'][offset]['public_json'].encode()==public,'request_public_bytes')
                    check(world['environment_graph_sha256']==oldworld['environment_graph_sha256']==quality['environment_graph_sha256'],'fixed_environment_graph')
                    nodes=validate_rows(world['rows'],oldworld['rows'],network);old,new,delta=paired(nodes)
                    root=delta[0];native=band(quality['root_gross_gain'])
                    check(native[0]<=root[0]<=root[1]<=native[1],'native_root_contains_independent')
                    check(quality==stored['native_quality'],'stored_native_quality_binding')
                    check(len(nodes)==quality['states_enumerated']==quality['states_checked']==stored['states'],'complete_state_coverage')
                    changed=sum(n['old']!=n['new'] for n in nodes);negative=sum(hi<0 for lo,hi in delta);unresolved=sum(lo<0<=hi for lo,hi in delta)
                    check(changed==quality['changed_actions']==stored['changed_actions'],'actual_action_change_count')
                    check(quality['certified_negative_states']<=negative,'native_negatives_supported')
                    if quality['accepted']:check(all(lo>=0 for lo,hi in delta),'native_noninferiority_supported')
                    if 'counterexample_or_unresolved_state' in quality:
                        witness=quality['counterexample_or_unresolved_state'];index=witness['native_state_index']
                        check(world['rows'][index]['state_sha256']==witness['state_sha256'],'native_failure_state_binding')
                        lo,hi=band(witness['joint_delta']);check(lo<=delta[index][0]<=delta[index][1]<=hi,'native_failure_interval_contains_independent')
                    result['worlds'].append({'arm':arm,'ordinal':ordinal,'world_id':world['world_id'],'states':len(nodes),
                        'changed_actions':changed,'negative_states':negative,'unresolved_states':unresolved,
                        'native_negative_states':quality['certified_negative_states'],'native_unresolved_states':quality['unresolved_states'],
                        'root_gain_exact':list(map(str,root)),'native_root_gain_exact':list(map(str,native)),
                        'baseline_root_exact':list(map(str,old[0])),'candidate_root_exact':list(map(str,new[0]))})
            print(json.dumps({'completed_arm':arm,'candidate_worlds':len(result['worlds']),'cpu_seconds':time.process_time()-cpu}),flush=True)
        summaries={};allmeans={}
        for arm in ARMS:
            worlds=[w for w in result['worlds'] if w['arm']==arm];check(len(worlds)==64 and sum(w['states'] for w in worlds)==29215,'all64_complete_graphs')
            mean=means(worlds);allmeans[arm]=mean
            native=tuple(sum((F(w['native_root_gain_exact'][i]) for w in worlds),F())/64 for i in (0,1))
            check(list(map(str,native))==record['arm_summary'][arm]['uniform_root_mean']['exact'],'exact_native_mean_aggregation')
            summaries[arm]={'mean_exact':list(map(str,mean)),'mean_display':list(map(float,mean)),
                'native_mean_exact':list(map(str,native)),'states':sum(w['states'] for w in worlds),
                'changed_actions':sum(w['changed_actions'] for w in worlds),'negative_states':sum(w['negative_states'] for w in worlds),
                'unresolved_states':sum(w['unresolved_states'] for w in worlds),
                'native_negative_states':sum(w['native_negative_states'] for w in worlds),
                'positive_root_lower':sum(F(w['root_gain_exact'][0])>0 for w in worlds),
                'negative_root_upper':sum(F(w['root_gain_exact'][1])<0 for w in worlds)}
        result['summary']=summaries;contrasts={}
        for name,coeff in {'reset_at_learned_active':{'LR':1,'LL':-1},'active_at_learned_reset':{'RL':1,'LL':-1},
                           'both_vs_generated_learned':{'RR':1,'LL':-1},'interaction':{'RR':1,'RL':-1,'LR':-1,'LL':1}}.items():
            bounds=[F(),F()];nativebounds=[F(),F()]
            for arm,c in coeff.items():
                for i in (0,1):
                    j=i if c>=0 else 1-i;bounds[i]+=c*allmeans[arm][j];nativebounds[i]+=c*F(summaries[arm]['native_mean_exact'][j])
            check(list(map(str,nativebounds))==record['factorial_contrasts'][name]['exact'],'exact_factorial_aggregation')
            contrasts[name]={'exact':list(map(str,bounds)),'display':list(map(float,bounds))}
        result['factorial_contrasts']=contrasts
        result['regenerated_LL_no_action_change_gate']=summaries['LL']['changed_actions']==0
        check(result['regenerated_LL_no_action_change_gate']==record['regenerated_LL_no_action_change_gate'],'control_gate_identity')
        result['status']='PASS'
    except BaseException as error:result['status']='FAIL';result['error']=repr(error);result['traceback']=traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path,expected in list(PINS.items()):read(path,expected)
            result['inputs_unchanged']=True
        except BaseException as error:result['status']='FAIL';result['inputs_unchanged']=False;result['final_identity_error']=repr(error)
        result['checks']=dict(COUNTS);result['check_count']=sum(COUNTS.values());result['input_pins']=PINS
        result['wall_seconds']=time.perf_counter()-start;result['cpu_seconds']=time.process_time()-cpu
        result['conditional_on_qualified_reference_enclosures']=True
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        with (output/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps({'status':result['status'],'sha256':sha(raw),'bytes':len(raw),'check_count':result['check_count'],
                          'wall_seconds':result['wall_seconds'],'cpu_seconds':result['cpu_seconds'],'error':result.get('error'),
                          'summary':result.get('summary'),'factorial_contrasts':result.get('factorial_contrasts')},sort_keys=True),flush=True)
    if result['status']!='PASS':raise SystemExit(2)


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    main()
