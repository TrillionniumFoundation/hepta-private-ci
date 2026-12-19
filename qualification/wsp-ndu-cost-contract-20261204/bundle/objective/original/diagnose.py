"""Fixed-graph rational diagnostic of clipping and frozen-score cost contexts."""
from collections import deque
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
S = 1 << 32
EPS = F(1, 1 << 20)


def need(value, label):
    if not value:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def band(value):
    return {'exact':[str(x) for x in value], 'display':[float(x) for x in value]}


def unique(values):
    for action, value in values.items():
        gap = value[0] - max(other[1] for a, other in values.items() if a != action)
        if gap > 0:
            return {'action':action, 'gap_exact':str(gap), 'gap_display':float(gap), 'gap_over_epsilon':gap > EPS}
    return None


def controls(exact):
    # STOP and a fair terminal bet tie before fees, but the loss floor changes
    # their ordering after a sunk cost. The cost itself is not a new model input.
    fair = (F(1,2), F(1,2))
    raw = {0:(F(0), F(0)),4:exact.affine(fair,F(1),F(-2)),5:exact.affine(fair,F(-1),F(2))}
    need(unique(raw) is None, 'true tie remains unresolved')
    offset = F(3,4)
    shifted = {a:(v[0]-offset,v[1]-offset) for a,v in raw.items()}
    need(all(shifted[a][0]-shifted[0][0] == raw[a][0]-raw[0][0] for a in raw), 'linear sunk-cost invariance')
    stop = exact.affine(fair,*exact.coefficients(0,3*S//4))
    bet = exact.affine(fair,*exact.coefficients(5,3*S//4))
    need(bet[0]-stop[1] == F(3,8), 'clipping changes decision comparison')
    need(unique({0:(F(0),F(1)),1:(F(1,2),F(3,2))}) is None, 'overlap refuses a winner')
    return {'status':'PASS','checks':4}


def analyze(world, exact):
    native_audit = exact.audit_world(world)
    rows = world['rows']
    endpoints = [exact.words(row['endpoint_f64_le_hex']) for row in rows]
    edges = []
    for row in rows:
        groups = {1:[],2:[],3:[]}
        for edge in row['branches']:
            groups[edge['action']].append((edge['next_native_state_index'], edge['fee_q32'],
                                           exact.words(edge['probability_f64_le_hex'])))
        edges.append(groups)
    domain = {(i,c['cost_q32']) for i,row in enumerate(rows) for c in row['contexts']}
    need(len(domain) <= 65536, 'fixed context budget')

    def reachable(strict):
        found={(0,0)}; queue=deque(found); parents={}
        while queue:
            i,c=queue.popleft()
            for a, group in edges[i].items():
                for j,fee,p in group:
                    if p[0 if strict else 1] <= 0:
                        continue
                    key=(j,c+fee)
                    need(key in domain,'root closure is inside full closure')
                    if key not in found:
                        found.add(key);queue.append(key);parents[key]=(i,c,a,fee,p)
        return found,parents

    root_possible,_=reachable(False)
    root_certified,parents=reachable(True)
    need(root_certified <= root_possible, 'root support relation')

    @lru_cache(None)
    def linear_q(i):
        values={}
        for a,legal in enumerate(rows[i]['legal']):
            if not legal:
                continue
            if a in (0,4,5):
                values[a]=exact.affine(endpoints[i],*exact.coefficients(a,0))
            else:
                group=edges[i][a]
                values[a]=exact.expectation([p for _,_,p in group],
                    [(linear_v(j)[0]-F(fee,S),linear_v(j)[1]-F(fee,S)) for j,fee,_ in group])
        return values

    @lru_cache(None)
    def linear_v(i):
        values=linear_q(i).values()
        return max(x[0] for x in values),max(x[1] for x in values)

    @lru_cache(None)
    def ndu_q(i,c):
        need((i,c) in domain,'oracle stays in sealed closure')
        values={}
        for a,legal in enumerate(rows[i]['legal']):
            if not legal:
                continue
            if c >= 2*S:
                values[a]=(F(-1),F(-1))
            elif a in (0,4,5):
                values[a]=exact.affine(endpoints[i],*exact.coefficients(a,c))
            else:
                group=edges[i][a]
                values[a]=exact.expectation([p for _,_,p in group],[ndu_v(j,c+fee) for j,fee,_ in group])
        return values

    @lru_cache(None)
    def ndu_v(i,c):
        values=ndu_q(i,c).values()
        return max(x[0] for x in values),max(x[1] for x in values)

    domains={'all_seed_closure':domain,'zero_cost_states':{(i,0) for i in range(len(rows))},
             'root_possible':root_possible,'root_certified':root_certified}
    table=[]; differences={name:[] for name in domains}
    unique_by_context={}
    for i,c in sorted(domain):
        lq,nq=linear_q(i),ndu_q(i,c)
        lu,nu=unique(lq),unique(nq)
        unique_by_context[i,c]=nu
        record={'native_state_index':i,'cost_q32':c,'state_sha256':rows[i]['state_sha256'],
                'native_encoded_charge_exact':str(F(rows[i]['state']['charges'])),
                'root_possible':(i,c) in root_possible,'root_certified':(i,c) in root_certified,
                'linear_action_intervals_at_zero':{str(a):band(v) for a,v in lq.items()},
                'ndu_action_intervals':{str(a):band(v) for a,v in nq.items()},
                'linear_unique':lu,'ndu_unique':nu}
        if lu and nu and lu['action'] != nu['action']:
            record['ndu_regret_if_linear_action_lower']=str(nq[nu['action']][0]-nq[lu['action']][1])
            for name,subset in domains.items():
                if (i,c) in subset:
                    differences[name].append({'native_state_index':i,'cost_q32':c,
                        'linear_action':lu['action'],'ndu_action':nu['action'],
                        'ndu_regret_lower_exact':record['ndu_regret_if_linear_action_lower'],
                        'both_gaps_over_epsilon':lu['gap_over_epsilon'] and nu['gap_over_epsilon']})
        table.append(record)

    def path(context):
        result=[]
        while context != (0,0):
            i,c,a,fee,p=parents[context]
            result.append({'from_state':i,'from_cost_q32':c,'action':a,'fee_q32':fee,
                           'to_state':context[0],'to_cost_q32':context[1], 'probability_band':band(p)})
            context=i,c
        return list(reversed(result))

    aliases={}
    for name,subset in domains.items():
        per_state={}
        for i,c in sorted(subset):
            u=unique_by_context[i,c]
            if u:
                per_state.setdefault(i,{}).setdefault(u['action'],(c,u))
        witness=[]
        for i,choices in sorted(per_state.items()):
            if len(choices)<2:
                continue
            pair=sorted(choices.values(),key=lambda x:x[0])[:2]
            w={'native_state_index':i,'state_sha256':rows[i]['state_sha256'],
               'native_encoded_charge_exact':str(F(rows[i]['state']['charges'])),
               'contexts':[{'cost_q32':c,'unique':u} for c,u in pair],
               'fixed_row_policy_regret_lower_exact':str(min(F(u['gap_exact']) for _,u in pair))}
            if name == 'root_certified':
                w['positive_support_paths']=[path((i,c)) for c,_ in pair]
            witness.append(w)
        aliases[name]=witness

    maximum_charge_difference=max(abs(F(c,S)-F(rows[i]['state']['charges'])) for i,c in root_certified)
    report={'world_id':world['world_id'],'public_sha256':world['public_sha256'],
            'graph_sha256':world['environment_graph_sha256'],'native_audit':native_audit,
            'domain_counts':{name:len(v) for name,v in domains.items()},
            'objective_mismatch_counts':{name:len(v) for name,v in differences.items()},
            'objective_mismatches':differences,'cost_alias_counts':{name:len(v) for name,v in aliases.items()},
            'cost_alias_witnesses':aliases,'root_linear_value':band(linear_v(0)),
            'root_ndu_optimal_value':band(ndu_v(0,0)),
            'root_linear_unique':unique(linear_q(0)),'root_ndu_unique':unique(ndu_q(0,0)),
            'max_certified_root_Q32_vs_encoded_charge_exact':str(maximum_charge_difference),
            'native_policy_root_interval':world['baseline_root_value'],
            'certified_root_ndu_room_lower_exact':str(ndu_v(0,0)[0]-F(world['baseline_root_value']['hi']))}
    return report,table


def main():
    need(not sys.flags.optimize,'optimized Python is unsupported')
    resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    start=time.monotonic();cpu=time.process_time()
    seal=json.loads((ROOT/'SEAL.json').read_bytes())
    for path,pin in seal['source'].items():
        need(sha(Path(path).read_bytes())==pin,'sealed source '+path)
    spec=importlib.util.spec_from_file_location('exact_cost',seal['auditor_path'])
    exact=importlib.util.module_from_spec(spec);spec.loader.exec_module(exact)
    output=Path(seal['output_directory']);output.mkdir(exist_ok=False)
    report={'schema':'hepta.fixed-graph-cost-objective-diagnosis.v1','status':'RUNNING',
            'seal_sha256':sha((ROOT/'SEAL.json').read_bytes()),'post_execution':True,
            'root_possible_semantics':'conservative positive-upper-edge reachability superset, not a jointly feasible path certificate',
            'root_certified_semantics':'positive-lower-edge paths under legal actions; different paths may require different policies',
            'model_forwards':0,'optimizer_calls':0,'new_worlds':0,'controls':controls(exact),'worlds':[]}
    (output/'STARTED.json').write_bytes(encoded({'unix_time_ns':time.time_ns(),'seal_sha256':report['seal_sha256']}))
    try:
        for item in seal['inputs']:
            compressed=Path(item['path']).read_bytes();need(sha(compressed)==item['compressed_sha256'],'compressed input')
            raw=gzip.decompress(compressed);need(sha(raw)==item['response_sha256'],'native response identity')
            response=json.loads(raw)
            need(response['original_sha256']==seal['original_sha256'],'actual original checkpoint')
            need(response['source_identity']['implementation_sha256']==seal['implementation_sha256'],'native source')
            need(response['quality']['complete_requested_cohort_evaluated'],'complete cohort')
            need(response['quality']['environment_law']==item['law'],'environment law binding')
            need(response['quality']['worlds_requested']==response['quality']['worlds_checked']==
                 len(response['quality']['worlds'])==2,'exact two-world native cohort')
            for wi,world in enumerate(response['quality']['worlds']):
                summary,table=analyze(world,exact);summary['law']=item['law']
                payload=encoded(table);packed=gzip.compress(payload,mtime=0)
                name=item['law']+'.world'+str(wi)+'.all_actions.json.gz'
                (output/name).write_bytes(packed)
                summary['table']={'path':name,'compressed_sha256':sha(packed),'sha256':sha(payload),'contexts':len(table)}
                report['worlds'].append(summary)
                (output/'RESULT.json').write_bytes(encoded(report))
                print(json.dumps({k:summary[k] for k in ['law','world_id','domain_counts','objective_mismatch_counts','cost_alias_counts','root_linear_unique','root_ndu_unique']}),flush=True)
        need(len(report['worlds'])==4,'both laws and complete four-world diagnosis')
        report['status']='COMPLETE'
    except Exception as error:
        report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    report.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu)
    (output/'RESULT.json').write_bytes(encoded(report))
    print(json.dumps({k:report[k] for k in ['status','wall_seconds','cpu_seconds','model_forwards','optimizer_calls','new_worlds']}),flush=True)
    return 0 if report['status']=='COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
