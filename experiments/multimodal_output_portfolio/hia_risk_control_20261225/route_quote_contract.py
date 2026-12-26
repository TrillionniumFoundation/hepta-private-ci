"""Independent integer contract for the cap39 HIA quote; no model execution."""
import json
from pathlib import Path

PATHS = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
INVALID = (1 << 32)-1
CAP = 39


def expected_word(code):
    if type(code) is not int or not 0 <= code <= 255:
        raise ValueError('The public ABI admits exactly u8 codes')
    if code >= 16 or code % 8 == 7:
        return INVALID
    route, critic = code % 8, code >= 8
    work = 1+16*len(PATHS[route])+2+(4 if critic else 0)
    return work+256*(CAP-work)


def bind_route(route, critic_calls, cap):
    if (type(route) is not int or not 0 <= route < len(PATHS)
            or type(critic_calls) is not int or critic_calls not in (0, 1)
            or type(cap) is not int or cap != CAP):
        raise ValueError('The frozen complete-route contract differs')
    return route+8*critic_calls


def consume_quote(code, actual_word):
    if type(actual_word) is not int or not 0 <= actual_word <= INVALID:
        raise ValueError('The actual native return must be u32')
    if actual_word == INVALID or actual_word != expected_word(code):
        raise ValueError('Invalid route or incorrect cap39 quote')
    work, remaining = actual_word % 256, actual_word // 256
    if work+remaining != CAP:
        raise ValueError('Budget conservation differs')
    return {'route_index': code % 8, 'critic_calls': int(code >= 8),
            'refinement_ticks': 16*len(PATHS[code % 8]),
            'charged_units': work, 'remaining_units': remaining,
            'legacy_actor_calls': 0, 'initialization_calls': 1, 'paired_head_calls': 1}


def workload():
    return {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0,
            'repetitions': 1, 'cases': [
                {'function': 'route_quote', 'arguments': [code],
                 'expected': {'status': 'returned', 'values': [expected_word(code)]}}
                for code in range(256)]}


def write_workload(path):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(workload(), f, indent=2, allow_nan=False)
        f.write('\n')
