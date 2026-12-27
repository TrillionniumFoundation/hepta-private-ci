"""Read-only T6 evidence audit; no experiment imports, RNG, native, or fitting.

The independent numerical evaluator uses 80-digit Decimal directed intervals
and forward automatic differentiation through action-expanded Bellman steps.
All inputs are existing saved worlds and Q32 states. Review cost is separate.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Context, Decimal as D, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time

PRECISION = 80
LOW = Context(prec=PRECISION, rounding=ROUND_FLOOR)
HIGH = Context(prec=PRECISION, rounding=ROUND_CEILING)
S = 1 << 32
MIN_I64, MAX_I64 = -(1 << 63), (1 << 63)-1
FREEZE = '9f1ae4287ce04762858634d5551618aa94c6cfb4'
LOCK_SHA256 = '79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010'
RELATIVE_T6 = Path('research/cell_system_review_20261227/t6')
COUNTS = Counter()


def require(condition, label):
    if not condition:
        raise AssertionError(label)
    COUNTS['assertions'] += 1


def read_json(path):
    def reject(value):
        raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(path.read_text(), parse_constant=reject)


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dec(value):
    result = D.from_float(value) if isinstance(value, float) else D(value)
    if not result.is_finite():
        raise ArithmeticError('Nonfinite independent Decimal input')
    return result


def point(value):
    number = dec(value)
    return number, number


ZERO, ONE = point(0), point(1)


def plus(a, b):
    return LOW.add(a[0], b[0]), HIGH.add(a[1], b[1])


def minus(a, b):
    return LOW.subtract(a[0], b[1]), HIGH.subtract(a[1], b[0])


def times(a, b):
    if b[0] == b[1]:
        if b[0] >= 0:
            return LOW.multiply(a[0], b[0]), HIGH.multiply(a[1], b[0])
        return LOW.multiply(a[1], b[0]), HIGH.multiply(a[0], b[0])
    if a[0] == a[1]:
        return times(b, a)
    products = [(x, y) for x in a for y in b]
    return (min(LOW.multiply(x, y) for x, y in products),
            max(HIGH.multiply(x, y) for x, y in products))


def quotient(a, denominator):
    require(type(denominator) is int and denominator > 0, 'positive integer divisor')
    return LOW.divide(a[0], D(denominator)), HIGH.divide(a[1], D(denominator))


def isum(values):
    result = ZERO
    for value in values:
        result = plus(result, value)
    return result


def constant(value):
    return point(value), ZERO


def dual_plus(a, b):
    return plus(a[0], b[0]), plus(a[1], b[1])


def dual_times(a, b):
    return times(a[0], b[0]), plus(times(a[1], b[0]), times(a[0], b[1]))


def interval_strings(value):
    return [str(value[0]), str(value[1])]


def surrounds(saved, independent, label):
    lo, hi = map(dec, saved)
    require(lo <= independent[0] <= independent[1] <= hi, label+' encloses 80-digit interval')
    COUNTS['saved_interval_enclosures'] += 1


def close_float(saved, independent, label, tolerance=D('1e-12')):
    value = dec(saved)
    require(LOW.subtract(independent[0], tolerance) <= value <= HIGH.add(independent[1], tolerance),
            label+' agrees with exact-input objective within diagnostic tolerance')
    COUNTS['floating_diagnostic_checks'] += 1


def exact_difference(a, b, same_state=False):
    return ZERO if same_state else minus(a, b)


def sign(interval):
    if interval[0] > 0:
        return 1
    if interval[1] < 0:
        return -1
    if interval == ZERO:
        return 0
    return None


def fixed_arithmetic_checks():
    checks = 0
    for a, b in [(0.1,0.2),(-0.125,0.3),(1e-200,-1e-210),(1.0,2**-52)]:
        fa, fb = Fraction(a), Fraction(b)
        for result, exact in [(plus(point(a),point(b)),fa+fb),
                              (minus(point(a),point(b)),fa-fb),
                              (times(point(a),point(b)),fa*fb),
                              (quotient(point(a),12),fa/12)]:
            require(Fraction(result[0]) <= exact <= Fraction(result[1]), 'fixed independent arithmetic inclusion')
            checks += 1
    return {'cases':checks,'all_passed':True,'new_worlds_generated':False,'native_calls':0}


class Evaluator:
    """Action-expanded dual-number evaluator; does not import experiment code."""
    def __init__(self):
        self.datasets = {}
        self.cache = {}
        self.world_evaluations = Counter()

    def register(self, key, worlds):
        compiled = []
        for world in worlds:
            compiled.append({
                'reward':[[constant(x) for x in row] for row in world['reward']],
                'transition':[[[constant(x) for x in row] for row in state] for state in world['transition']],
                'terminal':[constant(x) for x in world['terminal']],
                'initial':[constant(x) for x in world['initial']],
                'beta':constant(world['beta']), 'gamma':constant(world['gamma'])})
        self.datasets[key] = compiled

    def evaluate(self, key, raw_t, horizon=10):
        cache_key = key+(raw_t,horizon)
        if cache_key in self.cache:
            COUNTS['numeric_cache_hits'] += 1
            return self.cache[cache_key]
        require(type(raw_t) is int and -S < raw_t < S, 'interior tied Q32 input')
        p0 = (quotient(point(S-raw_t),2*S), point('-0.5'))
        p1 = (quotient(point(S+raw_t),2*S), point('0.5'))
        probabilities = [p0,p1]
        outcomes = []
        for world in self.datasets[key]:
            rewards = []
            branches = []
            for state in range(2):
                c = (ZERO,ZERO)
                terms = []
                for action in range(2):
                    c = dual_plus(c,dual_times(probabilities[action],world['reward'][state][action]))
                    for next_state in range(2):
                        terms.append((next_state,dual_times(probabilities[action],world['transition'][state][action][next_state])))
                rewards.append(c)
                branches.append(terms)
            values = world['terminal']
            for _ in range(horizon):
                updated = []
                for state in range(2):
                    continuation = (ZERO,ZERO)
                    for next_state,weight in branches[state]:
                        continuation = dual_plus(continuation,dual_times(weight,values[next_state]))
                    linear = dual_times(world['beta'],continuation)
                    quadratic = dual_times(world['gamma'],dual_times(continuation,continuation))
                    updated.append(dual_plus(rewards[state],dual_plus(linear,quadratic)))
                values = updated
            aggregate = (ZERO,ZERO)
            for state in range(2):
                aggregate = dual_plus(aggregate,dual_times(world['initial'][state],values[state]))
            outcomes.append(aggregate)
        result = (quotient(isum(x[0] for x in outcomes),len(outcomes)),
                  quotient(isum(x[1] for x in outcomes),len(outcomes)))
        require(all(endpoint.is_finite() for interval in result for endpoint in interval), 'finite Decimal output')
        self.cache[cache_key] = result
        self.world_evaluations[key[0]] += len(outcomes)
        return result


def q32_oracle(arguments):
    require(len(arguments)==6 and all(type(x) is int and MIN_I64 <= x <= MAX_I64 for x in arguments),
            'six exact i64 native arguments')
    eligibility,modulator,rate,scale,lower,upper = arguments
    value = eligibility
    for factor in (modulator,rate,scale):
        product = value*factor
        value = abs(product)//S
        if product < 0:
            value = -value
        require(MIN_I64 <= value <= MAX_I64, 'Q32 sequential intermediate within i64')
    require(lower <= upper, 'native clamp order')
    return max(lower,min(upper,value))


def source_review(repo, source, execution, remote):
    lock_bytes = (source/'SOURCE_LOCK.json').read_bytes()
    lock = json.loads(lock_bytes)
    require(sha(lock_bytes)==LOCK_SHA256, 'predeclared source lock hash')
    require(remote['commit_sha']==FREEZE and remote['file_content'].encode()==lock_bytes,
            'independent GitHub read matches freeze and local source lock')
    checked = []
    for name,digest in lock['files'].items():
        path = (source/name).resolve()
        relative = path.relative_to(repo)
        frozen = subprocess.check_output(['git','show',FREEZE+':'+str(relative)],cwd=repo)
        current = path.read_bytes()
        require(sha(current)==digest==sha(frozen), 'local/frozen bytes '+name)
        require(len(current)==lock['file_bytes'][name], 'source bytes '+name)
        checked.append({'path':name,'sha256':digest,'bytes':len(current)})
    frozen_lock = subprocess.check_output(['git','show',FREEZE+':'+str(RELATIVE_T6/'SOURCE_LOCK.json')],cwd=repo)
    require(frozen_lock==lock_bytes,'Git freeze contains exact remotely fetched lock')
    require(execution['freeze_commit_supplied_by_root']==FREEZE and execution['source_lock_sha256']==LOCK_SHA256,
            'execution identified same freeze')
    require(execution['successful_child'] and execution['exit_code']==0 and not execution['timeout'], 'bounded child success')
    require(execution['result_exists'] and not execution['changed_sources_after_execution']
            and not execution['protocol_modified_after_start'], 'saved source consistency')
    return {'files':checked,'count':len(checked),'all_match':True,'freeze_commit':FREEZE,
            'remote_commit_url':remote['commit_url'],'remote_lock_url':remote['file_url'],
            'remote_lock_blob_sha':remote['file_blob_sha'],'source_lock_sha256':LOCK_SHA256,
            'remote_verification':'Independent GitHub connector fetch of commit and SOURCE_LOCK; Git objects checked locally',
            'independent_timestamp_custody_claimed':False}


def audit(args):
    source = args.repo/RELATIVE_T6
    saved = args.attempt/'results'
    protocol = read_json(source/'PROTOCOL.json')
    result = read_json(saved/'RESULT.json')
    execution = read_json(args.attempt/'EXECUTION.json')
    fits = read_json(saved/'FIT_RESULTS.json')
    curves = rows(saved/'CANDIDATE_CURVES.jsonl')
    receipt = read_json(saved/'NATIVE_RECEIPT.json')
    training = read_json(saved/'TRAINING_INPUTS.json')
    assessment = read_json(saved/'ASSESSMENT_INPUTS.json')
    regression = read_json(source/'REGRESSION_INPUTS.json')
    remote = read_json(args.remote_evidence)
    input_paths = [p for p in saved.iterdir() if p.is_file()]+[args.attempt/'EXECUTION.json',source/'SOURCE_LOCK.json']
    input_hashes = {str(p):sha(p.read_bytes()) for p in input_paths}
    report = {'status':'in_progress','source':source_review(args.repo,source,execution,remote),
              'fixed_arithmetic_checks':fixed_arithmetic_checks(),'experiment_execution':execution}

    # Independent ordinary integer oracle over saved native journal bytes.
    journal_bytes = (saved/'NATIVE_CALLS.jsonl').read_bytes()
    journal = [json.loads(line) for line in journal_bytes.splitlines()]
    require(len(journal)%2==0,'journal has intent/return pairs')
    calls = {}
    trace = hashlib.sha256()
    prior_clock = -1
    for offset in range(0,len(journal),2):
        intent,returned = journal[offset:offset+2]
        sequence = offset//2+1
        require(intent['phase']=='intent' and returned['phase']=='returned'
                and intent['sequence']==returned['sequence']==sequence,'ordered journal phases and sequence')
        require(prior_clock <= intent['monotonic_ns'] <= returned['monotonic_ns'],'journal monotonic timestamps')
        prior_clock = returned['monotonic_ns']
        expected = q32_oracle(intent['arguments'])
        require(intent['expected']==returned['value']==expected,'independent Q32 journal result')
        require(round(intent['input_gradient']*S)==intent['arguments'][0],'journal gradient encoding')
        trace.update((json.dumps([intent['arguments'],expected],separators=(',',':'))+'\n').encode())
        calls[sequence] = (intent,returned)
    count = len(calls)
    require(count <= protocol['maximum_native_calls']==4896,'maximum native budget')
    require(receipt==result['native'] and receipt['calls']==count and receipt['mismatches']==0,'receipt call totals')
    require(receipt['journal']['all_intents_completed'] and receipt['journal']['intent_sequences']==count
            and receipt['journal']['validated_return_sequences']==count,'all intents have validated returns')
    require(receipt['journal']['bytes']==len(journal_bytes) and receipt['journal']['sha256']==sha(journal_bytes),
            'journal byte length and digest')
    require(receipt['trace_sha256']==trace.hexdigest(),'recomputed native trace digest')
    require(receipt['image_sha256']==protocol['native_image_sha256'] and not receipt['production_owner_or_adoption_authority'],
            'native image and research scope')
    report['native']={'calls':count,'all_pairs_verified':True,'mismatches':0,'journal_sha256':sha(journal_bytes),
                      'integer_oracle':'Independent sequential signed magnitude truncation and clamp; saved calls only'}

    # Establish old-data provenance without regenerating worlds or rerunning T5.
    manifest = read_json(source/'REGRESSION_SOURCE_MANIFEST.json')
    require(sha((source/'REGRESSION_INPUTS.json').read_bytes())==manifest['snapshot_sha256'],'regression snapshot identity')
    for name,identity in manifest['source_files'].items():
        data = (args.old_t5/name).read_bytes()
        require(len(data)==identity['bytes'] and sha(data)==identity['sha256'],'old T5 source '+name)
    old_training = read_json(args.old_t5/'TRAINING_INPUTS.json')
    old_fits = read_json(args.old_t5/'FIT_RESULTS.json')
    old_curves = rows(args.old_t5/'TRAINING_CURVES.jsonl')
    old_cycles = set()
    old_by_seed = defaultdict(list)
    for row in old_curves:
        if row['method']=='shared_broadcast':
            old_by_seed[row['seed']].append(row)
    for seed,selected in old_by_seed.items():
        history = [tuple(selected[0]['parameters_q32'])]
        for row in selected:
            state = tuple(row['next_parameters_q32'])
            if len(history)>=2 and state==history[-2] and state!=history[-1]:
                old_cycles.add(seed)
            history.append(state)
    require(old_cycles==set(protocol['regression_seeds']),'all and only original T5 cycling families selected')
    for seed in protocol['regression_seeds']:
        require(regression['worlds'][str(seed)]==old_training['worlds'][str(seed)],'exact saved old worlds')
        old = next(x for x in old_fits if x['seed']==seed and x['method']=='shared_broadcast')
        snapshot = next(x for x in regression['saved_fixed_baseline_fits'] if x['seed']==seed)
        require(old==snapshot,'original saved T5 endpoint, no selected cycle phase')

    evaluator = Evaluator()
    new_seeds = protocol['replicate_seeds']
    require(new_seeds==list(range(276001,276025)),'fixed new seed inventory')
    require(set(training['worlds'])==set(assessment)==set(map(str,new_seeds)),'all 24 saved training/assessment inputs')
    for seed in new_seeds:
        require(len(training['worlds'][str(seed)])==12 and len(assessment[str(seed)])==32,'fixed world counts')
        evaluator.register(('new_families',seed),training['worlds'][str(seed)])
        evaluator.register(('assessment',seed),assessment[str(seed)])
    for seed in protocol['regression_seeds']:
        evaluator.register(('old_T5_regression',seed),regression['worlds'][str(seed)])

    expected_ids = [('new_families',seed,arm) for seed in new_seeds for arm in protocol['methods']]
    expected_ids += [('old_T5_regression',seed,'monotone_backtracking') for seed in protocol['regression_seeds']]
    require([(f['domain'],f['seed'],f['arm']) for f in fits]==expected_ids,'51 fits in predeclared order')
    grouped = defaultdict(list)
    for row in curves:
        grouped[(row['domain'],row['seed'],row['arm'])].append(row)
    require(set(grouped) <= set(expected_ids),'no extra curve families or arms')
    next_native = 1
    fit_reports = []
    quarter, floor = point('0.25'), point(protocol['adaptive_acceptance']['strict_improvement_floor_decimal'])
    for fitted in fits:
        ident = (fitted['domain'],fitted['seed'],fitted['arm'])
        dataset = ident[:2]
        selected = grouped[ident]
        raw = [0,0]
        step = S//32
        tally = Counter()
        history = [(0,0)]
        seen = {(0,0)}
        initial = evaluator.evaluate(dataset,0)
        for index,row in enumerate(selected,1):
            label = str(ident)+' candidate '+str(index)
            require(row['candidate_index']==index and row['parameters_q32']==raw and row['step_q32']==step,label+' state/step')
            require(row['native_sequence_start']==next_native and row['native_sequence_end']==next_native+1,label+' call ownership')
            direction = row['normalized_direction']
            require(direction in ([1.0,1.0],[-1.0,-1.0]),label+' tied normalized direction')
            require(row['native_wrapper_input']==[-x for x in direction],label+' wrapper sign')
            gradient = row['raw_gradient']
            scale = max(map(abs,gradient))
            require(gradient[0]==gradient[1] and scale>0 and row['normalization_scale']==scale
                    and direction==[x/scale for x in gradient],label+' normalization')
            delta = []
            for coordinate in range(2):
                intent,returned = calls[next_native+coordinate]
                wanted = [round(-direction[coordinate]*S),-S,step,S,-S//32,S//32]
                require(intent['arguments']==wanted and intent['input_gradient']==-direction[coordinate],label+' native arguments')
                delta.append(returned['value'])
            next_native += 2
            require(delta==row['native_delta_q32'] and max(map(abs,delta))==step,label+' exact native step')
            bound = protocol['parameter_bound_q32']
            candidate = [max(-bound,min(bound,raw[j]+delta[j])) for j in range(2)]
            require(candidate==row['candidate_parameters_q32'] and candidate[0]==candidate[1],label+' projected candidate')
            current = evaluator.evaluate(dataset,raw[0])
            following = evaluator.evaluate(dataset,candidate[0])
            for key,state,computed in [('current_interval',raw,current),('candidate_interval',candidate,following)]:
                surrounds(row[key]['utility'],computed[0],label+' '+key+' utility')
                surrounds(row[key]['tied_derivative'],computed[1],label+' '+key+' derivative')
            displacement = quotient(point(candidate[0]-raw[0]),S)
            derivative = times(current[1],displacement)
            gain = exact_difference(following[0],current[0],candidate==raw)
            certificate = row['certificate']
            surrounds(certificate['directional_derivative_interval'],derivative,label+' directional interval')
            surrounds(certificate['training_improvement_interval'],gain,label+' improvement interval')
            threshold = plus(times(quarter,point(max(0.0,certificate['directional_derivative_interval'][1]))),floor)
            surrounds(certificate['armijo_plus_floor_interval'],threshold,label+' fixed floor threshold')
            certified = (certificate['directional_derivative_interval'][0]>0
                         and certificate['training_improvement_interval'][0]>=certificate['armijo_plus_floor_interval'][1])
            require(certificate['certified_acceptance']==certified,label+' saved predicate')
            strict = (derivative[0]>0 and gain[0]>=plus(times(quarter,point(derivative[1])),floor)[1])
            if certified:
                require(strict and gain[0]>floor[1],label+' independent 80-digit Armijo and strict gain')
                COUNTS['independent_certified_candidates'] += 1
            elif strict:
                COUNTS['conservative_interval_rejections'] += 1
            close_float(row['training_before'],current[0],label+' before score')
            close_float(row['training_candidate'],following[0],label+' candidate score')
            close_float(2*gradient[0],current[1],label+' tied gradient')
            close_float(sum(row['reference_gradient']),current[1],label+' tied independent-reference diagnostic')
            observed = row['training_candidate']-row['training_before']
            require(row['observed_candidate_change']==observed,label+' observed subtraction')
            zero = candidate==raw
            take = False if zero else (ident[2]=='fixed_normalized' or certified)
            require(row['accepted']==take,label+' accept/reject decision')
            reason = ('zero_actual_update_stop' if zero else 'fixed_nonzero_proposal_accepted'
                      if ident[2]=='fixed_normalized' else 'certified_armijo_plus_floor'
                      if certified else 'armijo_or_floor_not_certified')
            require(row['decision_reason']==reason,label+' reason')
            tally['candidate_proposals'] += 1
            tally['candidate_objective_decreases'] += observed < -1e-12
            tally['zero_actual_updates'] += zero
            tally['gradient_wrong_directions'] += row['gradient_dot_reference'] < 0
            tally['adverse_first_order_candidates'] += row['reference_dot_actual_candidate'] < 0
            next_step = step
            if take:
                tally['accepted_proposals'] += 1
                tally['accepted_objective_decreases'] += observed < -1e-12
                tally['certified_accepted_steps'] += certified
                tally['repeated_accepted_states'] += tuple(candidate) in seen
                tally['accepted_two_cycles'] += len(history)>=2 and tuple(candidate)==history[-2] and tuple(candidate)!=history[-1]
                raw = candidate[:]
                seen.add(tuple(raw));history.append(tuple(raw))
            else:
                tally['rejected_proposals'] += 1
                if ident[2]=='monotone_backtracking' and not zero:
                    next_step = max(1,step//2)
            require(row['next_parameters_q32']==raw and row['next_step_q32']==next_step,label+' state transition')
            require(row['accepted_state_change']==(observed if take else 0.0),label+' accepted change reporting')
            if zero or (not take and ident[2]=='monotone_backtracking' and step==1):
                require(index==len(selected),label+' stop is terminal')
            else:
                step = next_step
        proposed = len(selected)
        stop = fitted['stop_reason']
        batches = proposed+(stop=='computed_zero_shared_gradient')
        require(proposed<=48 and (stop!='candidate_budget_exhausted' or proposed==48),'per-fit proposal maximum and terminal reason')
        if stop=='zero_actual_update':require(bool(selected) and selected[-1]['decision_reason']=='zero_actual_update_stop','zero stop evidence')
        if stop=='minimum_step_rejected':require(bool(selected) and selected[-1]['step_q32']==1 and not selected[-1]['accepted'],'minimum-step stop evidence')
        require(stop in ['candidate_budget_exhausted','computed_zero_shared_gradient','zero_actual_update','minimum_step_rejected'],'known stopping condition')
        tally['native_calls'] = 2*proposed
        tally['unused_candidate_budget'] = 48-proposed
        for name in ['candidate_proposals','accepted_proposals','rejected_proposals','native_calls','unused_candidate_budget',
                     'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases','certified_accepted_steps',
                     'repeated_accepted_states','accepted_two_cycles','gradient_wrong_directions','adverse_first_order_candidates']:
            require(fitted[name]==tally[name],str(ident)+' fit counter '+name)
        logical = {'gradient_world_evaluations':12*batches,'reference_world_evaluations':12*batches,
                   'candidate_world_scores':12*proposed,'interval_world_evaluations':12*(1+proposed),
                   'initial_and_final_world_scores':24,'native_scalar_calls':2*proposed,'horizon':10}
        require(fitted['logical_counts']==logical,str(ident)+' all extra evaluation counts')
        require(fitted['parameters_q32']==raw and fitted['parameters']==[x/S for x in raw]
                and fitted['final_step_q32']==step,str(ident)+' final parameters and step')
        final = evaluator.evaluate(dataset,raw[0])
        for name,computed in [('initial_interval',initial),('final_interval',final)]:
            surrounds(fitted[name]['utility'],computed[0],str(ident)+' '+name+' utility')
            surrounds(fitted[name]['tied_derivative'],computed[1],str(ident)+' '+name+' derivative')
        gain = exact_difference(final[0],initial[0],raw==[0,0])
        surrounds(fitted['final_training_gain_interval'],gain,str(ident)+' final gain')
        close_float(fitted['initial_training_ndu'],initial[0],str(ident)+' initial score')
        close_float(fitted['final_training_ndu'],final[0],str(ident)+' final score')
        require(fitted['observed_training_gain']==fitted['final_training_ndu']-fitted['initial_training_ndu'],'fit observed gain')
        if ident[2]=='monotone_backtracking':
            require(tally['accepted_proposals']==tally['certified_accepted_steps'] and tally['accepted_objective_decreases']==0
                    and tally['repeated_accepted_states']==tally['accepted_two_cycles']==0,'adaptive accepted states strictly improve without cycles')
        item = {'domain':ident[0],'seed':ident[1],'arm':ident[2],'final_q32':raw,'stop_reason':stop,
                'counts':dict(tally),'logical_counts':logical,'independent_final_training_gain':interval_strings(gain)}
        if ident[0]=='old_T5_regression':
            old = next(x for x in regression['saved_fixed_baseline_fits'] if x['seed']==ident[1])
            require(fitted['saved_T5_final_training_ndu']==old['final_training_ndu'],'old fixed endpoint copied without phase selection')
            require(fitted['observed_gain_over_saved_T5_final']==fitted['final_training_ndu']-old['final_training_ndu'],'old endpoint comparison arithmetic')
            old_value = evaluator.evaluate(dataset,old['parameters_q32'][0])[0]
            close_float(old['final_training_ndu'],old_value,'independent saved T5 endpoint utility')
            old_gap = exact_difference(final[0],old_value,raw==old['parameters_q32'])
            qualified = (tally['accepted_proposals']>0 and dec(fitted['final_training_gain_interval'][0])>floor[0]
                         and tally['certified_accepted_steps']==tally['accepted_proposals']
                         and tally['repeated_accepted_states']==tally['accepted_two_cycles']==tally['accepted_objective_decreases']==0)
            require(fitted['mechanism_qualified']==qualified and qualified,'nonvacuous old regression qualification')
            item.update(mechanism_qualified=qualified,independent_gain_over_original_T5_endpoint=interval_strings(old_gap),
                        original_T5_final_training_ndu=old['final_training_ndu'])
        fit_reports.append(item)
        if len(fit_reports)%12==0:
            print('verified_saved_fits',len(fit_reports),'cached_states',len(evaluator.cache),flush=True)
    require(next_native==count+1 and sum(x['native_calls'] for x in fits)==count,'every native call owned exactly once')

    # Retain and independently score every saved new-family assessment outcome.
    require([row['seed'] for row in result['new_family_results']]==new_seeds,'all assessment rows retained in order')
    outcomes = []
    by_arm_gains = defaultdict(list)
    by_arm_values = defaultdict(list)
    paired = []
    for row in result['new_family_results']:
        seed = row['seed']; key = ('assessment',seed)
        initial = evaluator.evaluate(key,0)[0]
        close_float(row['initial_ndu'],initial,'assessment initial '+str(seed))
        arm_bounds = {}; arm_parameters = {}; details = {}
        for arm in protocol['methods']:
            fitted = next(f for f in fits if (f['domain'],f['seed'],f['arm'])==('new_families',seed,arm))
            raw_t = fitted['parameters_q32'][0]
            value = evaluator.evaluate(key,raw_t)[0]
            gain = exact_difference(value,initial,raw_t==0)
            saved_arm = row['arms'][arm]
            close_float(saved_arm['ndu'],value,'assessment score '+str(seed)+' '+arm)
            close_float(saved_arm['gain_over_initial'],gain,'assessment gain '+str(seed)+' '+arm)
            require(saved_arm['gain_over_initial']==saved_arm['ndu']-row['initial_ndu'],'assessment reported subtraction')
            outcome_sign = sign(gain)
            require(outcome_sign is not None,'assessment gain sign resolved at 80 digits')
            require(outcome_sign==((saved_arm['gain_over_initial']>0)-(saved_arm['gain_over_initial']<0)),'assessment gain sign agrees')
            arm_bounds[arm]=value;arm_parameters[arm]=raw_t
            details[arm]={'reported_ndu':saved_arm['ndu'],'reported_gain':saved_arm['gain_over_initial'],
                          'independent_gain_interval':interval_strings(gain),'sign':outcome_sign,'q32':raw_t}
            by_arm_gains[arm].append(saved_arm['gain_over_initial']);by_arm_values[arm].append(saved_arm['ndu'])
        gap = exact_difference(arm_bounds['monotone_backtracking'],arm_bounds['fixed_normalized'],
                               arm_parameters['monotone_backtracking']==arm_parameters['fixed_normalized'])
        gap_sign = sign(gap)
        require(gap_sign is not None,'paired assessment outcome resolved')
        saved_gap = row['arms']['monotone_backtracking']['ndu']-row['arms']['fixed_normalized']['ndu']
        require(gap_sign==((saved_gap>0)-(saved_gap<0)),'paired assessment sign agrees')
        paired.append(saved_gap)
        outcomes.append({'seed':seed,'arms':details,'paired_outcome':gap_sign,
                         'independent_paired_gap':interval_strings(gap),
                         'same_final_q32':arm_parameters['monotone_backtracking']==arm_parameters['fixed_normalized']})
    for arm in protocol['methods']:
        selected = [f for f in fits if f['domain']=='new_families' and f['arm']==arm]
        summary = result['arms'][arm]
        count_names = ['candidate_proposals','accepted_proposals','rejected_proposals','unused_candidate_budget','native_calls',
                       'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases',
                       'certified_accepted_steps','repeated_accepted_states','accepted_two_cycles']
        for name in count_names:require(summary[name]==sum(f[name] for f in selected),'new-arm total '+arm+' '+name)
        require(summary['stop_reasons']==dict(Counter(f['stop_reason'] for f in selected)),'arm stop counts')
        for name,value in summary['logical_counts'].items():
            require(value==sum(f['logical_counts'][name] for f in selected),'arm logical cost '+name)
        gains = by_arm_gains[arm]
        expected = {'mean_assessment_ndu':statistics.mean(by_arm_values[arm]),'mean_gain_over_initial':statistics.mean(gains),
                    'worst_gain_over_initial':min(gains),'improved_families':sum(g>0 for g in gains),
                    'worsened_families':sum(g<0 for g in gains),'equal_families':sum(g==0 for g in gains)}
        for name,value in expected.items():require(summary[name]==value,'assessment summary '+arm+' '+name)
    expected_paired = {'mean':statistics.mean(paired),'worst':min(paired),
                       'wins':sum(x>0 for x in paired),'losses':sum(x<0 for x in paired),'ties':sum(x==0 for x in paired)}
    require(result['paired_adaptive_minus_fixed']==expected_paired,'all paired assessment outcomes')
    require(result['additional_assessment_world_scores']==24*32*3,'assessment cost accounting')
    require(result['all_fits_completed_before_assessment_generation'] and not result['independent_data_custody'],'assessment-order claim and custody scope')
    require(result['old_data_regression']['fits']==[f for f in fits if f['domain']=='old_T5_regression'],
            'all old regression fits retained in final result')
    require(result['old_data_regression']['all_three_mechanisms_qualified'] and all(
        x['mechanism_qualified'] for x in fit_reports if x['domain']=='old_T5_regression'),'all three old mechanisms nonvacuously qualified')
    require(all(sha(p.read_bytes())==input_hashes[str(p)] for p in input_paths),'saved inputs unchanged during review')
    report.update(status='passed',fits=fit_reports,new_assessment_outcomes=outcomes,
                  new_arm_summaries=result['arms'],paired_assessment=result['paired_adaptive_minus_fixed'],
                  old_regression_summary=result['old_data_regression']['summary'],
                  total_proposals=sum(f['candidate_proposals'] for f in fits),
                  total_accepted=sum(f['accepted_proposals'] for f in fits),
                  total_rejected=sum(f['rejected_proposals'] for f in fits),
                  total_unused=sum(f['unused_candidate_budget'] for f in fits),
                  original_logical_counts={name:sum(f['logical_counts'][name] for f in fits)
                                           for name in fits[0]['logical_counts'] if name!='horizon'},
                  original_assessment_world_scores=result['additional_assessment_world_scores'],
                  evidence_input_sha256=input_hashes,
                  independent_numerics={'precision_decimal_digits':PRECISION,'rounding':['ROUND_FLOOR','ROUND_CEILING'],
                    'method':'Forward dual-number differentiation through action-expanded Bellman terms; independent code, no experiment imports',
                    'cached_unique_states':len(evaluator.cache),'saved_world_value_and_derivative_evaluations':dict(evaluator.world_evaluations),
                    'float_diagnostic_tolerance':'1e-12; used only for approximate reported scores/gradients, not interval inclusion or acceptance',
                    'acceptance_and_interval_checks_use_exact_inequalities':True,
                    'ordinary_reported_objectives_are_not_claimed_exact':True},
                  counters=dict(COUNTS),new_scientific_worlds_generated=0,new_training_updates=0,native_calls_by_reviewer=0,
                  scope='Saved finite-model result validation; no claim of general superiority, independent data custody, production NDU, or RSI')
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,default=Path('/tmp/hepta-cell-222d/repo'))
    parser.add_argument('--attempt',type=Path,default=Path('/tmp/hepta-cell-222d/t6-local'))
    parser.add_argument('--old-t5',type=Path,default=Path('/tmp/hepta-cell-222d/t5-local/results'))
    parser.add_argument('--remote-evidence',type=Path,default=Path('/tmp/hepta-cell-222d-t6-results-review.remote.json'))
    parser.add_argument('--output',type=Path,default=Path('/tmp/hepta-cell-222d-t6-results-review.json'))
    args = parser.parse_args()
    started_cpu,started_wall = time.process_time(),time.perf_counter()
    record = {'status':'failed'}
    try:
        record = audit(args)
    except Exception as error:
        record.update(error_type=type(error).__name__,error=str(error),counters=dict(COUNTS))
        raise
    finally:
        record['review_cost']={'cpu_seconds':time.process_time()-started_cpu,'wall_seconds':time.perf_counter()-started_wall,
                              'included_in_original_experiment_budget':False,'native_calls':0,'new_training':False,
                              'purpose':'Independent validation of saved data and states only'}
        record['reviewer_python']=sys.version
        record['reviewer_source_sha256']=sha(Path(__file__).read_bytes())
        args.output.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'status':record['status'],'source_files':record['source']['count'],
                      'native_calls_checked':record['native']['calls'],'total_proposals':record['total_proposals'],
                      'paired_assessment':record['paired_assessment'],'review_cost':record['review_cost'],
                      'independent_numerics':record['independent_numerics']},indent=2),flush=True)


if __name__=='__main__':
    main()
