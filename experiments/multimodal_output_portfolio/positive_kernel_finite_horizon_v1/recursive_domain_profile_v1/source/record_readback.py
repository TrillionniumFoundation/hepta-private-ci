"""Inert complete tagged-record validation, independent of candidate classes."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path

FIELDS = {
    'FeeSchedule': {'static_total', 'terminal', 'current', 'dynamic_root', 'critic',
                    'resource_policy_sha256', 'old_fee_record_sha256', 'hardware_time_calibrated'},
    'ActionWords': {'modality', 'raw_weight_words', 'increment_words', 'child_words',
                    'coefficient_words', 'coefficient_origin'},
    'NodeContract': {'node_identity', 'source_sha256', 'visible_count', 'fees',
                     'stop_gross_range', 'terminal_gross_ranges', 'actions',
                     'action_log_words', 'gross_provenance'},
}


def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('Duplicate retained JSON key')
        out[k] = v
    return out


def readback_records(root, entries):
    counts = {'requests': 0, 'returns': 0, 'exceptions': 0, 'Fraction': 0,
              'tuple': 0, 'bytes': 0, 'dataclasses': 0, 'visits': 0}
    records = []
    for item in entries:
        name = item['name']
        suffix = next((s for s in ('request', 'return', 'exception') if name.endswith('.' + s + '.json')), None)
        if suffix is None:
            continue
        if Path(name).name != name:
            raise ValueError('Bounded basename required')
        raw = (Path(root) / name).read_bytes()
        if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
            raise ValueError('Retained boundary record identity changed')
        obj = json.loads(raw, object_pairs_hook=unique,
            parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite retained JSON')))
        visits = 0
        def walk(value, depth=0):
            nonlocal visits
            visits += 1
            if visits > 250000 or depth > 64:
                raise ValueError('Bounded retained graph required')
            if value is None or type(value) in (str, bool, int):
                return
            if type(value) is list:
                for child in value:
                    walk(child, depth + 1)
                return
            if type(value) is not dict:
                raise TypeError('Unexpected typed JSON atom')
            if '$fraction' in value:
                if set(value) != {'$fraction'} or type(value['$fraction']) is not list or len(value['$fraction']) != 2:
                    raise ValueError('Exact rational tag')
                n, d = value['$fraction']
                if type(n) is not str or type(d) is not str or len(n) > 1300 or len(d) > 1300:
                    raise ValueError('Bounded rational strings')
                f = Fraction(int(n), int(d))
                if (str(f.numerator), str(f.denominator)) != (n, d):
                    raise ValueError('Canonical retained rational')
                counts['Fraction'] += 1
                return
            if '$tuple' in value:
                if set(value) != {'$tuple'} or type(value['$tuple']) is not list:
                    raise ValueError('Exact tuple tag')
                counts['tuple'] += 1
                walk(value['$tuple'], depth + 1)
                return
            if '$bytes_hex' in value:
                if set(value) != {'$bytes_hex', 'bytes', 'sha256'} or type(value['bytes']) is not int:
                    raise ValueError('Exact original bytes tag')
                hx = value['$bytes_hex']
                if (not 0 <= value['bytes'] <= 2 * 1024 * 1024 or type(hx) is not str
                        or len(hx) != 2 * value['bytes'] or any(c not in '0123456789abcdef' for c in hx)):
                    raise ValueError('Bounded canonical original bytes')
                data = bytes.fromhex(hx)
                if hashlib.sha256(data).hexdigest() != value['sha256']:
                    raise ValueError('Original byte argument SHA')
                counts['bytes'] += 1
                return
            if '$type' in value:
                if (set(value) != {'$type', 'fields'} or value['$type'] not in FIELDS
                        or type(value['fields']) is not dict or set(value['fields']) != FIELDS[value['$type']]):
                    raise ValueError('Exact three-type inert registry required')
                counts['dataclasses'] += 1
                walk(value['fields'], depth + 1)
                return
            if any(type(k) is not str or k.startswith('$') for k in value):
                raise ValueError('Unregistered retained tag')
            for child in value.values():
                walk(child, depth + 1)
        walk(obj)
        counts['visits'] += visits
        counts[{'request': 'requests', 'return': 'returns', 'exception': 'exceptions'}[suffix]] += 1
        records.append(dict(item, graph_visits=visits, kind=suffix))
    if (counts['requests'], counts['returns'], counts['exceptions']) != (39, 33, 6):
        raise ValueError('Complete fixed 78 boundary records required')
    return {'schema': 'ndu.b2.recursive-domain.typed-readback.v1', 'passed': True,
            'counts': counts, 'records': records, 'registered_dataclasses': tuple(sorted(FIELDS)),
            'candidate_classes_or_functions_reexecuted': False, 'all_78_records_read': True}
