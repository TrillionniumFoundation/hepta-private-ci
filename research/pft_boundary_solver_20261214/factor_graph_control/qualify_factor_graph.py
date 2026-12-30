"""Frozen small-model qualification; execute only after source review/freeze."""
import argparse
import copy
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import time
import traceback

import factor_graph as fg


HERE = Path(__file__).resolve().parent


def kernel(reference,rate,steps):
    if type(rate) is not int or rate<1 or type(steps) is not int or steps<0:
        raise ValueError('reference time/rate')
    if reference=='binary_unit_flip_log2_half':
        power = F(1,2**(rate*steps))
        return [[(1+power)/2,(1-power)/2],[(1-power)/2,(1+power)/2]]
    if reference=='ternary_birth_death_log2':
        v,w = (1,0,-1),(1,-2,1)
        return [[F(1,3)+F(v[i]*v[j],2**(rate*steps+1))
                 +F(w[i]*w[j],6*2**(3*rate*steps)) for j in range(3)] for i in range(3)]
    raise ValueError('reference family')


def generator(reference,rate):
    base = ((-1,1),(1,-1)) if reference=='binary_unit_flip_log2_half' else ((-1,1,0),(1,-2,1),(0,1,-1))
    return [[F(rate*x) for x in row] for row in base]


def matmul(left,right):
    return [[sum((left[i][k]*right[k][j] for k in range(len(right))),F(0))
             for j in range(len(right[0]))] for i in range(len(left))]


def states(domains):
    return product(*(range(d) for d in domains))


def multiply(values):
    result = F(1)
    for value in values:
        result *= value
    return result


def terminal(spec,state):
    # Independent original-table lookup, not the core Factor or projection helper.
    value = F(1)
    for factor in spec['factors']:
        index = 0
        for variable in factor['scope']:
            index = index*spec['domains'][variable]+state[variable]
        value *= F(factor['values'][index])
    return value


def dense_oracle(spec,kernels,snapshot,metrics,with_cavities=True):
    h = F(0)
    cavities = [[F(0)]*d for d in spec['domains']]
    for endpoint in states(spec['domains']):
        metrics['dense_terminal_assignments'] += 1
        g = terminal(spec,endpoint)
        unaries = [kernels[i][snapshot[i]][endpoint[i]] for i in range(len(endpoint))]
        h += g*multiply(unaries)
        if with_cavities:
            for variable in range(len(endpoint)):
                # Deliberately no division by an own unary and no core prefix helper.
                cavities[variable][endpoint[variable]] += g*multiply(
                    unaries[j] for j in range(len(endpoint)) if j!=variable)
    return h,tuple(map(tuple,cavities))


def factors_from(spec):
    return tuple(fg.Factor(item['id'],tuple(item['scope']),tuple(fg.parse_fraction(x) for x in item['values']))
                 for item in spec['factors'])


def fraction_json(value):
    if isinstance(value,F):
        return fg.encoded(value)
    raise TypeError(type(value).__name__)


def write_new(path,value):
    with path.open('x',encoding='utf-8') as handle:
        json.dump(value,handle,indent=2,sort_keys=True,ensure_ascii=False,default=fraction_json)
        handle.write('\n')


def symbolic_log(value):
    result = {}
    for integer,sign in [(value.numerator,1),(value.denominator,-1)]:
        prime = 2
        while prime*prime<=integer:
            while integer%prime==0:
                result[prime] = result.get(prime,0)+sign
                integer //= prime
            prime += 1
        if integer>1:
            result[integer] = result.get(integer,0)+sign
    return {prime:power for prime,power in result.items() if power}


def weighted_logs(probabilities,arguments):
    result = {}
    for probability,argument in zip(probabilities,arguments):
        for prime,power in symbolic_log(argument).items():
            result[prime] = result.get(prime,F(0))+probability*power
    return {prime:value for prime,value in result.items() if value}


def qualify(output):
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    checks,models = {},[]
    metrics = {'snapshots':0,'dense_terminal_assignments':0,'cavity_entries_compared':0,
               'instantaneous_edges_compared':0,'endpoint_entries_compared':0,
               'grid_paths_compared':0,'message_packets_validated':0}
    failure = None
    auxiliaries = {}
    source_identity = {}

    def check(name,condition):
        if name in checks:
            raise ValueError('duplicate check label')
        checks[name] = bool(condition)
        if not condition:
            raise AssertionError(name)

    def rejected(name,operation):
        try:
            operation()
        except ValueError as error:
            check('reject:'+name,True)
            return str(error)
        check('reject:'+name,False)

    try:
        manifest = json.loads((HERE/'SOURCE_MANIFEST.json').read_bytes())
        required = {'factor_graph.py','qualify_factor_graph.py','fixed_inputs.json',
                    'PROPOSED_PROTOCOL.zh-CN.md','THEORY.zh-CN.md','ALGORITHM.zh-CN.md'}
        check('frozen_source_set',set(manifest['files'])==required)
        for name,info in manifest['files'].items():
            raw = (HERE/name).read_bytes()
            source_identity[name] = {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
            check('frozen:'+name,source_identity[name]==info)
        fixed = json.loads((HERE/'fixed_inputs.json').read_bytes())
        check('three_fixed_models',[m['name'] for m in fixed['models']]==[
            'binary_chain3','ternary_cycle4','zero_unary_disconnected'])
        unique_references = sorted({(m['reference'],rate) for m in fixed['models'] for rate in m['rates']})
        for reference,rate in unique_references:
            p0,p1,p2 = [kernel(reference,rate,steps) for steps in range(3)]
            check(f'reference:{reference}:{rate}',p0==[[F(i==j) for j in range(len(p0))] for i in range(len(p0))]
                  and all(all(x>=0 for x in row) and sum(row)==1 for p in [p0,p1,p2] for row in p)
                  and matmul(p1,p1)==p2)
        saved,first_transcripts = {},{}
        (output/'transcripts').mkdir()
        for spec in fixed['models']:
            label = spec['name']
            factors = factors_from(spec)
            epsilon = F(spec['epsilon'])
            check(label+':factor_bounds',multiply(F(item['lower']) for item in spec['factors'])==epsilon
                  and all(0<F(item['lower'])<=F(x)<=1 for item in spec['factors'] for x in item['values']))
            record = {'name':label,'order':spec['order'],'scope':'one fixed model, multiple declared snapshots','snapshots':[]}
            models.append(record)
            for query in spec['queries']:
                steps = query['remaining_steps']
                kernels = [kernel(spec['reference'],rate,steps) for rate in spec['rates']]
                generators = [generator(spec['reference'],rate) for rate in spec['rates']]
                snapshots = list(states(spec['domains'])) if query['snapshots']=='all' else [tuple(x) for x in query['snapshots']]
                for snapshot in snapshots:
                    key = f'{label}:{steps}:'+','.join(map(str,snapshot))
                    metrics['snapshots'] += 1
                    unaries = [kernels[i][snapshot[i]] for i in range(len(snapshot))]
                    inference = fg.infer(spec['domains'],factors,unaries,spec['order'],fixed['maximum_bucket_assignments'])
                    check(key+':fixed_plan',all(inference.plan[k]==v for k,v in spec['expected_plan'].items()))
                    h,cavities = dense_oracle(spec,kernels,snapshot,metrics)
                    check(key+':dense_h',inference.h==h and epsilon<=h<=1)
                    check(key+':every_unary_cavity',inference.cavities==cavities)
                    metrics['cavity_entries_compared'] += sum(spec['domains'])
                    check(key+':own_unary_recombination',all(sum(p*m for p,m in zip(unaries[i],cavities[i]))==h for i in range(len(snapshot))))
                    controlled = fg.controlled_rates(inference,kernels,generators,snapshot,epsilon)
                    alternative = []
                    for variable,d in enumerate(spec['domains']):
                        row = []
                        for destination in range(d):
                            other = list(snapshot)
                            other[variable] = destination
                            value = h if destination==snapshot[variable] else dense_oracle(spec,kernels,other,metrics,False)[0]
                            row.append(value)
                        alternative.append(tuple(row))
                    check(key+':all_replacement_potentials',controlled['potentials']==tuple(alternative))
                    expected_rates = tuple((i,snapshot[i],j,generators[i][snapshot[i]][j]*alternative[i][j]/h)
                                           for i,d in enumerate(spec['domains']) for j in range(d)
                                           if j!=snapshot[i] and generators[i][snapshot[i]][j]>0)
                    check(key+':all_instantaneous_edges',controlled['rates']==expected_rates)
                    check(key+':support_and_rate_bounds',all(epsilon*generators[i][source][target]<=r<=generators[i][source][target]/epsilon
                                                           for i,source,target,r in controlled['rates']))
                    metrics['instantaneous_edges_compared'] += len(expected_rates)
                    endpoint_total = F(0)
                    for endpoint in states(spec['domains']):
                        expected_probability = terminal(spec,endpoint)*multiply(kernels[i][snapshot[i]][endpoint[i]] for i in range(len(snapshot)))/h
                        actual_probability = fg.endpoint_probability(inference,endpoint)
                        check(key+':endpoint:'+','.join(map(str,endpoint)),actual_probability==expected_probability)
                        endpoint_total += actual_probability
                        metrics['endpoint_entries_compared'] += 1
                    check(key+':endpoint_normalized',endpoint_total==1)
                    context = {'model_digest':fg.digest(spec),'epoch':'factor-graph-first-20261214',
                               'time_key':[spec['reference'],steps],
                               'snapshot_digest':fg.digest({'snapshot':snapshot,'unaries':[[fg.encoded(x) for x in row] for row in unaries]})}
                    packets = fg.make_transcript(inference,context)
                    check(key+':transcript',fg.validate_transcript(packets,inference,context))
                    metrics['message_packets_validated'] += len(packets)
                    message_values = [F(x) for packet in packets for x in packet['body']['values']]
                    communication = {
                        'packets':len(packets),'rational_entries':len(message_values),
                        'value_json_bytes':sum(len(fg.canonical(packet['body']['values'])) for packet in packets),
                        'packet_json_bytes':sum(len(fg.canonical(packet)) for packet in packets),
                        'maximum_numerator_bits':max((max(1,abs(x.numerator).bit_length()) for x in message_values),default=0),
                        'maximum_denominator_bits':max((x.denominator.bit_length() for x in message_values),default=0),
                        'actual_network_sent':False,
                    }
                    check(key+':communication_entry_count',communication['rational_entries']==
                          spec['expected_plan']['nonroot_bidirectional_entries']+spec['expected_plan']['scalar_root_bidirectional_entries'])
                    record['snapshots'].append({'remaining_steps':steps,'snapshot':snapshot,'h':h,'cavities':cavities,
                        'rates':controlled['rates'],'plan':inference.plan,'contraction_reverse_counts':inference.counts,
                        'local_control_counts':controlled['counts'],'communication':communication,
                        'logical_fraction_table_and_adjoint_entries':sum(len(t.values) for t in inference.tables)+sum(map(len,inference.adjoints))})
                    saved[(label,steps,snapshot)] = (spec,inference,kernels,controlled,context,packets)
                    if label not in first_transcripts:
                        first_transcripts[label] = packets
                        write_new(output/'transcripts'/(label+'.json'),packets)

        a0 = saved[('binary_chain3',1,(0,0,0))]
        a1 = saved[('binary_chain3',1,(0,0,1))]
        check('hand:binary_chain_h_cavity',a0[1].h==F(43,64) and a0[1].cavities[0]==(F(47,64),F(31,64)))
        check('hand:remote_control_dependence',a1[1].h==F(35,64) and a1[1].cavities[0]==(F(37,64),F(29,64))
              and a0[3]['rates'][0][3]==F(35,43) and a1[3]['rates'][0][3]==F(31,35))
        # This deliberately wrong construction propagates overlapping factors independently.
        factor_expectations = []
        for item in a0[0]['factors']:
            only = dict(a0[0],factors=[item])
            factor_expectations.append(dense_oracle(only,a0[2],(0,0,0),metrics,False)[0])
        check('counterexample:overlap_product',factor_expectations==[F(13,16),F(13,16)]
              and multiply(factor_expectations)==F(169,256)!=a0[1].h)
        auxiliaries['overlap_counterexample'] = {'separate_factor_expectations':factor_expectations,
            'incorrect_product':multiply(factor_expectations),'correct_h':a0[1].h}
        zero = saved[('zero_unary_disconnected',0,(0,0,1))]
        check('hand:zero_and_disconnected',zero[1].h==1 and zero[1].cavities==((F(1),F(1,2)),(F(1),F(1,2)),(F(1,3),F(1)))
              and tuple(item[3] for item in zero[3]['rates'])==(F(1,2),F(1,2),F(1,3)))
        check('counterexample:zero_unary_posterior_division',zero[2][0][0][1]==0
              and fg.endpoint_probability(zero[1],(1,0,1))==0 and zero[1].cavities[0][1]==F(1,2))

        spec,terminal_inference,kernels_two,_,_,_ = saved[('binary_chain3',2,(0,0,0))]
        check('hand:two_step_normalizer',terminal_inference.h==F(151,256))
        single = [kernel(spec['reference'],rate,1) for rate in spec['rates']]
        total_mixture = total_tilt = F(0)
        for middle in states(spec['domains']):
            for endpoint in states(spec['domains']):
                reference_path = multiply(single[i][0][middle[i]]*single[i][middle[i]][endpoint[i]] for i in range(3))
                reference_terminal = multiply(kernels_two[i][0][endpoint[i]] for i in range(3))
                terminal_probability = terminal(spec,endpoint)*reference_terminal/terminal_inference.h
                local_bridges = multiply(single[i][0][middle[i]]*single[i][middle[i]][endpoint[i]]/kernels_two[i][0][endpoint[i]] for i in range(3))
                mixed = terminal_probability*local_bridges
                tilted = reference_path*terminal(spec,endpoint)/terminal_inference.h
                check('path:'+str(middle)+':'+str(endpoint),mixed==tilted)
                total_mixture += mixed
                total_tilt += tilted
                metrics['grid_paths_compared'] += 1
        check('path:all_64_normalized',metrics['grid_paths_compared']==64 and total_mixture==total_tilt==1)

        check('zero_scalar:one',fg.exclusion_products([F(0),F(2),F(3)])==[F(6),F(0),F(0)])
        check('zero_scalar:two',fg.exclusion_products([F(0),F(0),F(3)])==[F(0),F(0),F(0)])
        bits = iter([1,1,1,0,1,0])
        used = []
        def next_bit():
            value = next(bits)
            used.append(value)
            return value
        choice = fg.exact_categorical([F(1,3),F(1,6),F(1,2)],next_bit)
        check('categorical:rejection_not_modulo',choice==1 and used==[1,1,1,0,1,0])
        auxiliaries['categorical'] = {'weights':['1/3','1/6','1/2'],'bits':used,'choice':choice,'rng_quality_claim':False}
        p,g = [F(3,4),F(1,4)],[F(1,2),F(1)]
        z = sum(x*y for x,y in zip(p,g))
        pi = [x*y/z for x,y in zip(p,g)]
        conditional = weighted_logs(pi,[1/x for x in p])
        marginal = weighted_logs(pi,[a/b for a,b in zip(pi,p)])
        entropy = weighted_logs(pi,[1/x for x in pi])
        keys = set(conditional)|set(marginal)|set(entropy)
        check('information:conditional_cost_extra_entropy',z==F(5,8) and pi==[F(3,5),F(2,5)]
              and all(conditional.get(k,0)==marginal.get(k,0)+entropy.get(k,0) for k in keys))
        auxiliaries['bridge_information'] = {'p':p,'g':g,'z':z,'pi':pi,'conditional_log_prime_coefficients':conditional,
            'marginal_log_prime_coefficients':marginal,'entropy_log_prime_coefficients':entropy,'floating_log_executed':False}

        spec,inference,kernels,_,context,packets = a0
        good_factors = factors_from(spec)
        unaries = [p[0] for p in kernels]
        rejected_records = {}
        rejected_records['duplicate_factor_id'] = rejected('duplicate_factor_id',lambda:fg.infer(spec['domains'],good_factors+(good_factors[0],),unaries,spec['order']))
        rejected_records['table_shape'] = rejected('table_shape',lambda:fg.infer(spec['domains'],[fg.Factor('short',(0,1),(F(1),))],unaries,spec['order']))
        rejected_records['unary'] = rejected('unary',lambda:fg.infer(spec['domains'],good_factors,[[F(1),F(1)]]+unaries[1:],spec['order']))
        rejected_records['order'] = rejected('order',lambda:fg.infer(spec['domains'],good_factors,unaries,[0,1]))
        rejected_records['capacity'] = rejected('capacity',lambda:fg.infer(spec['domains'],good_factors,unaries,spec['order'],3))
        rejected_records['negative_factor'] = rejected('negative_factor',lambda:fg.infer(spec['domains'],[fg.Factor('negative',(0,),(F(-1),F(1)))],unaries,spec['order']))
        stale = copy.deepcopy(packets)
        stale[0]['body']['epoch'] = 'other-epoch'
        stale[0]['body_sha256'] = fg.digest(stale[0]['body'])
        rejected_records['snapshot'] = rejected('snapshot',lambda:fg.validate_transcript(stale,inference,context))
        wrong_scope = copy.deepcopy(packets)
        wrong_scope[0]['body']['scope'] = [2]
        wrong_scope[0]['body_sha256'] = fg.digest(wrong_scope[0]['body'])
        rejected_records['message_scope'] = rejected('message_scope',lambda:fg.validate_transcript(wrong_scope,inference,context))
        duplicate = packets[:-1]+[packets[0]]
        rejected_records['duplicate_message'] = rejected('duplicate_message',lambda:fg.validate_transcript(duplicate,inference,context))
        rejected_records['missing_message'] = rejected('missing_message',lambda:fg.validate_transcript(packets[:-1],inference,context))
        auxiliaries['rejections'] = rejected_records
        altered = copy.deepcopy(packets)
        altered[0]['body']['values'][0] = fg.encoded(F(altered[0]['body']['values'][0])+1)
        altered[0]['body_sha256'] = fg.digest(altered[0]['body'])
        check('scope:identity_gate_not_semantic_proof',fg.validate_transcript(altered,inference,context) and altered!=packets)
        auxiliaries['semantic_message_limit'] = {'rehashed_numeric_change_accepted_by_identity_gate':True,
            'full_inference_with_modified_message_executed':False,'scope':'Identity/shape checking does not establish numerical truth.'}
    except Exception:
        failure = traceback.format_exc()
    result = {'schema':'hepta.finite-factor-graph.qualification.v1','passed':failure is None and all(checks.values()),
              'failure':failure,'checks':checks,'models':models,'metrics':metrics,'auxiliaries':auxiliaries,
              'source_identity':source_identity,'elapsed_seconds':time.perf_counter()-started,
              'parent_scientific_source_executed':False,'native_or_cloud_executed':False,
              'continuous_jump_paths_simulated':False,'monte_carlo_performed':False,
              'scope':'Three fixed finite models. Exact reverse sum-product inference, endpoint conditionals and a 64-path grid identity; no full-LLM training, honesty, privacy or installed-control claim.'}
    write_new(output/'results.first.json',result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    result = qualify(args.output.resolve())
    print(json.dumps({'passed':result['passed'],'failure':result['failure'],'metrics':result['metrics'],
                      'elapsed_seconds':result['elapsed_seconds']},indent=2))
    if not result['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
