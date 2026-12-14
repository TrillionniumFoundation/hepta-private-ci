"""Exact finite factor inference and reverse sum-product adjoints.

This is arithmetic inference, including an explicit reverse pass. It is not a
generic parameter-training implementation. No code executes on import.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def encoded(value):
    return f'{value.numerator}/{value.denominator}'


def parse_fraction(value):
    if not isinstance(value, str):
        raise ValueError('fraction string required')
    try:
        result = F(value)
    except (ValueError,ZeroDivisionError) as error:
        raise ValueError('invalid fraction') from error
    if encoded(result) != value:
        raise ValueError('noncanonical fraction')
    return result


def size(scope, domains):
    return math.prod(domains[v] for v in scope)


def assignments(scope, domains):
    for values in product(*(range(domains[v]) for v in scope)):
        yield dict(zip(scope, values))


@dataclass(frozen=True)
class Factor:
    name: str
    scope: tuple
    values: tuple


@dataclass(frozen=True)
class Bucket:
    variable: int
    inputs: tuple
    scope: tuple
    separator: tuple
    output: int
    parent: object


@dataclass
class Counts:
    additions: int = 0
    multiplications: int = 0
    divisions: int = 0
    index_steps: int = 0

    def add(self, a, b):
        self.additions += 1
        return a+b

    def mul(self, a, b):
        self.multiplications += 1
        return a*b

    def div(self, a, b):
        if b == 0:
            raise ValueError('zero denominator')
        self.divisions += 1
        return a/b

    def index(self, scope, assignment, domains):
        index = 0
        for variable in scope:
            index = index*domains[variable]+assignment[variable]
            self.index_steps += 1
        return index


@dataclass
class Inference:
    domains: tuple
    order: tuple
    buckets: tuple
    roots: tuple
    tables: tuple
    adjoints: tuple
    unary_indices: tuple
    h: F
    cavities: tuple
    counts: dict
    plan: dict


def exclusion_products(values, counts=None):
    counts = counts if counts is not None else Counts()
    prefix = [F(1)]
    for value in values:
        prefix.append(counts.mul(prefix[-1], value))
    suffix = [F(1)]*(len(values)+1)
    for index in range(len(values)-1, -1, -1):
        suffix[index] = counts.mul(values[index], suffix[index+1])
    return [counts.mul(prefix[index], suffix[index+1]) for index in range(len(values))]


def validate_factor(factor, domains):
    if not isinstance(factor.name, str) or not factor.name:
        raise ValueError('factor identity')
    if (tuple(sorted(set(factor.scope))) != factor.scope
            or any(type(v) is not int or not 0 <= v < len(domains) for v in factor.scope)):
        raise ValueError('factor scope')
    if len(factor.values) != size(factor.scope, domains):
        raise ValueError('factor shape')
    if any(not isinstance(x, F) or not 0 <= x <= 1 for x in factor.values):
        raise ValueError('factor numeric domain')


def infer(domains, factors, unaries, order, maximum_bucket_assignments=128):
    domains, order = tuple(domains), tuple(order)
    if (not 1 <= len(domains) <= 16
            or any(type(d) is not int or not 1 <= d <= 4 for d in domains)):
        raise ValueError('variable domains')
    if (len(order) != len(domains) or any(type(v) is not int for v in order)
            or sorted(order) != list(range(len(domains)))):
        raise ValueError('elimination order')
    if type(maximum_bucket_assignments) is not int or maximum_bucket_assignments < 1:
        raise ValueError('bucket capacity')
    tables = list(factors)
    for factor in tables:
        validate_factor(factor, domains)
    if len({factor.name for factor in tables}) != len(tables):
        raise ValueError('duplicate factor identity')
    if len(unaries) != len(domains):
        raise ValueError('unary count')
    unary_indices = []
    for variable, values in enumerate(unaries):
        values = tuple(values)
        if (len(values) != domains[variable] or any(not isinstance(x,F) or x < 0 for x in values)
                or sum(values) != 1):
            raise ValueError('nonstochastic unary')
        unary_indices.append(len(tables))
        tables.append(Factor(f'@unary/{variable}', (variable,), values))
    if len({factor.name for factor in tables}) != len(tables):
        raise ValueError('reserved unary identity')

    # Scope compilation occurs before allocating any generated numeric table.
    scopes = [factor.scope for factor in tables]
    pending = list(range(len(tables)))
    positions = {v:i for i,v in enumerate(order)}
    buckets = []
    for variable in order:
        inputs = tuple(index for index in pending if variable in scopes[index])
        scope = tuple(sorted({v for index in inputs for v in scopes[index]}))
        if variable not in scope:
            raise ValueError('missing unary in bucket')
        if size(scope,domains) > maximum_bucket_assignments:
            raise ValueError('bucket capacity exceeded')
        separator = tuple(v for v in scope if v != variable)
        output = len(scopes)
        scopes.append(separator)
        parent = min(separator,key=positions.get) if separator else None
        buckets.append(Bucket(variable,inputs,scope,separator,output,parent))
        consumed = set(inputs)  # Indices identify occurrences; table values are never deduplicated.
        pending = [index for index in pending if index not in consumed]+[output]
    roots = tuple(pending)
    if any(scopes[index] for index in roots):
        raise ValueError('unfinished elimination')

    counts = Counts()
    for bucket in buckets:
        values = [F(0)]*size(bucket.separator,domains)
        for assignment in assignments(bucket.scope,domains):
            product_value = F(1)
            for index in bucket.inputs:
                factor = tables[index]
                location = counts.index(factor.scope,assignment,domains)
                product_value = counts.mul(product_value,factor.values[location])
            target = counts.index(bucket.separator,assignment,domains)
            values[target] = counts.add(values[target],product_value)
        if bucket.output != len(tables):
            raise ValueError('compiled table identity')
        tables.append(Factor(f'@message/{bucket.variable}',bucket.separator,tuple(values)))
    root_values = [tables[index].values[0] for index in roots]
    h = F(1)
    for value in root_values:
        h = counts.mul(h,value)

    # Reverse sum-product adjoints: all unary cavities in one reverse pass.
    adjoints = [[F(0)]*len(factor.values) for factor in tables]
    for index,gradient in zip(roots,exclusion_products(root_values,counts)):
        adjoints[index][0] = gradient
    for bucket in reversed(buckets):
        for assignment in assignments(bucket.scope,domains):
            alpha = adjoints[bucket.output][counts.index(bucket.separator,assignment,domains)]
            locations = [counts.index(tables[index].scope,assignment,domains) for index in bucket.inputs]
            values = [tables[index].values[location] for index,location in zip(bucket.inputs,locations)]
            exclusions = exclusion_products(values,counts)
            for index,location,exclusion in zip(bucket.inputs,locations,exclusions):
                adjoints[index][location] = counts.add(adjoints[index][location],counts.mul(alpha,exclusion))
    cavities = tuple(tuple(adjoints[index]) for index in unary_indices)
    nonroot_entries = sum(size(bucket.separator,domains) for bucket in buckets if bucket.separator)
    scalar_root_entries = 2*len(roots) if len(roots)>1 else 0
    plan = {
        'width':max(len(bucket.scope)-1 for bucket in buckets),
        'max_bag_entries':max(size(bucket.scope,domains) for bucket in buckets),
        'bag_assignment_sum':sum(size(bucket.scope,domains) for bucket in buckets),
        'separator_entries':sum(size(bucket.separator,domains) for bucket in buckets),
        'nonroot_bidirectional_entries':2*nonroot_entries,
        'scalar_root_bidirectional_entries':scalar_root_entries,
        'input_factor_entries':sum(len(factor.values) for factor in tables[:len(factors)+len(domains)]),
        'factor_visits':sum(len(bucket.inputs) for bucket in buckets),
        'order':list(order),
        'bags':[{'variable':b.variable,'scope':list(b.scope),'separator':list(b.separator),
                 'inputs':list(b.inputs),'parent':b.parent} for b in buckets],
    }
    return Inference(domains,order,tuple(buckets),roots,tuple(tables),tuple(map(tuple,adjoints)),
                     tuple(unary_indices),h,cavities,vars(counts).copy(),plan)


def controlled_rates(inference,kernels,generators,snapshot,epsilon):
    n = len(inference.domains)
    if (len(kernels)!=n or len(generators)!=n or len(snapshot)!=n
            or not isinstance(epsilon,F) or not 0 < epsilon <= inference.h <= 1):
        raise ValueError('controlled model binding')
    counts = Counts()
    potentials, rates = [], []
    for variable,d in enumerate(inference.domains):
        kernel,generator,state = kernels[variable],generators[variable],snapshot[variable]
        if (type(state) is not int or not 0 <= state < d or len(kernel)!=d or len(generator)!=d
                or any(len(row)!=d or any(not isinstance(x,F) or x<0 for x in row) or sum(row)!=1 for row in kernel)
                or any(len(row)!=d or any(not isinstance(x,F) for x in row) or sum(row)!=0 for row in generator)
                or any(generator[i][j]<0 for i in range(d) for j in range(d) if i!=j)):
            raise ValueError('local kernel or generator')
        cavity = inference.cavities[variable]
        if any(not epsilon<=x<=1 for x in cavity):
            raise ValueError('cavity positivity bound')
        local = []
        for row in kernel:
            value = F(0)
            for p,m in zip(row,cavity):
                value = counts.add(value,counts.mul(p,m))
            local.append(value)
        if local[state]!=inference.h or min(local)<epsilon or max(local)>1:
            raise ValueError('snapshot consistency')
        potentials.append(tuple(local))
        for destination in range(d):
            if destination!=state and generator[state][destination]>0:
                rate = counts.mul(generator[state][destination],counts.div(local[destination],local[state]))
                rates.append((variable,state,destination,rate))
    return {'potentials':tuple(potentials),'rates':tuple(rates),'counts':vars(counts).copy()}


def conditional_weights(inference,bucket,assigned):
    counts = Counts()
    if any(v not in assigned for v in bucket.separator):
        raise ValueError('missing separator assignment')
    denominator = inference.tables[bucket.output].values[counts.index(bucket.separator,assigned,inference.domains)]
    if denominator<=0:
        raise ValueError('zero-probability separator')
    values = []
    for state in range(inference.domains[bucket.variable]):
        assignment = dict(assigned)
        assignment[bucket.variable] = state
        value = F(1)
        for index in bucket.inputs:
            factor = inference.tables[index]
            value *= factor.values[counts.index(factor.scope,assignment,inference.domains)]
        values.append(value)
    if sum(values)!=denominator:
        raise ValueError('conditional normalizer')
    return tuple(values),denominator


def endpoint_probability(inference,endpoint):
    if inference.h<=0 or len(endpoint)!=len(inference.domains):
        raise ValueError('endpoint distribution')
    if any(type(x) is not int or not 0<=x<d for x,d in zip(endpoint,inference.domains)):
        raise ValueError('endpoint state')
    assigned, probability = {},F(1)
    for bucket in reversed(inference.buckets):
        if probability==0:
            return F(0)
        values,denominator = conditional_weights(inference,bucket,assigned)
        state = endpoint[bucket.variable]
        probability *= values[state]/denominator
        assigned[bucket.variable] = state
    return probability


def exact_categorical(weights,bit_source):
    if any(not isinstance(x,F) or x<0 for x in weights) or sum(weights)<=0:
        raise ValueError('categorical mass')
    total = sum(weights)
    probabilities = [x/total for x in weights]
    denominator = math.lcm(*(p.denominator for p in probabilities))
    integers = [p.numerator*(denominator//p.denominator) for p in probabilities]
    width = (denominator-1).bit_length()
    while True:
        value = 0
        for _ in range(width):
            bit = bit_source()
            if type(bit) is not int or bit not in (0,1):
                raise ValueError('unbiased-bit interface')
            value = 2*value+bit
        if value < denominator:
            break
    cumulative = 0
    for index,weight in enumerate(integers):
        cumulative += weight
        if value<cumulative:
            return index
    raise ArithmeticError('categorical normalization')


def sample_endpoint(inference,bit_source):
    if inference.h<=0:
        raise ValueError('endpoint distribution')
    assigned = {}
    for bucket in reversed(inference.buckets):
        weights,_ = conditional_weights(inference,bucket,assigned)
        assigned[bucket.variable] = exact_categorical(weights,bit_source)
    return tuple(assigned[v] for v in range(len(inference.domains)))


def expected_message_specs(inference):
    specs = []
    owners = {b.output:b.variable for b in inference.buckets}
    for bucket in inference.buckets:
        if bucket.separator:
            specs.append(('forward',bucket.variable,bucket.parent,bucket.output,bucket.separator))
            specs.append(('reverse_adjoint',bucket.parent,bucket.variable,bucket.output,bucket.separator))
    if len(inference.roots)>1:
        for node in inference.roots:
            owner = owners.get(node,f'constant/{node}')
            specs.append(('forward_scalar',owner,-1,node,()))
            specs.append(('reverse_scalar',-1,owner,node,()))
    return tuple(specs)


def make_transcript(inference,context):
    if set(context)!={'model_digest','epoch','time_key','snapshot_digest'}:
        raise ValueError('message context')
    packets = []
    for phase,source,target,node,scope in expected_message_specs(inference):
        values = inference.adjoints[node] if phase.startswith('reverse') else inference.tables[node].values
        body = {'schema':'hepta.finite-factor-graph.message.v1',**context,'phase':phase,
                'source_bucket':source,'target_bucket':target,'scope':list(scope),
                'values':[encoded(x) for x in values]}
        packets.append({'body':body,'body_sha256':digest(body)})
    return packets


def validate_transcript(packets,inference,context):
    # Identity/shape/snapshot validation only; numerical truth is checked separately.
    expected = {(phase,source,target):scope for phase,source,target,_,scope in expected_message_specs(inference)}
    if len(packets)!=len(expected):
        raise ValueError('message count')
    seen = set()
    for packet in packets:
        if set(packet)!={'body','body_sha256'} or digest(packet['body'])!=packet['body_sha256']:
            raise ValueError('message bytes')
        body = packet['body']
        if set(body)!={'schema',*context,'phase','source_bucket','target_bucket','scope','values'}:
            raise ValueError('message fields')
        if body['schema']!='hepta.finite-factor-graph.message.v1' or any(body[k]!=v for k,v in context.items()):
            raise ValueError('message snapshot')
        key = (body['phase'],body['source_bucket'],body['target_bucket'])
        if key not in expected or key in seen:
            raise ValueError('message identity')
        seen.add(key)
        if body['scope']!=list(expected[key]) or len(body['values'])!=size(expected[key],inference.domains):
            raise ValueError('message shape')
        if any(parse_fraction(x)<0 for x in body['values']):
            raise ValueError('negative message')
    return True
