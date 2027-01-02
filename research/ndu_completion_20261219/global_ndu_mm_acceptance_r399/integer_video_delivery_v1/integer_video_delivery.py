"""One fixed-weight integer delivery of saved pixels; no training or optimizer."""
from fractions import Fraction
from math import isqrt
import struct
import time

import integer_fp32_dyadic_mix as kernel
from integer_video_transport import (InputSet, OutputSink, P, K, WORDS,
    WINDOW_WORDS, require, error_record)

SUM_BITS = 512
SUM_CHECKS = 8388608
RATIONAL_BITS = 4096
RATIONAL_CHECKS = 2048
MSE_DENOMINATOR = WINDOW_WORDS << 298


class Sums:
    def __init__(self, journal):
        self.journal = journal
        journal.update(checked_calls=0, maximum_bits=0, current=None)

    def op(self, operation, a, b=None):
        row = {'operation': operation, 'operands': [a] if b is None else [a,b], 'status': 'ENTERED'}
        self.journal['current'] = row; self.journal['checked_calls'] += 1
        require(self.journal['checked_calls'] <= SUM_CHECKS, '512-bit aggregation operation cap')
        for x in row['operands']:
            self.check(x)
        if operation == 'add': result = a+b
        elif operation == 'sub': result = a-b
        elif operation == 'mul': result = a*b
        elif operation == 'shl':
            require(type(b) is int and 0 <= b <= 511, 'aggregation shift')
            result = a << b
        elif operation == 'abs': result = abs(a)
        else: raise ValueError('aggregation operation')
        row['returned_value'] = result
        self.check(result); row['status'] = 'RETURNED'
        return result

    def check(self, x):
        require(type(x) is int, 'aggregation plain int')
        bits = abs(x).bit_length()
        self.journal['maximum_bits'] = max(self.journal['maximum_bits'], bits)
        require(bits <= SUM_BITS, 'aggregation integer bit cap')


class Exact:
    def __init__(self, journal):
        self.journal = journal
        journal.update(checked_calls=0, maximum_bits=0, current=None)

    def check(self, value):
        if type(value) is int:
            size = abs(value).bit_length()
        elif isinstance(value, Fraction):
            size = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        else:
            raise TypeError('exact rational value required')
        self.journal['maximum_bits'] = max(self.journal['maximum_bits'], size)
        require(size <= RATIONAL_BITS, 'exact NDU bit cap')

    def op(self, operation, a, b):
        row = {'operation': operation, 'operands': [a,b], 'status': 'ENTERED'}
        self.journal['current'] = row; self.journal['checked_calls'] += 1
        require(self.journal['checked_calls'] <= RATIONAL_CHECKS, 'exact NDU operation cap')
        self.check(a); self.check(b)
        if operation == 'add': result = a+b
        elif operation == 'sub': result = a-b
        elif operation == 'mul': result = a*b
        elif operation == 'div':
            require(b != 0, 'exact nonzero divisor')
            result = Fraction(a)/b
        else: raise ValueError('exact operation')
        row['returned_value'] = result
        self.check(result); row['status'] = 'RETURNED'
        return result


def decode_units(word, row):
    """Independent algebraic word-to-integer decoder; one unit is 2^-149."""
    row.update(word=word, status='ENTERED')
    require(type(word) is int and 0 <= word <= 0xffffffff, 'reference u32 word')
    magnitude = word & 0x7fffffff
    require(magnitude == 0 or (word < 0x80000000 and word <= 0x3f800000),
            'reference finite unit-interval word')
    exponent, fraction = divmod(magnitude, 1 << 23)
    value = fraction if exponent == 0 else ((1 << 23)+fraction) << (exponent-1)
    row.update(exponent=exponent, fraction=fraction, units=value,
               negative_zero=word == 0x80000000, status='RETURNED')
    return value


def close_ndu(windows, original_regret, journal):
    """One new 34-atom objective and one isqrt call with two integer witnesses."""
    journal.update(status='ENTERED', atoms=[], root={}, arithmetic={},
                   root_calls_entered=0, root_calls_returned=0, current_atom=None)
    arithmetic = Exact(journal['arithmetic'])
    mean_sum = Fraction(0); second_sum = Fraction(0)
    journal['running_moments'] = {'sum': mean_sum, 'sum_squares': second_sum}
    for i, window in enumerate(windows):
        row = {'window': i, 'mse': window['delivered_mse'], 'status': 'ENTERED'}
        journal['current_atom'] = row; journal['atoms'].append(row)
        row['payoff'] = arithmetic.op('sub', Fraction(-1,4), row['mse'])
        require(Fraction(-5,4) <= row['payoff'] <= Fraction(-1,4), 'common terminal support')
        row['square'] = arithmetic.op('mul', row['payoff'], row['payoff'])
        mean_sum = arithmetic.op('add', mean_sum, row['payoff'])
        journal['running_moments']['sum'] = mean_sum
        second_sum = arithmetic.op('add', second_sum, row['square'])
        journal['running_moments']['sum_squares'] = second_sum
        row['status'] = 'RETURNED'
    journal['mean'] = arithmetic.op('div', mean_sum, 34)
    journal['second_moment'] = arithmetic.op('div', second_sum, 34)
    journal['mean_square'] = arithmetic.op('mul', journal['mean'], journal['mean'])
    journal['variance'] = arithmetic.op('sub', journal['second_moment'], journal['mean_square'])
    require(journal['variance'] >= 0, 'nonnegative variance')
    journal['radicand'] = arithmetic.op('add', Fraction(1), journal['variance'])
    journal['stage'] = 'root_integer_enclosure'
    root = journal['root']; root['precision'] = 64
    root['numerator'] = journal['radicand'].numerator
    root['denominator'] = journal['radicand'].denominator
    root['scaled_numerator'] = root['numerator'] << 128
    arithmetic.check(root['scaled_numerator'])
    root['quotient'] = root['scaled_numerator']//root['denominator']
    arithmetic.check(root['quotient'])
    journal['root_calls_entered'] += 1
    root['integer_floor'] = isqrt(root['quotient'])
    journal['root_calls_returned'] += 1
    arithmetic.check(root['integer_floor'])
    root['lower_square_product'] = root['integer_floor']**2*root['denominator']
    arithmetic.check(root['lower_square_product'])
    root['upper_square_product'] = (root['integer_floor']+1)**2*root['denominator']
    arithmetic.check(root['upper_square_product'])
    require(root['lower_square_product'] <= root['scaled_numerator'] < root['upper_square_product'],
            'integer root enclosure witnesses')
    root['exact'] = root['lower_square_product'] == root['scaled_numerator']
    root['lower'] = Fraction(root['integer_floor'], 1 << 64)
    root['upper'] = Fraction(root['integer_floor']+(not root['exact']), 1 << 64)
    journal['risk_penalty_lower'] = arithmetic.op('mul', Fraction(1,4),
        arithmetic.op('sub', root['lower'], Fraction(1)))
    journal['risk_penalty_upper'] = arithmetic.op('mul', Fraction(1,4),
        arithmetic.op('sub', root['upper'], Fraction(1)))
    journal['objective_lower'] = arithmetic.op('sub', journal['mean'], journal['risk_penalty_upper'])
    journal['objective_upper'] = arithmetic.op('sub', journal['mean'], journal['risk_penalty_lower'])
    require(journal['objective_lower'] <= journal['objective_upper'], 'objective interval ordering')
    journal['original_ideal_regret_upper'] = original_regret
    journal['integer_family_regret_upper'] = arithmetic.op('add',original_regret,Fraction(1,1 << 23))
    journal['ideal_optimum_to_this_delivery_upper'] = arithmetic.op('add',original_regret,Fraction(1,1 << 24))
    journal['current_atom'] = None; journal['status'] = 'COMPLETE'
    return journal


def run_delivery(input_directory, output_path, journal):
    """Return the same caller-owned journal; each fixed pixel kernel called once.

    Physical owner supplies the CPU/AS/wall limits and retains this journal even
    on exceptions. Source pins must be verified by that owner before import.
    """
    require(type(journal) is dict and not journal, 'fresh delivery journal')
    journal.update(schema='hepta.integer-video-delivery.v1', status='ENTERED',
        objective_family='global_terminal_empirical_quality', posthoc_observed_windows=True,
        new_holdout_claimed=False, model_calls=0, optimizer_calls=0, old_reducer_calls=0,
        kernel_calls_entered=0, kernel_calls_returned=0, completed_words=0,
        kernel_checked_operations=0, kernel_maximum_bits=0, completed_windows=0,
        input_journal={}, output_journal={}, sums={}, windows=[], current_word=None,
        last_completed_word=None, current_window=None, first_error=None, secondary_errors=[],
        pending_output_hex='', ndu={}, frozen_weight=[P,1 << K])
    start = time.monotonic_ns(); deadline = time.monotonic()+360
    inputs = None
    sums = Sums(journal['sums']); sink = None; primary = None
    pending = bytearray(); pending_start = 0
    global_error = 0; total_sse = 0; total_ideal_sse = 0
    try:
        inputs = InputSet(input_directory, journal['input_journal'])
        inputs.load()
        sink = OutputSink(output_path, journal['output_journal'])
        for window in range(34):
            current = {'window':window, 'capture':inputs.captures[window],
                'start':inputs.starts[window], 'words_completed':0,
                'sse_integer':0, 'ideal_sse_integer':0, 'sse_terms':0, 'ideal_sse_terms':0,
                'max_pixel_error_numerator':0,
                'status':'ENTERED', 'last_word':None}
            journal['current_window'] = current; journal['windows'].append(current)
            for offset in range(WINDOW_WORDS):
                i = window*WINDOW_WORDS+offset
                if i % 4096 == 0:
                    require(time.monotonic() < deadline, 'delivery work deadline')
                cw, fw, tw = (inputs.words[role][i] for role in ('copy','final100','target'))
                item = {'index':i,'window':window,'offset':offset,'copy_word':cw,
                        'final_word':fw,'target_word':tw,'status':'ENTERED',
                        'kernel':{},'reference_decodes':{}}
                journal['current_word'] = item
                journal['kernel_calls_entered'] += 1
                word = kernel.mix_fp32_word(cw,fw,P,K,journal=item['kernel'])
                item['returned_word'] = word; journal['kernel_calls_returned'] += 1
                journal['kernel_checked_operations'] += item['kernel']['checked_operations']
                journal['kernel_maximum_bits'] = max(journal['kernel_maximum_bits'],item['kernel']['maximum_integer_bits'])
                require(item['kernel']['status'] == 'COMPLETE', 'pixel kernel complete')
                values = {}
                for name, bits in (('copy',cw),('final',fw),('target',tw),('output',word)):
                    row = {}; item['reference_decodes'][name] = row
                    values[name] = decode_units(bits,row)
                item['target_difference'] = sums.op('sub',values['output'],values['target'])
                item['squared_error'] = sums.op('mul',item['target_difference'],item['target_difference'])
                current['sse_integer'] = sums.op('add',current['sse_integer'],item['squared_error'])
                current['sse_terms'] += 1
                item['ideal_left'] = sums.op('mul',(1 << K)-P,values['copy'])
                item['ideal_right'] = sums.op('mul',P,values['final'])
                item['ideal_numerator'] = sums.op('add',item['ideal_left'],item['ideal_right'])
                item['scaled_target'] = sums.op('shl',values['target'],K)
                item['ideal_difference'] = sums.op('sub',item['ideal_numerator'],item['scaled_target'])
                item['ideal_squared_error'] = sums.op('mul',item['ideal_difference'],item['ideal_difference'])
                current['ideal_sse_integer'] = sums.op('add',current['ideal_sse_integer'],item['ideal_squared_error'])
                current['ideal_sse_terms'] += 1
                item['scaled_output'] = sums.op('shl',values['output'],K)
                item['rounding_difference'] = sums.op('sub',item['scaled_output'],item['ideal_numerator'])
                item['absolute_rounding_difference'] = sums.op('abs',item['rounding_difference'])
                item['rounding_bound_left'] = sums.op('shl',item['absolute_rounding_difference'],25)
                require(item['rounding_bound_left'] <= 1 << (149+K), 'independent pixel error bound')
                current['max_pixel_error_numerator'] = max(current['max_pixel_error_numerator'],item['absolute_rounding_difference'])
                global_error = max(global_error,item['absolute_rounding_difference'])
                pending.extend(struct.pack('<I',word))
                journal['completed_words'] += 1; current['words_completed'] += 1
                item['status'] = 'COMPLETED'; current['last_word'] = item
                journal['last_completed_word'] = item
                if len(pending) == 16384:
                    sink.write(bytes(pending),pending_start)
                    pending.clear(); pending_start = journal['completed_words']
            require(current['words_completed'] == WINDOW_WORDS, 'window word completeness')
            current['mse_denominator'] = MSE_DENOMINATOR
            current['ideal_mse_denominator'] = MSE_DENOMINATOR << (2*K)
            sums.check(current['mse_denominator']); sums.check(current['ideal_mse_denominator'])
            current['delivered_mse'] = Fraction(current['sse_integer'],current['mse_denominator'])
            current['ideal_mse'] = Fraction(current['ideal_sse_integer'],current['ideal_mse_denominator'])
            current['mse_difference'] = current['delivered_mse']-current['ideal_mse']
            require(0 <= current['delivered_mse'] <= 1 and 0 <= current['ideal_mse'] <= 1,
                    'window MSE support')
            require(abs(current['mse_difference']) <= Fraction(1,1 << 24), 'MSE rounding transfer')
            total_sse = sums.op('add',total_sse,current['sse_integer'])
            total_ideal_sse = sums.op('add',total_ideal_sse,current['ideal_sse_integer'])
            journal['pooled_sums'] = {'sse':total_sse,'ideal_sse':total_ideal_sse}
            current['status'] = 'COMPLETE'; journal['completed_windows'] += 1
        if pending:
            sink.write(bytes(pending),pending_start)
            pending.clear(); pending_start = journal['completed_words']
        require(journal['completed_words'] == WORDS and journal['kernel_calls_entered'] ==
                journal['kernel_calls_returned'] == WORDS, 'exact one call per pixel')
        close_ndu(journal['windows'],inputs.selected_regret,journal['ndu'])
        journal['result'] = {'pixel_count':WORDS,'window_count':34,
            'new_raw_expected_bytes':WORDS*4,'weight':[P,1 << K],
            'mean_mse':Fraction(total_sse,MSE_DENOMINATOR*34),
            'mean_ideal_mse':Fraction(total_ideal_sse,(MSE_DENOMINATOR << (2*K))*34),
            'max_abs_pixel_error':Fraction(global_error,1 << (149+K)),
            'objective_interval':[journal['ndu']['objective_lower'],journal['ndu']['objective_upper']],
            'original_selected_ideal_regret_upper':inputs.selected_regret,
            'integer_family_regret_upper':journal['ndu']['integer_family_regret_upper'],
            'ideal_optimum_to_this_delivery_upper':journal['ndu']['ideal_optimum_to_this_delivery_upper'],
            'rounding_value_error_upper':Fraction(1,1 << 24),
            'integer_family':'same exact saved C/F/T, any dyadic p/2^k with 0<=k<=64, one RNE32',
            'physical_costs':None,'global_model_optimum_claimed':False,
            'new_holdout_claimed':False}
        journal['current_word'] = None; journal['current_window'] = None
        journal['status'] = 'WORK_COMPLETE'
    except BaseException as error:
        primary = error; journal['status'] = 'FAILED'
        journal['first_error'] = error_record(error,'delivery')
    finally:
        journal['pending_output_hex'] = bytes(pending).hex()
        journal['pending_output_first_word'] = pending_start
        journal['pending_output_bytes'] = len(pending)
        if sink is not None:
            try:
                sink.finish()
            except BaseException as error:
                if primary is None:
                    primary = error; journal['first_error'] = error_record(error,'output.finish')
                else:
                    journal['secondary_errors'].append(error_record(error,'output.finish'))
        if inputs is not None:
            try:
                inputs.verify_after()
            except BaseException as error:
                if primary is None:
                    primary = error; journal['first_error'] = error_record(error,'input.after')
                else:
                    journal['secondary_errors'].append(error_record(error,'input.after'))
        journal['elapsed_ns'] = time.monotonic_ns()-start
    if primary is None:
        try:
            require(journal['output_journal']['status'] == 'DURABLE_PREFIX' and
                    journal['output_journal']['observed_bytes'] == WORDS*4 and
                    journal['output_journal']['trailing_bytes'] == 0, 'complete durable raw output')
        except BaseException as error:
            primary = error; journal['first_error'] = error_record(error,'final_gate')
    if primary is not None:
        journal['status'] = 'FAILED'
        raise primary
    journal['status'] = 'COMPLETE'
    return journal
