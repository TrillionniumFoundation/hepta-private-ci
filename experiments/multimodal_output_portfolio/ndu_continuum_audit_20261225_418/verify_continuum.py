"""Local consistency audit. Reference families never call a scaled old kernel."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib, importlib.util, json
from pathlib import Path
import sys, time, traceback

HERE=Path(__file__).resolve().parent
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def rational(text):
    value=Fraction(text)
    return Decimal(value.numerator)/Decimal(value.denominator)
def tanh(value):
    exponential=(2*value).exp()
    return (exponential-1)/(exponential+1)
def cubic_root(rhs,linear,cubic,precision):
    if not all(v.is_finite() for v in (rhs,linear,cubic)) or linear<1 or cubic<0:
        raise ValueError("positive implicit slope and finite coefficients required")
    endpoint=rhs/linear
    low,high=min(Decimal(0),endpoint),max(Decimal(0),endpoint)
    for _ in range(4*precision+16):
        middle=(low+high)/2
        if middle==low or middle==high: break
        if linear*middle+cubic*middle**3>=rhs: high=middle
        else: low=middle
    root=(low+high)/2
    residual=linear*root+cubic*root**3-rhs
    return root,residual
def two_point(h,p,mean,Z):
    if not h>0 or not 0<p<1:
        raise ValueError("strict positive time and interior innovation probability required")
    q=1-p
    dw_minus=-(h*p/q).sqrt()
    dw_plus=(h*q/p).sqrt()
    return mean+Z*dw_minus,mean+Z*dw_plus,dw_minus,dw_plus
def step(family,h,mean,z,r,k,a,precision):
    if family=="A_quadratic_limit": penalty=a*tanh(z)**2
    elif family=="B_bounded_tanh_limit": penalty=h*a*tanh(z/h.sqrt())**2
    elif family=="C_risk_disappears": penalty=h*a*tanh(z)**2
    else: raise ValueError("unknown predeclared reference family")
    return cubic_root(mean-penalty,1+h*r,h*k,precision)
def finite_record(record):
    return {key:str(value) if isinstance(value,Decimal) else value for key,value in record.items()}

def precision_run(protocol,precision,result):
    records,auxiliary,failures=result["local_records"],result["auxiliary_records"],result["failures"]
    with localcontext() as context:
        context.prec=precision
        y0,mu,r,k,a,fee=(rational(protocol["parameters"][key])
                          for key in ("y0","mu","r","k","a","fee_rate"))
        tolerance=Decimal(10)**(-precision+15)
        def check(condition,label):
            if not condition: failures.append(label)
        for exponent in protocol["step_exponents"]:
            h=Decimal(2)**(-exponent)
            for p_text in protocol["probabilities"]:
                p=rational(p_text);q=1-p
                for z_text in protocol["diffusive_Z"]:
                    Z=rational(z_text);expected_mean=y0+h*mu
                    minus,plus,wm,wp=two_point(h,p,expected_mean,Z)
                    mean=q*minus+p*plus
                    z=(p*q).sqrt()*(plus-minus)
                    observed_Z=(q*minus*wm+p*plus*wp)/h
                    identity_error=max(abs(mean-expected_mean),abs(q*wm+p*wp),
                        abs(q*wm**2+p*wp**2-h),abs(observed_Z-Z),abs(z/h.sqrt()-Z))
                    check(identity_error<=tolerance,"innovation identity")
                    for family in protocol["families"]:
                        value,residual=step(family,h,mean,z,r,k,a,precision)
                        if family=="A_quadratic_limit": risk=a*Z**2
                        elif family=="B_bounded_tanh_limit": risk=a*tanh(Z)**2
                        else: risk=Decimal(0)
                        f0=-r*y0-k*y0**3-risk
                        d=mu+f0
                        c1=-(r+3*k*y0**2)*d
                        if family=="A_quadratic_limit": c1+=2*a*Z**4/3
                        elif family=="C_risk_disappears": c1-=a*Z**2
                        g=(value-mean)/h
                        first_error=abs(g-f0)
                        coefficient_error=abs((g-f0)/h-c1)
                        check(abs(residual)<=tolerance,"implicit residual")
                        check(first_error<=h,"first-order consistency bound")
                        check(coefficient_error<=h,"second-order expansion bound")
                        records.append({"family":family,"exponent":exponent,"p":p_text,"Z":z_text,
                            "h":h,"mean":mean,"z":z,"value":value,"g":g,"limit":f0,
                            "first_error":first_error,"c1":c1,"coefficient_error":coefficient_error,
                            "innovation_identity_error":identity_error,"root_residual":residual})
        extra_checks(protocol,precision,auxiliary,check)
    return {"precision":precision,"local_records":records,"auxiliary_records":auxiliary,
            "failures":sorted(set(failures))}

def extra_checks(protocol,precision,records,check):
    y0,mu,r,k,a,fee=(rational(protocol["parameters"][key])
                      for key in ("y0","mu","r","k","a","fee_rate"))
    tolerance=Decimal(10)**(-precision+15)
    fixed,residual=cubic_root(y0,1+r,k,precision)
    negative,_=cubic_root(-y0,1+r,k,precision)
    check(y0-fixed>rational("1/100"),"fixed constant gap is nonzero")
    check(abs(fixed+negative)<=tolerance,"fixed constant odd symmetry")
    for exponent in protocol["step_exponents"]:
        h=Decimal(2)**(-exponent)
        records.append({"kind":"fixed_constant","exponent":exponent,"value":fixed,
                        "gap":y0-fixed,"generator":(fixed-y0)/h})
        Z=rational("3/10");mean=y0+h*mu;z=h.sqrt()*Z
        outside_root,_=step("A_quadratic_limit",h,mean,z,r,k,a,precision)
        inside_root,_=step("A_quadratic_limit",h,mean-h*fee,z,r,k,a,precision)
        gap=inside_root-(outside_root-h*fee)
        expected=fee*(r+3*k*y0**2)
        check(gap>=0,"inside versus outside fee sign")
        check(abs(gap/h**2-expected)<=h,"fee second-order coefficient")
        records.append({"kind":"scaled_fee","exponent":exponent,"inside_minus_outside":gap,
                        "scaled_gap":gap/h**2,"limit":expected})
        p=h;q=1-p
        _,_,wm,wp=two_point(h,p,Decimal(0),Decimal(1))
        fourth=(q*wm**4+p*wp**4)/h
        formula=q**2+h**3/q
        check(abs(fourth-formula)<=tolerance,"rare innovation fourth-moment identity")
        check(abs(fourth-1)<=3*h and wp>rational("9/10"),"rare jump does not vanish")
        records.append({"kind":"rare_probability","exponent":exponent,"p":p,
                        "minus_increment":wm,"plus_increment":wp,"fourth_over_h":fourth})
        for p_text in protocol["probabilities"]:
            p=rational(p_text);q=1-p
            _,_,wm,wp=two_point(h,p,Decimal(0),Decimal(1))
            fourth=(q*wm**4+p*wp**4)/h
            formula=h*(q**2/p+p**2/q)
            check(abs(fourth-formula)<=tolerance,"fixed-probability fourth-moment identity")
            records.append({"kind":"fixed_probability","exponent":exponent,"p":p_text,
                            "fourth_over_h":fourth,"maximum_increment":max(abs(wm),abs(wp))})
    value=y0
    for count in range(1,max(protocol["fixed_iteration_counts"])+1):
        value,residual=cubic_root(value,1+r,k,precision)
        if count in protocol["fixed_iteration_counts"]:
            bound=y0/(1+r)**count
            check(0<value<bound,"fixed-parameter repeated contraction")
            records.append({"kind":"fixed_iterations","count":count,"value":value,"upper_bound":bound})
    epsilon=Fraction(protocol["stop_floor"])
    for exponent in protocol["stop_and_fee_step_exponents"]:
        count=2**exponent
        survival=(1-epsilon)**count
        check(survival<1/(1+count*epsilon),"exact geometric survival inequality")
        fixed_total=count*Fraction(protocol["fixed_fee"])
        scaled_total=count*Fraction(1,count)*Fraction(protocol["parameters"]["fee_rate"])
        check(scaled_total==Fraction(protocol["parameters"]["fee_rate"]),"exact scaled total fee")
        records.append({"kind":"stop_and_fee","exponent":exponent,"steps":count,
            "survival":Decimal(survival.numerator)/Decimal(survival.denominator),
            "expected_time_upper_bound":rational(str(Fraction(1,count)/epsilon)),
            "fixed_total_fee":rational(str(fixed_total)),"scaled_total_fee":rational(str(scaled_total))})

def frozen_identity():
    manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    for name,item in manifest["execution_files"].items():
        if digest(HERE/name)!=item["sha256"]: raise RuntimeError("audit source changed: "+name)
    for name,item in manifest["reference_files"].items():
        if digest(HERE/name)!=item["sha256"]: raise RuntimeError("original reference changed: "+name)
    return digest(HERE/"SOURCE_MANIFEST.json")

def original_checks(protocol):
    path=HERE/"original_weighted_implicit_feedback.py"
    if digest(path)!=protocol["original_weighted_source_sha256"]: raise RuntimeError("wrong original source")
    spec=importlib.util.spec_from_file_location("continuum_frozen_original_weighted",path)
    original=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=original
    spec.loader.exec_module(original)
    coefficients=original.Coefficients(.1,.04,.2)
    old=original.implicit_bernoulli((.4,.4),.5,coefficients,original.ContinuationBox(-.35,1.))
    with localcontext() as context:
        context.prec=140
        D=Decimal.from_float
        value,_=cubic_root(D(.4),1+D(.1),D(.04),140)
        error=abs(value-D(old.value))
        if error>Decimal(str(protocol["original_h1_comparison_tolerance"])):
            raise AssertionError("frozen h1 comparison")
        nonconstant=[]
        for p_text in protocol["probabilities"]:
            p=rational(p_text);q=1-p
            minus,plus=D(.2),D(.8)
            mean=q*minus+p*plus
            z=(p*q).sqrt()*(plus-minus)
            actual=original.implicit_bernoulli((.2,.8),Fraction(p_text),coefficients,
                original.ContinuationBox(-.35,1.)).value
            values=[step(family,Decimal(1),mean,z,D(.1),D(.04),D(.2),140)[0]
                    for family in protocol["families"]]
            difference=max(abs(v-D(actual)) for v in values)
            if len(set(values))!=1 or difference>Decimal(str(protocol["original_h1_comparison_tolerance"])):
                raise AssertionError("nonconstant h1 family correspondence")
            nonconstant.append({"p":p_text,"original_f64":actual,
                "all_three_real_reference_values":str(values[0]),"absolute_difference":str(difference)})
    rejected=False
    try: original.Coefficients(.1/16,.04/16,.2)
    except ValueError: rejected=True
    if not rejected: raise AssertionError("old fixed parameter domain was relaxed")
    endpoint_rejections=0
    for h,p in ((0,.5),(-.1,.5),(.1,0),(.1,1)):
        try: two_point(Decimal(str(h)),Decimal(str(p)),Decimal(0),Decimal(1))
        except ValueError: endpoint_rejections+=1
    if endpoint_rejections!=4: raise AssertionError("invalid diffusion innovation admitted")
    return {"profile":original.PROFILE,"original_source_sha256":digest(path),
            "constant_child_f64_value":old.value,"high_precision_value":str(value),
            "absolute_difference":str(error),"scaled_old_parameters_rejected":True,
            "invalid_diffusion_inputs_rejected":endpoint_rejections,"nonconstant_h1_cases":nonconstant}

def compare_precisions(left,right,protocol):
    maximum=Decimal(0)
    with localcontext() as context:
        context.prec=160
        for group in ("local_records","auxiliary_records"):
            if len(left[group])!=len(right[group]): raise AssertionError("different reference counts")
            for first,second in zip(left[group],right[group]):
                if first.keys()!=second.keys(): raise AssertionError("different reference fields")
                for key,value in first.items():
                    if isinstance(value,Decimal):
                        maximum=max(maximum,abs(value-second[key]))
                    elif value!=second[key]: raise AssertionError("different predeclared configuration")
    if maximum>Decimal(protocol["cross_precision_absolute_tolerance"]):
        raise AssertionError("reference precision disagreement")
    return maximum

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    options=parser.parse_args()
    options.output.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((HERE/"PROTOCOL.json").read_bytes())
    report={"passed":False,"execution_identity":protocol["execution_identity"],
            "failures":[],"new_scientific_execution":True,
            "old_physics_or_natural_media_executed":False,
            "global_convergence_proved":False,"outward_rounded_machine_coverage":False}
    runs={}
    started=time.monotonic()
    try:
        report["source_before"]=frozen_identity()
        report["original_contract_checks"]=original_checks(protocol)
        for precision in protocol["decimal_precisions"]:
            runs[precision]={"precision":precision,"local_records":[],"auxiliary_records":[],"failures":[]}
            runs[precision]=precision_run(protocol,precision,runs[precision])
            if len(runs[precision]["local_records"])!=protocol["expected_local_configurations_per_precision"]:
                raise AssertionError("missing reference configurations")
            report["failures"].extend(str(precision)+": "+f for f in runs[precision]["failures"])
        left,right=(runs[p] for p in protocol["decimal_precisions"])
        report["maximum_cross_precision_absolute_difference"]=str(compare_precisions(left,right,protocol))
        precise=right["local_records"]
        report["local_configurations_per_precision"]=len(precise)
        report["auxiliary_records_per_precision"]=len(right["auxiliary_records"])
        with localcontext() as context:
            context.prec=160
            report["maximum_generator_error_divided_by_h"]=str(max(row["first_error"]/row["h"] for row in precise))
            report["maximum_coefficient_error_divided_by_h"]=str(max(row["coefficient_error"]/row["h"] for row in precise))
        report["finest_half_probability_examples"]=[finite_record(row) for row in precise
            if row["exponent"]==max(protocol["step_exponents"]) and row["p"]=="1/2"]
        report["source_after"]=frozen_identity()
        if report["source_before"]!=report["source_after"]: raise AssertionError("source identity changed")
        report["passed"]=not report["failures"]
    except Exception as error:
        report["failures"].append(type(error).__name__+": "+str(error))
        report["traceback"]=traceback.format_exc()
    finally:
        report["wall_seconds"]=time.monotonic()-started
        for precision,result in runs.items():
            (options.output/f"PRECISION_{precision}.json").write_text(
                json.dumps(result,indent=2,default=str)+"\n")
        (options.output/"QUALIFICATION.json").write_text(json.dumps(report,indent=2)+"\n")
        manifest={p.name:{"bytes":p.stat().st_size,"sha256":digest(p)}
                  for p in sorted(options.output.iterdir()) if p.is_file()}
        (options.output/"RESULT_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps({key:report[key] for key in ("passed","failures","wall_seconds")},indent=2))
    if not report["passed"]: raise SystemExit(1)

if __name__=="__main__":main()



