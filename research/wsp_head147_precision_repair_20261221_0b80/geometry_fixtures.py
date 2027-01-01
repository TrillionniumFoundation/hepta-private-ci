"""Fixed byte-level cases exposing subtraction, layout, and radius errors."""
from fractions import Fraction as F
import struct
import sys


def body(changes):
    words = [0.0]*196
    for index,value in changes.items():
        words[index] = value
    return struct.pack('<196d',*words)


def row(index, coefficient):
    values = [0]*147
    values[index] = coefficient
    return values


def cases():
    zero = body({})
    small = 2.0**-60
    maxword = sys.float_info.max
    base = dict(parent=zero, reference=zero, candidate=zero, matrix=[], bounds=[],
                indices=[], multipliers=[], rho_squared='1')
    def case(name,expected,**kwargs):
        return dict(name=name,expected=expected,arguments=dict(base,**kwargs))
    return [
        case('nonrepresentable_delta_boundary',
             dict(feasible=True,radius=True,non_f64=[0],objective='0',minimum_slack='0'),
             parent=body({0:small}),reference=body({0:1.0}),candidate=body({0:1.0}),
             matrix=[row(0,-1)],bounds=[str(-F(1)+F.from_float(small))]),
        case('rounded_delta_false_pass',
             dict(feasible=False,radius=True,non_f64=[0],objective='0',minimum_slack=str(-F.from_float(small))),
             parent=body({0:small}),reference=body({0:-1.0}),candidate=body({0:-1.0}),
             matrix=[row(0,1)],bounds=[-1],rho_squared='2'),
        case('smallest_subnormal',
             dict(feasible=True,radius=True,non_f64=[],objective='0',
                  delta_norm=str(F(1,1<<2148))),
             reference=body({0:float.fromhex('0x0.0000000000001p-1022')}),
             candidate=body({0:float.fromhex('0x0.0000000000001p-1022')}),
             matrix=[row(0,1)],bounds=[0],rho_squared=str(F(1,1<<2148))),
        case('largest_finite',dict(feasible=True,radius=True,non_f64=[],objective='0'),
             reference=body({0:maxword}),candidate=body({0:maxword}),
             matrix=[row(0,1)],bounds=[0],rho_squared=str(F.from_float(maxword)**2)),
        case('protected_signed_zero',dict(error='protected Belief word changed'),
             parent=body({144:-0.0}),reference=body({144:-0.0}),candidate=zero),
        case('protected_reference_change',dict(error='protected Belief word changed'),
             reference=body({195:1.0})),
        case('nonfinite_mutable',dict(error='all 196 words must be finite'),candidate=body({0:float('inf')})),
        case('nonfinite_protected',dict(error='all 196 words must be finite'),candidate=body({195:float('nan')})),
        case('truncated_body',dict(error='exact 196 little-endian F64 words required'),candidate=zero[:-1]),
        case('true_edit_radius_violation',dict(feasible=True,radius=False,non_f64=[],objective='0'),
             reference=body({0:0.5}),candidate=body({0:0.5}),rho_squared='1/8'),
        case('bias_weight_axis',dict(feasible=True,radius=True,non_f64=[],objective='0',
                                    minimum_slack='1/8',delta_norm='5/16'),
             reference=body({192:0.25,48:0.5}),candidate=body({192:0.25,48:0.5}),
             matrix=[row(48,-1),row(49,-1)],bounds=['-3/8','-5/8']),
        case('parent_not_feasible',dict(error='parent feasibility required'),
             matrix=[row(0,1)],bounds=[1]),
    ]
