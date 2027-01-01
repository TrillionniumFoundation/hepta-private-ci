"""Frozen finite checks; definitions only. No actual-premise or adoption authority."""
import hashlib
import json
CASE_IDS=("B01","B02","B03","B04","W01","W02","W03","W04",
          "U01","U02","U03","U04","U05","U06","U07",
          "G01","G02","G03","G04","G05","A01","A02","A03","A04")
FUNCTION_COUNTS={"bellman_policy_loss":4,"ratio":2,"evaluate_bounds":17,"apriori_regret_bound":2}
PLANNED={"cases":24,"calls":25,"returns":19,"value_errors":6,
         "explicit_assertions":97,"relations":1,"authority_checks":61,"records":100}
CONSERVATIVE_INTERNAL_MAGNITUDE_BITS=64

def need(condition,message):
    if not condition:
        raise ValueError(message)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),
                      ensure_ascii=True,allow_nan=False).encode("ascii")

def same(a,b):
    return canonical(a)==canonical(b)  # distinguishes bool from int

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def shape(value):
    s={"nodes":0,"rationals":0,"max_depth":0,"max_hex_digits":0}
    def visit(x,depth):
        s["nodes"]+=1
        s["max_depth"]=max(s["max_depth"],depth)
        need(s["nodes"]<=4096 and depth<=16,"FIXTURE_TOTAL_SHAPE_CAP")
        if type(x) is dict:
            need(len(x)<=32 and all(type(k) is str for k in x),"FIXTURE_OBJECT_CAP")
            if set(x)=={"n_hex","d_hex"}:
                s["rationals"]+=1
                for k in ("n_hex","d_hex"):
                    t=x[k]
                    need(type(t) is str and len(t)<=5,"FIXTURE_SMALL_HEX")
                    u=t[1:] if t.startswith("-") else t
                    need(u.startswith("0x"),"FIXTURE_HEX_PREFIX")
                    s["max_hex_digits"]=max(s["max_hex_digits"],len(u)-2)
                    need(abs(int(t,16)).bit_length()<=8,"FIXTURE_INPUT_BIT_CAP")
            for y in x.values(): visit(y,depth+1)
        elif type(x) is list:
            need(len(x)<=32,"FIXTURE_LIST_CAP")
            for y in x: visit(y,depth+1)
        else:
            need(x is None or type(x) in (str,bool,int),"FIXTURE_JSON_TYPES")
            if type(x) is str: need(len(x)<=512,"FIXTURE_STRING_CAP")
            if type(x) is int: need(abs(x)<=4096,"FIXTURE_INTEGER_CAP")
    visit(value,0)
    return s

def lookup(value,path):
    need(type(path) is list and len(path)<=8,"ASSERTION_PATH_CAP")
    out=value
    for p in path:
        if type(p) is str:
            need(type(out) is dict and p in out,"ASSERTION_OBJECT_PATH")
        elif type(p) is int:
            need(type(out) is list and 0<=p<len(out),"ASSERTION_LIST_PATH")
        else: raise ValueError("ASSERTION_PATH_TYPE")
        out=out[p]
    return out

def validate_inputs(fixtures,expected):
    need(type(fixtures) is dict and set(fixtures)=={"schema","cases"},"FIXTURE_FIELDS")
    need(fixtures["schema"]=="hepta.ndu-planner-finite-fixtures.v1","FIXTURE_SCHEMA")
    need(type(expected) is dict and set(expected)=={"schema","status","cases"},"EXPECTED_FIELDS")
    need(expected["schema"]=="hepta.ndu-planner-finite-expected.v1" and
         expected["status"]=="PREDECLARED_NOT_MEASURED","EXPECTED_SCHEMA")
    fs,es=fixtures["cases"],expected["cases"]
    need(type(fs) is list and type(es) is list and len(fs)==len(es)==24,"CASE_COUNT")
    need(tuple(x["id"] for x in fs)==tuple(x["id"] for x in es)==CASE_IDS,"CASE_ORDER")
    observed=shape(fixtures)
    need(observed=={"nodes":2580,"rationals":487,"max_depth":10,"max_hex_digits":2},
         "FROZEN_INPUT_SHAPE")
    fc={k:0 for k in FUNCTION_COUNTS}
    nc=nr=ne=na=nx=0
    for case,ex in zip(fs,es):
        need(set(case)=={"id","note","calls"} and set(ex)=={"id","calls","relations"},
             "CASE_FIELDS")
        need(type(case["calls"]) is list and len(case["calls"])==
             (2 if case["id"]=="G01" else 1),"CALLS_PER_CASE")
        need(type(ex["calls"]) is list and len(ex["calls"])==len(case["calls"]),
             "EXPECTED_CALLS")
        for index,(call,wanted) in enumerate(zip(case["calls"],ex["calls"]),1):
            cid=case["id"]+"."+str(index)
            need(set(call)=={"call_id","function","input"} and
                 call["call_id"]==wanted["call_id"]==cid,"CALL_IDENTITY")
            fn,inp=call["function"],call["input"]
            need(fn in fc,"FIXED_FUNCTION_SET")
            fc[fn]+=1; nc+=1
            if fn=="evaluate_bounds":
                need(type(inp) is dict and 1<=len(inp["cells"])<=2 and
                     len(inp["candidates"])==2,"NESTED_CELL_CANDIDATE_CAP")
                need(sum(len(c["bellman_residuals"]) for c in inp["cells"])<=4,
                     "TOTAL_RESIDUAL_CAP")
                for c in inp["cells"]:
                    need(len(c["bellman_residuals"])<=4,"PER_CELL_RESIDUAL_CAP")
            elif fn=="bellman_policy_loss":
                need(type(inp) is dict and all(type(inp[k]) is list and len(inp[k])<=4
                     for k in ("residuals","Q_errors","argmax_losses")),"BELLMAN_INPUT_CAP")
            elif fn=="apriori_regret_bound":
                need(type(inp) is dict and all(type(inp[k]) is list and len(inp[k])==2
                     for k in ("grid_errors","inner_errors","implementation_errors",
                               "evaluation_errors")),"APRIORI_INPUT_CAP")
            if wanted["outcome"]=="RETURN":
                need(set(wanted)=={"call_id","outcome","assertions"} and
                     type(wanted["assertions"]) is list and len(wanted["assertions"])<=12,
                     "EXPECTED_RETURN_FIELDS")
                nr+=1; na+=len(wanted["assertions"])
                for a in wanted["assertions"]:
                    need(type(a) is dict and set(a)=={"path","equals"},"ASSERTION_FIELDS")
            else:
                need(wanted["outcome"]=="VALUE_ERROR" and
                     set(wanted)=={"call_id","outcome","message"} and
                     type(wanted["message"]) is str,"EXPECTED_ERROR_FIELDS")
                ne+=1
        need(type(ex["relations"]) is list and len(ex["relations"])<=1,"RELATION_CAP")
        for rel in ex["relations"]:
            need(set(rel)=={"kind","left","right"} and rel["kind"]=="EQUAL","RELATION_FIELDS")
            for side in ("left","right"):
                need(set(rel[side])=={"call_id","path"},"RELATION_SIDE_FIELDS")
        nx+=len(ex["relations"])
    need(fc==FUNCTION_COUNTS and (nc,nr,ne,na,nx)==(25,19,6,97,1),
         "PREDECLARED_COUNT_MISMATCH")
    return {"input_shape":observed,"function_calls":fc,
            "expected_returns":nr,"expected_value_errors":ne,
            "explicit_assertions":na,"relations":nx}

def fresh_counts():
    return {"case_boundaries_started":0,"cases_passed_durable":0,
            "api_call_boundaries_started":0,"api_returns":0,"api_value_errors":0,
            "api_unexpected_exceptions":0,"return_records_durable":0,
            "rejection_records_durable":0,"explicit_assertions_started":0,
            "explicit_assertions_completed":0,"relations_started":0,
            "relations_completed":0,"authority_checks_started":0,
            "authority_checks_completed":0,"records_durable":0,
            "function_boundaries_started":{k:0 for k in FUNCTION_COUNTS},
            "max_returned_rational_component_bits":0}

def returned_bits(value):
    peak=0
    def visit(x):
        nonlocal peak
        if type(x) is dict:
            if set(x)=={"n_hex","d_hex"}:
                for k in ("n_hex","d_hex"):
                    need(type(x[k]) is str and len(x[k])<=19,"RETURN_HEX_LENGTH")
                    v=int(x[k],16)
                    peak=max(peak,abs(v).bit_length())
                    need(abs(v).bit_length()<=64,"RETURN_RATIONAL_BIT_CAP")
            for y in x.values(): visit(y)
        elif type(x) is list:
            for y in x: visit(y)
        else:
            need(x is None or type(x) in (str,bool,int),"RETURN_JSON_TYPE")
    visit(value)
    return peak

def run_fixed(module,fixtures,expected,emit,counts,deadline):
    dispatch={"bellman_policy_loss":module.bellman_policy_loss,"ratio":module.ratio,
              "evaluate_bounds":module.evaluate_bounds,"apriori_regret_bound":module.apriori_regret_bound}
    def event(kind,**fields):
        emit({"kind":kind,**fields})
        counts["records_durable"]+=1
    event("SUITE_STARTED",planned=PLANNED,scope="FINITE_CONDITIONAL_COMPONENT_ONLY")
    outputs={}
    for case,ex in zip(fixtures["cases"],expected["cases"]):
        deadline()
        counts["case_boundaries_started"]+=1
        event("CASE_STARTED",case_id=case["id"])
        for call,wanted in zip(case["calls"],ex["calls"]):
            deadline()
            cid,fn,inp=call["call_id"],call["function"],call["input"]
            before=digest(inp)
            event("CALL_STARTED",case_id=case["id"],call_id=cid,function=fn,input_sha256=before)
            counts["api_call_boundaries_started"]+=1
            counts["function_boundaries_started"][fn]+=1
            try:
                result=dispatch[fn](inp)
            except ValueError as error:
                counts["api_value_errors"]+=1
                event("CALL_VALUE_ERROR",case_id=case["id"],call_id=cid,
                      exception_type="ValueError",message=str(error))
                counts["rejection_records_durable"]+=1
                need(wanted["outcome"]=="VALUE_ERROR" and
                     str(error)==wanted["message"],"UNEXPECTED_VALUE_ERROR_"+cid)
                need(digest(inp)==before,"INPUT_MUTATED_"+cid)
                continue
            except BaseException as error:
                counts["api_unexpected_exceptions"]+=1
                event("CALL_UNEXPECTED_EXCEPTION",case_id=case["id"],call_id=cid,
                      exception_type=type(error).__name__,message=str(error)[:2048])
                raise
            counts["api_returns"]+=1
            peak=returned_bits(result)
            counts["max_returned_rational_component_bits"]=max(
                counts["max_returned_rational_component_bits"],peak)
            event("CALL_RETURNED",case_id=case["id"],call_id=cid,result=result,
                  returned_rational_component_bit_peak=peak)
            counts["return_records_durable"]+=1
            need(wanted["outcome"]=="RETURN","UNEXPECTED_RETURN_"+cid)
            need(digest(inp)==before,"INPUT_MUTATED_"+cid)
            outputs[cid]=result
            for a in wanted["assertions"]:
                counts["explicit_assertions_started"]+=1
                need(same(lookup(result,a["path"]),a["equals"]),"EXPECTED_FIELD_"+cid)
                counts["explicit_assertions_completed"]+=1
            false_fields=["production_adoption_admitted"]
            if fn=="evaluate_bounds":
                false_fields+=["scientific_execution_admitted","real_payoff_error_issued",
                               "AlwaysRestore_changed"]
            for field in false_fields:
                counts["authority_checks_started"]+=1
                need(type(result) is dict and result.get(field) is False,
                     "AUTHORITY_FLAG_"+cid+"_"+field)
                counts["authority_checks_completed"]+=1
        for rel in ex["relations"]:
            counts["relations_started"]+=1
            left,right=rel["left"],rel["right"]
            need(same(lookup(outputs[left["call_id"]],left["path"]),
                      lookup(outputs[right["call_id"]],right["path"])),"RELATION_"+case["id"])
            counts["relations_completed"]+=1
        event("CASE_PASSED",case_id=case["id"],call_ids=[x["call_id"] for x in case["calls"]])
        counts["cases_passed_durable"]+=1
    need((counts["cases_passed_durable"],counts["api_call_boundaries_started"],
          counts["api_returns"],counts["api_value_errors"],
          counts["explicit_assertions_completed"],counts["relations_completed"],
          counts["authority_checks_completed"])==(24,25,19,6,97,1,61),"SUCCESS_COUNTS")
    need(counts["function_boundaries_started"]==FUNCTION_COUNTS,"SUCCESS_FUNCTION_COUNTS")
    event("SUITE_COMPLETED",cases_passed=24,api_calls=25,returns=19,expected_value_errors=6)
    need(counts["records_durable"]==100,"SUCCESS_RECORD_COUNT")
    return {"finite_cases_passed":24,"finite_cases_failed":0,
            "predeclared_expected_outcomes_matched":True,"counts":counts,
            "internal_bit_bound":{"kind":"CONSERVATIVE_ANALYTIC_ONLY",
                 "magnitude_bits":64,"observed_internal_peak":None},
            "actual_payoff_or_statistical_premises_established":False,
            "production_adoption_admitted":False,"native_execution_admitted":False}
