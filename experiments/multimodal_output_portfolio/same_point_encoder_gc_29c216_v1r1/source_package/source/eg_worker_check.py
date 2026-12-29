"""Optional new-worker prerequisite: two analytic laws, 6 real wire commands.

Root owns a separately bounded normal and durable retainer. This function was
not executed by the author and is not part of the 18-command N2 point run.
"""
from fractions import Fraction as F
from hashlib import sha256
import math
import struct


def _wire_domain(inputs):
    finite = (type(inputs) is tuple and len(inputs) == 6
        and all(type(x) is float and math.isfinite(x) for x in inputs))
    if not finite:
        return {'passed': False, 'finite_six_binary64_inputs': False}
    q, p, xm, xp, um, up = inputs
    word = lambda x: struct.pack('>d', x).hex()
    tests = {'finite_six_binary64_inputs': True,
        'probability_in_fixed_interior': 1.0/16.0 <= p <= 15.0/16.0,
        'complement_word_exact': word(q) == word(1.0-p),
        'signed_increments': xm < 0.0 < xp,
        'both_children_in_original_box': -.35 <= um <= 1.0 and -.35 <= up <= 1.0}
    return {'passed': all(tests.values()), 'tests': tests,
        'input_words': tuple(word(x) for x in inputs),
        'expected_complement_word': word(1.0-p),
        'scope': 'FixedInteriorLaw precondition; native numerical admission remains authoritative'}


def qualify(binding, *, retain, check):
    from native_c0_client import NativeClient
    def keep(label, value):
        receipt = retain(label, value)
        if type(receipt) is not dict or receipt.get('durable') is not True:
            raise ValueError('Complete actual durable compatibility return required')
        return receipt
    rows = (
        ((.5, .5, -1., 1., .25, .75),
         {'mean_increment': F(0), 'mean_utility': F(1,2), 'covariance': F(1),
          'cross_moment': F(1,4), 'z': F(1,4)},
         {'weight_minus': F(-1,4), 'weight_plus': F(1,4), 'increment_minus': F(1,8),
          'increment_plus': F(-1,8), 'utility_minus': F(0), 'utility_plus': F(1), 'duration_seconds': F(0)}),
        ((.75, .25, -1., 3., .25, .75),
         {'mean_increment': F(0), 'mean_utility': F(3,8), 'covariance': F(3),
          'cross_moment': F(3,8), 'z': F(1,8)},
         {'weight_minus': F(-1,8), 'weight_plus': F(3,8), 'increment_minus': F(1,32),
          'increment_plus': F(-1,32), 'utility_minus': F(1,2), 'utility_plus': F(1,2), 'duration_seconds': F(0)}))
    keep('worker.fixed_protocol', {'input': rows, 'seeds': (1., 1.), 'tolerance': F(1, 1 << 40),
        'scope': 'finite same-wire/analytic compatibility, not uniform numerical equivalence'})
    client = NativeClient(binding, retain=lambda v: keep('worker.actual_callback', v), before_compute=check)
    checks = []
    try:
        for i, (inputs, primal_expected, reverse_expected) in enumerate(rows):
            check(); digest = sha256(('encoder-GC-worker-fixed-' + str(i)).encode()).hexdigest()
            domain = _wire_domain(inputs)
            keep('worker.linearize.request', {'id': i, 'conditioning_digest': digest,
                'input': inputs, 'wire_domain': domain})
            if not domain['passed']: raise ValueError('Fixed native wire-domain precondition')
            primal = client.linearize(digest, *inputs)
            keep('worker.linearize.return', {'id': i, 'value': primal})
            keep('worker.vjp.request', {'id': i, 'primal': primal, 'mean_bar': 1., 'z_bar': 1.})
            reverse = client.vjp(primal, 1., 1.)
            keep('worker.vjp.return', {'id': i, 'value': reverse})
            for role, value, expected in (('primal', primal, primal_expected), ('VJP', reverse, reverse_expected)):
                for name, exact in expected.items():
                    x = value[name]
                    valid = type(x) is float and math.isfinite(x)
                    error = abs(F.from_float(x) - exact) if valid else None
                    record = {'id': i, 'role': role, 'field': name, 'returned': x,
                        'expected_exact': exact, 'absolute_error': error,
                        'passed': valid and error <= F(1, 1 << 40)}
                    keep('worker.check.return', record); checks.append(record)
                    if not record['passed']: raise ValueError('Fixed native compatibility check')
        client.close()
        result = {'passed': not client.failed and client.closed and client.sequence == 6 and len(client.contexts) == 2,
            'actual_binding': binding, 'commands': client.sequence, 'contexts': len(client.contexts),
            'checks': tuple(checks), 'expected_checks': 24,
            'model_target_C0_cubic_calls': 0, 'uniform_IEEE_or_rebuilt_binary_word_equivalence_claim': False}
        keep('worker.complete_return', result)
        if not result['passed'] or len(checks) != 24: raise ValueError('Complete finite worker qualification')
        return result
    finally:
        if not client.closed: client.abort()
