"""Independent Fraction oracle; no primary/compiler import or automatic execution."""
from fractions import Fraction
def reference(words):
    if type(words) is not list or len(words)!=19 or any(type(v)is not int or not -(1<<63)<=v<(1<<63) for v in words):
        raise ValueError("nineteen signed words required")
    version,trial,count,*bits=words
    status=0
    if version!=1: status=10
    elif not 1<=trial<=64: status=11
    elif not 0<=count<=16: status=12
    elif any(v not in (0,1) for v in bits): status=13
    elif any(bits[count:]): status=14
    if status: return {"output":[status]+[0]*8,"prefixes":[],"wealth_updates":0}
    bets=[Fraction(v,4) for v in range(5)]
    components=[Fraction(1) for _ in bets]
    threshold=Fraction(20*trial*(trial+1))
    first,prefixes=17,[]
    for step,bit in enumerate(bits[:count],1):
        observation=1 if bit else -1
        components=[m*(1+lam*observation) for m,lam in zip(components,bets)]
        wealth=sum(components,Fraction(0))/5
        if first==17 and wealth>=threshold: first=step
        prefixes.append({"step":step,"wealth":str(wealth),"first_hit":first,"components":[str(v) for v in components]})
    wealth=sum(components,Fraction(0))/5
    denominator=5*4**count
    numerator=wealth*denominator
    if numerator.denominator!=1: raise ArithmeticError("nonintegral transport numerator")
    return {"output":[0,trial,count,first,numerator.numerator,denominator,int(threshold*denominator),int(first<=count),int(wealth>=threshold)],
            "prefixes":prefixes,"wealth_updates":5*count,"arithmetic":"Fraction wealth factors; independent of integer product implementation"}
