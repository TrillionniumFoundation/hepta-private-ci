"""Regression checks for the independent reviewer's unreachable-boundary defect."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import numpy as np
from nonlinear_channels import Model, channels, matched_cost, cost_derivative, boundary_from_cost, force_decomposition, risk_force_derivative_in_h


def main():
    model = Model()
    cases = []
    def reject(name, call):
        try:
            call()
        except ValueError:
            cases.append({'case': name, 'rejected': True})
            return
        raise AssertionError('Invalid physical input was accepted: '+name)
    for field in asdict(model):
        for label, invalid in [('nan', np.nan), ('positive_infinity', np.inf), ('negative_infinity', -np.inf)]:
            reject(field+'_'+label, lambda field=field, invalid=invalid: Model(**{**asdict(model), field: invalid}))
    reject('boundary_below_reflector', lambda: channels(0., -1., model))
    reject('boundary_on_reflector', lambda: channels(0., -.5, model))
    reject('boundary_on_reset', lambda: channels(1., 1., model))
    reject('nonfinite_boundary', lambda: channels(1., np.nan, model))
    reject('coordinate_below_boundary', lambda: channels(-.1, 0., model))
    reject('nonfinite_coordinate', lambda: channels(np.inf, 0., model))
    reject('unreachable_cost_boundary', lambda: matched_cost(-1., model))
    reject('unreachable_cost_derivative_boundary', lambda: cost_derivative(-1., model))
    reject('zero_compiler_cost', lambda: boundary_from_cost(0., model, (-.1, .32)))
    reject('nonfinite_compiler_cost', lambda: boundary_from_cost(np.inf, model, (-.1, .32)))
    reject('nonfinite_compiler_bracket', lambda: boundary_from_cost(.1, model, (-np.inf, .32)))
    reject('force_outside_certified_boundary', lambda: force_decomposition(1., -.1, model))
    reject('force_below_boundary', lambda: force_decomposition(-.1, 0., model))
    reject('risk_force_outside_risk_range', lambda: risk_force_derivative_in_h(1.1, 0., model))
    valid = channels(np.array([0., .1, 1.]), 0., model)
    assert all(np.isfinite(v).all() for v in valid)
    arithmetic_cases = []
    large = Model(reset=2000.)
    for name, call in [('risk_at_large_boundary', lambda: channels(1000., 1000., large)),
                       ('cost_at_large_boundary', lambda: matched_cost(1000., large)),
                       ('cost_derivative_at_large_boundary', lambda: cost_derivative(1000., large))]:
        try:
            call()
        except ArithmeticError:
            arithmetic_cases.append({'case': name, 'explicit_arithmetic_rejection': True})
        else:
            raise AssertionError('Out-of-range arithmetic was not rejected: '+name)
    reject('extreme_force_boundary_rejected_before_sinh', lambda: force_decomposition(1000., 1000., large))
    root = Path(__file__).resolve().parent
    result = {'scope': 'Additional API validity checks prompted by independent review; original scientific protocol and cases unchanged.',
              'initial_source_sha256': hashlib.sha256((root/'history/nonlinear_channels_initial.py').read_bytes()).hexdigest(),
              'current_source_sha256': hashlib.sha256((root/'nonlinear_channels.py').read_bytes()).hexdigest(),
              'cases': cases, 'all_rejected_as_required': True,
              'arithmetic_domain_cases': arithmetic_cases,
              'valid_physical_example_passed': True}
    (root/'DOMAIN_VALIDATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'invalid_cases_rejected': len(cases), 'arithmetic_cases_explicitly_rejected': len(arithmetic_cases), 'valid_example_passed': True}))


if __name__ == '__main__':
    main()
