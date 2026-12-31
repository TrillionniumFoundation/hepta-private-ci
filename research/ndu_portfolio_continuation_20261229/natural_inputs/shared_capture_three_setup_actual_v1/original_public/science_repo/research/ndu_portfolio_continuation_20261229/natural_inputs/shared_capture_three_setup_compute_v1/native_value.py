"""Real decoded native intervals, with this profile's actual setup price."""
from fractions import Fraction
from shared_capture_conditional_selector_v1.conditional_values import (
    GroupValue,fraction,outward,bits)
from .three_contract import SCALE,FIXED_SETUP_TICKS,Unsupported

def choose(plans,result):
    if type(result) is not GroupValue:raise Unsupported("original nominal parsed GroupValue")
    values=dict(result.plan_intervals)
    if len(values)!=len(plans) or set(values)!={p["key"] for p in plans}:
        raise Unsupported("every retained plan has one actual root-action interval")
    selected=max(plans,key=lambda p:values[p["key"]][0])
    lo,hi=values[selected["key"]]
    gap=max(Fraction(0),max(fraction(v[1]) for v in values.values())-fraction(lo))+Fraction(1,SCALE)
    if gap>fraction(1e-8):raise Unsupported("unchanged precision and one-sided terminal quantization")
    generation=(fraction(lo),fraction(hi)+Fraction(1,SCALE))
    fee=Fraction(FIXED_SETUP_TICKS+result.native_work,SCALE)
    return dict(selected_plan=selected,catalog_generation_intervals_f64_bits={
            k:[bits(pair[0]),bits(pair[1])] for k,pair in values.items()},
        selected_generation_interval_f64_bits=[bits(outward(generation[0],False)),bits(outward(generation[1],True))],
        estimated_full_catalog_regret_upper_f64_bits=bits(outward(gap,True)),
        pre_declared_setup_h_argument_interval_f64_bits=[
            bits(outward(generation[0]-fee,False)),bits(outward(generation[1]-fee,True))],
        native_evidence=[dict(input_sha256=result.input_sha256,output_sha256=result.output_sha256,
                             work=result.native_work)])
