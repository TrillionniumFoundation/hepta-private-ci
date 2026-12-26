"""Fixed 47 arithmetic qualifications; reads no retained law or model input."""
from fractions import Fraction as F
from dyadic_intervals import Engine, Interval as I, SCALE, ceildiv, decimal_out, fraction_record

EXP_POINTS = [F(0), F(1,8), F(-1,8), F(1,2), F(-1,2), F(1), F(-1),
              F(4), F(-4), F(16), F(-16), F(1,1<<40), F(-1,1<<40),
              4*F.from_float(0.5069809708285984), -4*F.from_float(0.5069809708285984)]
LOG_POINTS = [F(1,65536), F(1,4), F(1,2), F(1), F(3,2), F(2), F(16),
              F(65536), F(65535,65536), F(17,16)]

def exp_reference(x):
    """Exact-rational whole-argument Taylor128; no dyadic range reduction."""
    y = abs(x)
    term = total = F(1)
    for n in range(1,129):
        term = term*y/n
        total += term
    remainder = term*y/129/(1-y/130)
    lo, hi = total, total+remainder
    return (lo,hi) if x >= 0 else (1/hi,1/lo)

def atanh_reference(z):
    power, total = z, F(0)
    for j in range(256):
        total += 2*power/(2*j+1)
        power *= z*z
    tail = 2*power/(513*(1-z*z))
    return total,total+tail

def log_reference(x):
    t,k = x,0
    while t < 1:
        t *= 2
        k -= 1
    while t >= 2:
        t /= 2
        k += 1
    lo,hi = atanh_reference((t-1)/(t+1))
    if k:
        a,b = atanh_reference(F(1,3))
        lo,hi = lo+min(k*a,k*b),hi+max(k*a,k*b)
    return lo,hi

def qualify(rec):
    engine = Engine(rec.event)
    cases = []
    def case(name, callback):
        rec.event("case_intent", {"name": name})
        outcome = callback()
        rec.event("case_return", {"name": name, **outcome})
        cases.append({"name": name, **outcome})
        if outcome.get("passed") is not True:
            raise AssertionError("fixed qualification case: "+name)
    def interval_case(kind,x):
        if kind == "exp":
            value = rec.invoke(kind,fraction_record(x),lambda:engine.exp(x),engine.counts)
            a,b = exp_reference(x)
        else:
            argument = I.rational(x)
            if argument.lo != argument.hi:
                raise AssertionError("qualification log point must be an exact dyadic")
            value = rec.invoke(kind,argument.record(),lambda:engine.log(argument),engine.counts)
            a,b = log_reference(x)
        return {"input":fraction_record(x),"actual":value.record(),
                "reference_lower":fraction_record(a),"reference_upper":fraction_record(b),
                "passed":value.contains_fraction(a) and value.contains_fraction(b)}
    for index,x in enumerate(EXP_POINTS):
        case("exp_"+str(index),lambda x=x:interval_case("exp",x))
    for index,x in enumerate(LOG_POINTS):
        case("log_"+str(index),lambda x=x:interval_case("log",x))
    arithmetic = [
        ("signed_add",lambda:I.rational(F(-2,3))+I.rational(F(1,7)),F(-11,21)),
        ("signed_product",lambda:I.rational(F(-2,3))*I.rational(F(5,7)),F(-10,21)),
        ("positive_division",lambda:I.rational(F(2,3))/I.rational(F(7,5)),F(10,21)),
        ("positive_reciprocal",lambda:I.rational(F(3,7)).reciprocal_positive(),F(7,3)),
        ("negative_integer",lambda:I.rational(F(2,7)).times_integer(-3),F(-6,7)),
        ("integer_division",lambda:I.rational(F(7,3)).divided_integer(5),F(7,15)),
        ("pointwise_minimum",lambda:I.rational(F(2,3)).minimum(I.rational(F(5,7))),F(2,3)),
        ("interval_cancellation",lambda:I.rational(F(2,7))-I.rational(F(2,7)),F(0))]
    def arithmetic_case(callback,exact):
        value = callback()
        return {"actual":value.record(),"exact":fraction_record(exact),
                "passed":value.contains_fraction(exact)}
    for name,callback,exact in arithmetic:
        case(name,lambda callback=callback,exact=exact:arithmetic_case(callback,exact))
    def display_case():
        lower,upper = decimal_out(-1,False),decimal_out(-1,True)
        return {"lower":lower,"upper":upper,
                "passed":F(lower)<=F(-1,SCALE)<=F(upper)}
    case("outward_negative_display",display_case)
    case("negative_ceiling",lambda:{"actual":ceildiv(-10,3),"expected":-3,
                                    "passed":ceildiv(-10,3)==-3})
    refusals = [
        ("exp_float",lambda:engine.exp(1.0)),
        ("exp_outside",lambda:engine.exp(F(17))),
        ("exp_oversize_fraction",lambda:engine.exp(F(1<<4097))),
        ("log_zero",lambda:engine.log(I(0,0))),
        ("log_negative",lambda:engine.log(I(-SCALE,-SCALE))),
        ("log_below_domain",lambda:engine.log(I.rational(F(1,1<<17)))),
        ("log_above_domain",lambda:engine.log(I.rational(F(1<<17)))),
        ("zero_reciprocal",lambda:I(0,SCALE).reciprocal_positive()),
        ("reversed_interval",lambda:I(1,0)),
        ("zero_display_places",lambda:decimal_out(SCALE,False,0)),
        ("float_display_places",lambda:decimal_out(SCALE,False,1.0)),
        ("integer_display_direction",lambda:decimal_out(SCALE,0))]
    def refused(name,callback):
        rec.event("refusal_invocation_intent",{"name":name,"engine_counts":dict(engine.counts)})
        try:
            result = callback()
        except (TypeError,ValueError) as error:
            answer = {"passed":True,"type":type(error).__name__,"message":str(error),
                      "engine_counts":dict(engine.counts)}
            rec.event("refusal_return",{"name":name,**answer})
            return answer
        rec.event("unexpected_refusal_return",{"name":name,"repr":repr(result)})
        return {"passed":False,"unexpected_return":repr(result)}
    for name,callback in refusals:
        case(name,lambda name=name,callback=callback:refused(name,callback))
    result = {"schema":"hepta.robust-margin.qualification.v1","passed":len(cases)==47,
        "cases":cases,"case_counts":{"exp":15,"log":10,"arithmetic":10,"refusal":12},
        "engine_counts":dict(engine.counts),"journal_calls":dict(rec.calls),
        "private_input_reads":0,"model_calls":0,"old_517_reads":0,
        "scope":"finite fixed qualifications; mathematical proof is separately reviewed"}
    rec.event("qualification_complete",{"passed":result["passed"],"cases":len(cases),
                                      "engine_counts":dict(engine.counts)})
    return result
