"""Input capture preserves nominal types, including the fixed invalid inputs."""

from dataclasses import fields
from fractions import Fraction

from approximate_inner_gap_v1 import CallerScope, GapInput, GapResult, VertexRecord


def typed_input(value):
    nodes = 0

    def encode(item, depth=0):
        nonlocal nodes
        nodes += 1
        if nodes > 256 or depth > 8:
            raise ValueError("INPUT_CAPTURE_SHAPE")
        if type(item) is Fraction:
            if max(abs(item.numerator).bit_length(), item.denominator.bit_length()) > 1024:
                raise ValueError("INPUT_CAPTURE_BITS")
            return {"type": "Fraction", "n_hex": format(item.numerator, "x"),
                    "d_hex": format(item.denominator, "x")}
        if type(item) in (CallerScope, GapInput):
            return {"type": type(item).__name__,
                    "fields": {field.name: encode(getattr(item, field.name), depth + 1)
                               for field in fields(item)}}
        if type(item) is tuple:
            if len(item) > 5:
                raise ValueError("INPUT_CAPTURE_SHAPE")
            return {"type": "tuple", "items": [encode(x, depth + 1) for x in item]}
        if type(item) is str and len(item) <= 64 and item.isascii():
            return {"type": "str", "value": item}
        if type(item) is int and abs(item).bit_length() <= 64:
            return {"type": "int", "value": str(item)}
        if type(item) is bool:
            return {"type": "bool", "value": item}
        raise ValueError("INPUT_CAPTURE_TYPE")
    return encode(value)


def returned_record(value):
    count = 0
    def encode(item, depth=0):
        nonlocal count
        count += 1
        if count > 1024 or depth > 10:
            raise ValueError("RETURN_CAPTURE_SHAPE")
        if type(item) is Fraction:
            if max(abs(item.numerator).bit_length(), item.denominator.bit_length()) > 8192:
                raise ValueError("RETURN_CAPTURE_BITS")
            return {"n_hex": format(item.numerator, "x"), "d_hex": format(item.denominator, "x")}
        if type(item) in (CallerScope, GapInput, GapResult, VertexRecord):
            return {field.name: encode(getattr(item, field.name), depth + 1) for field in fields(item)}
        if type(item) is tuple:
            if len(item) > 4:
                raise ValueError("RETURN_CAPTURE_SHAPE")
            return [encode(x, depth + 1) for x in item]
        if item is None or type(item) in (int, str):
            return item
        raise ValueError("RETURN_CAPTURE_TYPE")
    return encode(value)
