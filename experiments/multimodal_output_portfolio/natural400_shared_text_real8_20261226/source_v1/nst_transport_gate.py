"""Four new pure transport groups only; no interpolation/model/bank call."""
from fractions import Fraction as Q
import struct
from nst_exact_records import encode,decode,QTAG,MAX_RETURN_BITS

def run(meter):
    if any(k.startswith("shared_transport:") for k in meter.calls):
        raise ValueError("One transport gate only")
    previous=(meter.phase,meter.case);meter.phase="shared_transport"
    rows=[]
    # The requests are serialized primitive data, never unencoded large Q.
    cases=(
        ("large_exact_roundtrip",{"n":format((1<<65536)+1,"x"),"d":format(1<<65535,"x")}),
        ("signed_zero_and_tuple",{"words":("-0x0.0p+0","0x0.0p+0"),"raw_negative_zero":struct.pack("<d",-0.0),"float_zero":-0.0}),
        ("nonreduced_fraction_refused",{QTAG:("2","4")}),
        ("oversized_return_refused",{"n":"1"+"0"*((MAX_RETURN_BITS+3)//4)}))
    def operation(name,request):
        error=None;value=None;passed=False
        try:
            if name=="large_exact_roundtrip":
                q=Q(int(request["n"],16),int(request["d"],16))
                value=encode((q,-q,Q(0),q.numerator))
                restored=decode(value)
                passed=(restored==(q,-q,Q(0),q.numerator) and value[0][QTAG]==(request["n"],request["d"])
                        and type(restored) is tuple and all(type(x) is Q for x in restored[:3]) and type(restored[3]) is int)
            elif name=="signed_zero_and_tuple":
                value=encode(request);restored=decode(value)
                passed=(restored==request and restored["words"][0].startswith("-")
                        and restored["raw_negative_zero"]==bytes.fromhex("0000000000000080")
                        and struct.pack("<d",restored["float_zero"])==restored["raw_negative_zero"])
            elif name=="nonreduced_fraction_refused":
                try:decode(request)
                except ValueError as caught:error={"type":type(caught).__name__,"message":str(caught)}
                passed=error is not None
            elif name=="oversized_return_refused":
                try:encode(Q(int(request["n"],16)))
                except ValueError as caught:error={"type":type(caught).__name__,"message":str(caught)}
                passed=error is not None
            else:raise ValueError("Fixed transport case")
            return {"case":name,"request":request,"complete_return":value,
                    "expected_refusal":error,"passed":passed,
                    "solver_calls":0,"model_calls":0}
        except BaseException:
            raise
    try:
        for name,request in cases:
            meter.case=name
            row=meter.call("transport_case",operation,name,request)
            meter.keep("shared_transport_case_before_assert",row)
            rows.append(row)
            if not row["passed"]:raise ValueError("Transport gate failed: "+name)
        return {"passed":True,"groups":4,"returned_groups":tuple(rows),
                "expected_refusals":2,"solver_calls":0,"model_calls":0}
    finally:meter.phase,meter.case=previous
