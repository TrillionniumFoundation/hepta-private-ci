"""Exact finite-decimal and mpmath binary-endpoint conversion; no numeric-library import."""
from fractions import Fraction as F
import operator
import re

BIT_CAP = 8192

class Rejected(ValueError):
    pass

def need(ok, text):
    if not ok:
        raise Rejected(text)

def tick(trace, key):
    if trace is not None:
        trace[key] = trace.get(key, 0) + 1

def check_fraction(value, trace=None):
    need(type(value) is F, "exact Fraction required")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    if trace is not None:
        trace["maximum_fraction_bits_observed"] = max(trace.get("maximum_fraction_bits_observed", 0), bits)
    need(bits <= BIT_CAP, "fraction bit cap")
    return value

def decimal_fraction(text, trace=None):
    tick(trace, "decimal_parse_attempted")
    need(type(text) is str and 1 <= len(text) <= 1024, "bounded decimal string")
    need(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text),
         "finite ASCII decimal required")
    if "e" in text.lower():
        exponent = text.lower().split("e", 1)[1]
        need(len(exponent) <= 6 and abs(int(exponent)) <= 1024, "decimal exponent cap")
    value = check_fraction(F(text), trace)
    tick(trace, "decimal_parse_completed")
    return value

def exact_decimal(value, trace=None):
    """Exact terminating decimal; no ambient Decimal context or floating rounding."""
    tick(trace, "decimal_encode_attempted")
    check_fraction(value, trace)
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2; twos += 1
        need(twos <= 128, "decimal scale cap")
    while denominator % 5 == 0:
        denominator //= 5; fives += 1
        need(fives <= 128, "decimal scale cap")
    need(denominator == 1, "nonterminating rational cannot be passed as exact decimal")
    places = max(twos, fives)
    number = abs(value.numerator) * (2 ** (places - twos)) * (5 ** (places - fives))
    digits = str(number)
    if places:
        digits = digits.rjust(places + 1, "0")
        text = (digits[:-places] + "." + digits[-places:]).rstrip("0").rstrip(".")
    else:
        text = digits
    if value < 0:
        text = "-" + text
    need(len(text) <= 256 and F(text) == value, "exact bounded decimal roundtrip")
    tick(trace, "decimal_encode_completed")
    return text

def exact_integer(value):
    need(type(value) is not bool, "boolean is not an endpoint integer")
    try:
        return operator.index(value)
    except TypeError as error:
        raise Rejected("endpoint field must support exact integer index") from error

def mpi_endpoint(endpoint, trace=None):
    """Decode (sign,mantissa,exponent,bitcount) without float or display strings."""
    tick(trace, "binary_endpoint_attempted")
    need(type(endpoint) is tuple and len(endpoint) == 4, "mpmath finite endpoint tuple")
    sign, mantissa, exponent, bitcount = (exact_integer(x) for x in endpoint)
    need(sign in (0, 1) and mantissa >= 0 and bitcount >= 0, "nonfinite or invalid endpoint")
    need(bitcount == mantissa.bit_length(), "endpoint mantissa bitcount")
    if mantissa == 0:
        need(sign == 0 and exponent == 0 and bitcount == 0, "canonical finite zero")
        value = F(0)
    else:
        need(mantissa % 2 == 1, "normalized nonzero binary mantissa")
        need(-BIT_CAP <= exponent <= BIT_CAP, "binary exponent cap")
        need(bitcount + max(exponent, 0) <= BIT_CAP and
             1 + max(-exponent, 0) <= BIT_CAP, "binary result bit cap")
        signed = -mantissa if sign else mantissa
        value = F(signed << exponent) if exponent >= 0 else F(signed, 1 << (-exponent))
    check_fraction(value, trace)
    tick(trace, "binary_endpoint_completed")
    return value

def mpi_interval(value, trace=None):
    tick(trace, "interval_decode_attempted")
    endpoints = getattr(value, "_mpi_", None)
    need(type(endpoints) is tuple and len(endpoints) == 2, "real interval _mpi_ pair")
    lower, upper = (mpi_endpoint(endpoint, trace) for endpoint in endpoints)
    need(lower <= upper, "ordered finite interval")
    tick(trace, "interval_decode_completed")
    return lower, upper

def grid_input(coordinates, trace=None):
    tick(trace, "graph_input_encode_attempted")
    need(type(coordinates) is tuple and len(coordinates) == 7, "complete seven-coordinate point")
    encoded = []
    for value in coordinates:
        check_fraction(value, trace)
        need(abs(value) <= F(1, 100000), "proved parameter box")
        denominator = value.denominator
        need(denominator & (denominator - 1) == 0 and denominator.bit_length() <= 49,
             "actual point must be on the fixed 2^-48 grid")
        encoded.append(exact_decimal(value, trace))
    tick(trace, "graph_input_encode_completed")
    return encoded

