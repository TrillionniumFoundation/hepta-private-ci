#!/usr/bin/env python3
"""No producer imports: greedy simplex extrema and iterative exact Bellman checks."""
from collections import deque
from fractions import Fraction as R
from pathlib import Path
import argparse, datetime, gzip, hashlib, json, math, resource, struct, sys, time

S=1<<32
EPS=R(1,1<<20)
PRODUCER_SEAL_SHA='f9245ebec05330c59d43648732c77768058445bba4f0fa92ba15ee96e3957785'
PRODUCER_RESULT_SHA='69d673edc94c64c2741971e90e9ad11a27860a5e4c5781791be2b51f5c26050d'
TERMINAL=(0,4,5)

def demand(condition,message):
    if not condition: raise ValueError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def unpack(text,count):
    raw=bytes.fromhex(text)
    demand(len(raw)==8*count,'F64 word length')
    values=struct.unpack('<'+'d'*count,raw)
    demand(all(math.isfinite(x) for x in values),'nonfinite native word')
    return tuple(R(x) for x in values)

def q32(text):
    value,=unpack(text,1)
    demand(0<=value<=1,'fee range')
    integer,rest=divmod(value.numerator*S,value.denominator)
    twice=2*rest
    return integer+(twice>value.denominator or (twice==value.denominator and integer%2==1))

def extremum(probabilities,values,maximize):
    demand(1<=len(probabilities)==len(values)<=3,'simplex dimension')
    demand(all(0<=lo<=hi<=1 for lo,hi in probabilities),'probability box')
    demand(sum(lo for lo,hi in probabilities)<=1<=sum(hi for lo,hi in probabilities),'empty simplex-box')
    p=[lo for lo,hi in probabilities]
    left=1-sum(p)
    for i in sorted(range(len(values)),key=lambda i:(values[i],i),reverse=maximize):
        taken=min(left,probabilities[i][1]-p[i])
        p[i]+=taken;left-=taken
    demand(left==0 and sum(p)==1,'greedy mass allocation')
    return sum(p[i]*values[i] for i in range(len(values)))

def expectation(probabilities,values):
    demand(all(lo<=hi for lo,hi in values),'value interval order')
    return extremum(probabilities,[v[0] for v in values],False),extremum(probabilities,[v[1] for v in values],True)

def terminal(action,p,c,clipped=True):
    demand(action in TERMINAL and c>=0,'terminal domain')
    cost=R(c,S)
    if action==0:
        value=max(R(-1),-cost) if clipped else -cost
        return value,value
    win=max(R(-1),1-cost) if clipped else 1-cost
    loss=max(R(-1),-1-cost) if clipped else -1-cost
    values=[loss+(win-loss)*x if action==5 else win+(loss-win)*x for x in p]
    return min(values),max(values)

def maximum(values):
    demand(bool(values),'empty legal set')
    return max(v[0] for v in values.values()),max(v[1] for v in values.values())

def unique(values):
    winners=[]
    for action in sorted(values):
        gap=values[action][0]-max(v[1] for a,v in values.items() if a!=action)
        if gap>0: winners.append({'action':action,'gap_exact':str(gap),'gap_display':float(gap),'gap_over_epsilon':gap>EPS})
    demand(len(winners)<=1,'multiple strict winners')
    return winners[0] if winners else None

def band(value):
    return {'exact':[str(v) for v in value],'display':[float(v) for v in value]}

def controls():
    demand(expectation([(R(0),R(1)),(R(0),R(1))],[(R(1),R(2)),(R(3),R(4))])==(R(1),R(4)),'free simplex')
    demand(expectation([(R(1,4),R(3,4))]*2,[(R(-2),R(-2)),(R(4),R(4))])==(R(-1,2),R(5,2)),'bound mass')
    p=[(R(1,10),R(3,5)),(R(1,5),R(7,10)),(R(0),R(1,2))]
    demand(expectation(p,[(R(-1),)*2,(R(2),)*2,(R(5),)*2])==(R(1,5),R(16,5)),'three-branch ordering')
    demand(expectation([(R(3,10),R(1))],[(R(-2),R(3))])==(R(-2),R(3)),'single branch')
    demand(expectation([(R(0),R(1,2)),(R(1),R(1))],[(R(-9),R(9)),(R(2),R(2))])==(R(2),R(2)),'upper-positive but forced zero')
    rejected=False
    try: expectation([(R(3,5),R(1))]*2,[(R(0),R(0))]*2)
    except ValueError: rejected=True
    demand(rejected,'infeasible simplex refusal')
    fair=(R(1,2),R(1,2))
    demand(terminal(5,fair,3*S//4)[0]-terminal(0,fair,3*S//4)[0]==R(3,8),'clip control')
    demand(terminal(5,fair,3*S//4,False)[0]-terminal(0,fair,3*S//4,False)[0]==0,'linear sunk cost')
    demand(unique({0:(R(0),R(0)),1:(R(0),R(0))}) is None,'true tie')
    demand(unique({0:(R(0),R(1)),1:(R(1,2),R(3,2))}) is None,'overlap')
    return {'status':'PASS','checks':10}

def graph(world):
    rows=world['rows']; n=len(rows);edges=[];posteriors=[]
    hasher=hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    native_score_checks=0
    for i,row in enumerate(rows):
        demand(row['native_state_index']==i,'native index')
        raw=bytes.fromhex(row['state_key_hex'])
        demand(sha(raw)==row['state_sha256'] and json.loads(raw)==row['state'],'state bytes')
        demand(len(row['legal'])==6 and all(row['legal'][a] for a in TERMINAL),'terminal legal set')
        demand(0<=row['state']['tick']<=6,'tick domain')
        posterior=unpack(row['endpoint_f64_le_hex'],2)
        demand(0<=posterior[0]<=posterior[1]<=1,'endpoint interval');posteriors.append(posterior)
        for which in ('baseline','candidate'):
            scores=unpack(row[which+'_scores_f64_le_hex'],6)
            action=max((a for a in range(6) if row['legal'][a]),key=lambda a:(scores[a],-a))
            demand(action==row[which+'_action'],'retained native argmax');native_score_checks+=1
        groups={1:[],2:[],3:[]}
        for edge in row['branches']:
            a,j=edge['action'],edge['next_native_state_index']
            demand(a in groups and row['legal'][a] and 0<=j<n,'legal continuation edge')
            demand(rows[j]['state']['tick']>row['state']['tick'],'acyclic tick advance')
            fee=q32(edge['fee_f64_le_hex']);demand(fee==edge['fee_q32'],'Q32 fee word')
            p=unpack(edge['probability_f64_le_hex'],2)
            demand(0<=p[0]<=p[1]<=1,'edge probability')
            groups[a].append((j,fee,p,edge))
        for a,group in groups.items():
            demand(bool(group)==row['legal'][a],'complete action branches')
            if group: demand(expectation([x[2] for x in group],[(R(0),R(0))]*len(group))==(R(0),R(0)),'normalized law')
        edges.append(groups)
        hasher.update(struct.pack('<QQ',i,len(raw)));hasher.update(raw)
        hasher.update(bytes.fromhex(row['endpoint_f64_le_hex']))
        for a in (1,2,3):
            hasher.update(struct.pack('<QQ',a,len(groups[a])))
            for j,fee,p,edge in groups[a]:
                hasher.update(struct.pack('<Q',j));hasher.update(bytes.fromhex(edge['probability_f64_le_hex']));hasher.update(bytes.fromhex(edge['fee_f64_le_hex']))
    demand(hasher.hexdigest()==world['environment_graph_sha256'],'environment graph digest')
    return rows,edges,posteriors,native_score_checks

def closure(rows,edges,seeds,mode):
    found=set(seeds);queue=deque(sorted(found))
    while queue:
        i,c=queue.popleft()
        for a in (1,2,3):
            for j,fee,p,raw in edges[i][a]:
                if mode=='upper' and p[1]<=0:continue
                if mode=='lower' and p[0]<=0:continue
                key=(j,c+fee)
                demand(key[1]<=6*S,'cumulative Q32 domain')
                if key not in found:
                    found.add(key);queue.append(key);demand(len(found)<=65536,'context limit')
    return found

def check_path(path,target,edges):
    current=(0,0)
    for step in path:
        demand((step['from_state'],step['from_cost_q32'])==current,'path does not join')
        a=step['action']; next_key=(step['to_state'],step['to_cost_q32'])
        matched=[(j,fee,p) for j,fee,p,raw in edges[current[0]][a]
                 if j==next_key[0] and current[1]+fee==next_key[1] and fee==step['fee_q32'] and band(p)==step['probability_band']]
        demand(bool(matched) and all(p[0]>0 for j,fee,p in matched),'path is not positive lower support')
        current=next_key
    demand(current==target,'path target mismatch')

def check_world(world,summary,table):
    rows,edges,p,native_scores=graph(world)
    domain=closure(rows,edges,{(i,0) for i in range(len(rows))},'all')
    stored={(i,x['cost_q32']) for i,row in enumerate(rows) for x in row['contexts']}
    demand(sum(len(row['contexts']) for row in rows)==len(stored) and stored==domain,'complete frozen cost closure')
    upper=closure(rows,edges,{(0,0)},'upper');lower=closure(rows,edges,{(0,0)},'lower')
    demand(lower<=upper<=domain,'root set relations')
    domains={'all_seed_closure':domain,'zero_cost_states':{(i,0) for i in range(len(rows))},'root_possible':upper,'root_certified':lower}
    demand(summary['domain_counts']=={k:len(v) for k,v in domains.items()},'domain counts')
    demand(summary['graph_sha256']==world['environment_graph_sha256'] and summary['public_sha256']==world['public_sha256'] and summary['world_id']==world['world_id'],'world identity')
    order=sorted(range(len(rows)),key=lambda i:(rows[i]['state']['tick'],i),reverse=True)
    costs={i:[] for i in range(len(rows))}
    for i,c in domain:costs[i].append(c)
    linearQ={};linearV={};nduQ={};nduV={}
    qchecks=0
    for i in order:
        linear={}
        for a,legal in enumerate(rows[i]['legal']):
            if not legal:continue
            if a in TERMINAL:linear[a]=terminal(a,p[i],0,False)
            else:
                group=edges[i][a]
                linear[a]=expectation([x[2] for x in group],[(linearV[j][0]-R(fee,S),linearV[j][1]-R(fee,S)) for j,fee,prob,raw in group])
        linearQ[i]=linear;linearV[i]=maximum(linear)
        for c in sorted(costs[i],reverse=True):
            values={}
            for a,legal in enumerate(rows[i]['legal']):
                if not legal:continue
                if c>=2*S:values[a]=(R(-1),R(-1))
                elif a in TERMINAL:values[a]=terminal(a,p[i],c)
                else:
                    group=edges[i][a]
                    values[a]=expectation([x[2] for x in group],[nduV[j,c+fee] for j,fee,prob,raw in group])
            nduQ[i,c]=values;nduV[i,c]=maximum(values)
    seen=set();nu={};diff={name:[] for name in domains}
    demand(len(table)==len(domain),'complete table length')
    for entry in table:
        key=(entry['native_state_index'],entry['cost_q32']);i,c=key
        demand(key in domain and key not in seen,'table context membership/duplicate');seen.add(key)
        demand(entry['state_sha256']==rows[i]['state_sha256'],'table state identity')
        demand(entry['native_encoded_charge_exact']==str(R(rows[i]['state']['charges'])),'encoded charge word')
        demand(entry['root_possible']==(key in upper) and entry['root_certified']==(key in lower),'table reachability')
        lq,nq=linearQ[i],nduQ[key]
        expected_l={str(a):band(v) for a,v in lq.items()};expected_n={str(a):band(v) for a,v in nq.items()}
        demand(entry['linear_action_intervals_at_zero']==expected_l and entry['ndu_action_intervals']==expected_n,'Bellman action interval mismatch')
        qchecks+=len(lq)+len(nq)
        lu,uu=unique(lq),unique(nq);nu[key]=uu
        demand(entry['linear_unique']==lu and entry['ndu_unique']==uu,'strict unique action/gap')
        if lu and uu and lu['action']!=uu['action']:
            regret=nq[uu['action']][0]-nq[lu['action']][1]
            demand(regret>0 and entry['ndu_regret_if_linear_action_lower']==str(regret),'objective regret lower')
            witness={'native_state_index':i,'cost_q32':c,'linear_action':lu['action'],'ndu_action':uu['action'],
                     'ndu_regret_lower_exact':str(regret),'both_gaps_over_epsilon':lu['gap_over_epsilon'] and uu['gap_over_epsilon']}
            for name,subset in domains.items():
                if key in subset:diff[name].append(witness)
        else:demand('ndu_regret_if_linear_action_lower' not in entry,'spurious objective mismatch')
    demand(seen==domain,'missing table contexts')
    for name in diff:diff[name].sort(key=lambda x:(x['native_state_index'],x['cost_q32']))
    demand(summary['objective_mismatches']==diff and summary['objective_mismatch_counts']=={k:len(v) for k,v in diff.items()},'mismatch enumeration')
    expected_alias={};path_count=0
    for name,subset in domains.items():
        choices={}
        for key in sorted(subset):
            i,c=key;u=nu[key]
            if u:choices.setdefault(i,{}).setdefault(u['action'],(c,u))
        alias=[]
        for i,by_action in sorted(choices.items()):
            if len(by_action)<2:continue
            pair=sorted(by_action.values(),key=lambda x:x[0])[:2]
            alias.append({'native_state_index':i,'state_sha256':rows[i]['state_sha256'],
                          'native_encoded_charge_exact':str(R(rows[i]['state']['charges'])),
                          'contexts':[{'cost_q32':c,'unique':u} for c,u in pair],
                          'fixed_row_policy_regret_lower_exact':str(min(R(u['gap_exact']) for c,u in pair))})
        observed=summary['cost_alias_witnesses'][name]
        demand(len(alias)==len(observed),'alias count')
        for expected,actual in zip(alias,observed):
            core={k:v for k,v in actual.items() if k!='positive_support_paths'}
            demand(core==expected,'alias witness/strict regret')
            if name=='root_certified':
                paths=actual['positive_support_paths'];demand(len(paths)==2,'alias path pair')
                for path,ctx in zip(paths,actual['contexts']):
                    check_path(path,(actual['native_state_index'],ctx['cost_q32']),edges);path_count+=1
            else:demand('positive_support_paths' not in actual,'path attached outside certified domain')
        expected_alias[name]=alias
    demand(summary['cost_alias_counts']=={k:len(v) for k,v in expected_alias.items()},'alias summary counts')
    demand(summary['root_linear_value']==band(linearV[0]) and summary['root_ndu_optimal_value']==band(nduV[0,0]),'root optimum intervals')
    demand(summary['root_linear_unique']==unique(linearQ[0]) and summary['root_ndu_unique']==unique(nduQ[0,0]),'root unique actions')
    deviation=max(abs(R(c,S)-R(rows[i]['state']['charges'])) for i,c in lower)
    demand(summary['max_certified_root_Q32_vs_encoded_charge_exact']==str(deviation),'Q32/native charge difference')
    demand(summary['native_policy_root_interval']==world['baseline_root_value'],'native baseline binding')
    demand(summary['certified_root_ndu_room_lower_exact']==str(nduV[0,0][0]-R(world['baseline_root_value']['hi'])),'optimality-room bound')
    return {'status':'PASS_ALL_GREEDY_BELLMAN_AND_DOMAIN_CHECKS','world_id':world['world_id'],'graph_sha256':summary['graph_sha256'],
            'contexts':len(domain),'native_argmax_checks':native_scores,'action_interval_checks':qchecks,
            'domain_counts':summary['domain_counts'],'objective_mismatch_counts':summary['objective_mismatch_counts'],
            'cost_alias_counts':summary['cost_alias_counts'],'positive_support_alias_paths_checked':path_count}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--producer-root',type=Path)
    parser.add_argument('--self-test-only',action='store_true')
    args=parser.parse_args();demand(not sys.flags.optimize,'optimized Python disallowed')
    if args.self_test_only:
        print(json.dumps(controls(),sort_keys=True));return
    here=Path(__file__).resolve().parent
    protocol_raw=(here/'SEAL.json').read_bytes();protocol=json.loads(protocol_raw)
    for name,pin in protocol['sources'].items():
        raw=(here/name).read_bytes();demand(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'reviewer source changed')
    demand(args.producer_root is not None,'producer root argument')
    seal_raw=(args.producer_root/'SEAL.json').read_bytes();demand(sha(seal_raw)==PRODUCER_SEAL_SHA,'producer seal mismatch')
    sealed=json.loads(seal_raw)
    for path,pin in sealed['source'].items():demand(sha(Path(path).read_bytes())==pin,'producer frozen source changed')
    resource.setrlimit(resource.RLIMIT_CPU,(120,120));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    start=time.monotonic();cpu=time.process_time()
    output=Path(sealed['output_directory']);result_raw=(output/'RESULT.json').read_bytes()
    demand(sha(result_raw)==PRODUCER_RESULT_SHA,'producer result mismatch')
    result=json.loads(result_raw)
    demand(result['status']=='COMPLETE' and result['seal_sha256']==PRODUCER_SEAL_SHA and len(result['worlds'])==4,'incomplete producer result')
    demand('conservative' in result['root_possible_semantics'] and 'different policies' in result['root_certified_semantics'],'reachability scope erased')
    report={'schema':'hepta-cost-objective-independent-greedy-verification-v1','status':'RUNNING','reviewer_seal_sha256':sha(protocol_raw),
            'producer_seal_sha256':PRODUCER_SEAL_SHA,'producer_result_sha256':PRODUCER_RESULT_SHA,
            'controls':controls(),'worlds':[],'native_calls':0,'new_worlds':0,'solver_calls':0,
            'producer_imported':False,'algorithm':'exact rational greedy simplex-box extrema plus iterative descending-tick Bellman'}
    seen=set()
    for input_pin in sealed['inputs']:
        packed=Path(input_pin['path']).read_bytes()
        demand(len(packed)==input_pin['bytes'] and sha(packed)==input_pin['compressed_sha256'],'native compressed input identity')
        raw=gzip.decompress(packed);demand(sha(raw)==input_pin['response_sha256'],'native response identity')
        response=json.loads(raw);quality=response['quality']
        demand(response['original_sha256']==sealed['original_sha256'] and response['source_identity']['implementation_sha256']==sealed['implementation_sha256'],'native base/source identity')
        demand(quality['environment_law']==input_pin['law'] and quality['worlds_requested']==quality['worlds_checked']==len(quality['worlds'])==2,'law/cohort identity')
        demand(quality['complete_requested_cohort_evaluated'],'native complete cohort')
        for world in quality['worlds']:
            found=[s for s in result['worlds'] if s['law']==input_pin['law'] and s['world_id']==world['world_id']]
            demand(len(found)==1,'unique diagnostic world match');summary=found[0]
            key=(summary['law'],summary['world_id']);demand(key not in seen,'duplicate verified world');seen.add(key)
            name=Path(summary['table']['path']);demand(not name.is_absolute() and '..' not in name.parts,'table path')
            packed_table=(output/name).read_bytes();demand(sha(packed_table)==summary['table']['compressed_sha256'],'table compressed hash')
            table_raw=gzip.decompress(packed_table);demand(sha(table_raw)==summary['table']['sha256'],'table raw hash')
            table=json.loads(table_raw);demand(len(table)==summary['table']['contexts'],'table pin context count')
            checked=check_world(world,summary,table);checked['law']=input_pin['law'];report['worlds'].append(checked)
    demand(len(seen)==4,'four worlds verified')
    demand((args.producer_root/'SEAL.json').read_bytes()==seal_raw and (output/'RESULT.json').read_bytes()==result_raw,'producer changed during review')
    report.update(status='PASS',wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  finished_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    final=here/'RESULT.json'
    with final.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(report,sort_keys=True,indent=2))

if __name__=='__main__':main()
