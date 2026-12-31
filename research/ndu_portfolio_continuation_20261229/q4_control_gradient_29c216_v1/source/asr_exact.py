"""Independent saved arithmetic; draft, no producer or root constructor."""
from fractions import Fraction
import json

INTEGER_BITS = 8192
DECIMAL_CHARS = 2500
ROOT_BITS = 96
SCALE = 1 << ROOT_BITS


class Rejected(ValueError):
    def __init__(self, code, path, message):
        self.code, self.path, self.message = code, path, message
        super().__init__(code + ' at ' + path + ': ' + message)


def need(ok, code, path, message):
    if ok is not True:
        raise Rejected(code, path, message)


def fields(value, names, path):
    need(type(value) is dict and set(value) == set(names), 'FIELDS', path,
         'All and only declared original fields')


def bounded(value, path):
    need(type(value) is Fraction and
         max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= INTEGER_BITS,
         'RATIONAL_BOUND', path, 'Bounded exact Fraction including intermediates')
    return value


def rational(value, path):
    need(type(value) is list and len(value) == 2 and
         all(type(x) is str and 1 <= len(x) <= DECIMAL_CHARS for x in value),
         'RATIONAL_FORMAT', path, 'Two complete bounded decimal strings')
    try:
        a, b = int(value[0]), int(value[1])
    except (ValueError, TypeError) as exc:
        raise Rejected('RATIONAL_DECIMAL', path, 'Exact decimal integers') from exc
    need(str(a) == value[0] and str(b) == value[1] and b > 0,
         'RATIONAL_CANONICAL', path, 'Canonical numerator and positive denominator')
    answer = bounded(Fraction(a, b), path)
    need(answer.numerator == a and answer.denominator == b,
         'RATIONAL_REDUCED', path, 'Reduced rational original')
    return answer


def wire(value, path):
    value = bounded(value, path)
    return [str(value.numerator), str(value.denominator)]


def add(a, b, path):
    return bounded(a + b, path)


def sub(a, b, path):
    return bounded(a - b, path)


def mul(a, b, path):
    return bounded(a * b, path)


def div(a, b, path):
    need(type(b) is Fraction and b != 0, 'ZERO_DENOMINATOR', path,
         'Proved nonzero exact denominator')
    return bounded(a / b, path)


def square(a, path):
    return mul(a, a, path)


def total(values, path):
    result = Fraction(0)
    for value in values:
        result = add(result, value, path)
    return result


def integer(value, lower, upper, path):
    need(type(value) is int and lower <= value <= upper,
         'INTEGER', path, 'Strict bounded integer; bool is not an integer')
    return value


def interval(lower, upper, path):
    need(lower <= upper, 'INTERVAL_ORDER', path, 'Nonempty ordered interval')
    return {'lower': wire(lower, path + '.lower'), 'upper': wire(upper, path + '.upper')}


def ends(value, path):
    fields(value, ('lower', 'upper'), path)
    lower, upper = rational(value['lower'], path + '.lower'), rational(value['upper'], path + '.upper')
    need(lower <= upper, 'INTERVAL_ORDER', path, 'Nonempty ordered interval')
    return lower, upper


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(type(k) is str and same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def square_witness(value, radicand, path):
    fields(value, ('radicand', 'bits', 'lower', 'upper'), path)
    integer(value['bits'], ROOT_BITS, ROOT_BITS, path + '.bits')
    need(rational(value['radicand'], path + '.radicand') == radicand and radicand >= 0,
         'ROOT_RADICAND', path, 'Same derived nonnegative exact radicand')
    lower, upper = rational(value['lower'], path + '.lower'), rational(value['upper'], path + '.upper')
    need(0 <= lower <= upper and
         mul(lower, Fraction(SCALE), path).denominator == 1 and
         mul(upper, Fraction(SCALE), path).denominator == 1,
         'Q96_GRID', path, 'Nonnegative Q96 endpoints')
    left, right = square(lower, path), square(upper, path)
    need((lower == upper and left == radicand) or
         (sub(upper, lower, path) == Fraction(1, SCALE) and left < radicand < right),
         'Q96_CANONICAL_SQUARE', path,
         'Exact collapse or adjacent strictly enclosing endpoints; no root construction')
    return lower, upper


def parse(raw, byte_cap):
    need(type(raw) is bytes and 0 < len(raw) <= byte_cap,
         'JSON_BYTES', '$', 'Complete bounded original UTF-8 bytes')

    def pairs(rows):
        result = {}
        for key, value in rows:
            need(type(key) is str and key not in result, 'JSON_KEYS', '$', 'No duplicate keys')
            result[key] = value
        return result

    def forbidden_number(_):
        raise Rejected('JSON_FLOAT', '$', 'Exact integer counts and rational strings only')

    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                          parse_float=forbidden_number, parse_constant=forbidden_number)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Rejected('JSON_ENCODING', '$', 'Complete unambiguous UTF-8 JSON') from exc


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('ascii')
