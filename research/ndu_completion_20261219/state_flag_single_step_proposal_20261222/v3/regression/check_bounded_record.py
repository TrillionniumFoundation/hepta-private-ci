"""Six bounded codec regressions, including the actual saved 512-row failure objects."""
import ast
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

PLAN = {"cases": 6, "checks": 43, "model_calls": 0, "npz_decodes": 0,
        "saved_aggregate_fields": ["error", "transferred"],
        "max_integer_bits": 2097152, "max_record_bytes": 1398104,
        "timeout_seconds": 120, "memory_max_bytes": 536870912}
ROOT = Path("/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v3")
OUT = ROOT / "record_regression_v1"
OLD = Path("/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v2/frozen_v2/source/interval_math.py")
FAILED = Path("/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v2/saved_fraction_shape_v1/FAILED_FRACTIONS.json")
OLD_SHA = "26a4adda24da6f0bc037e0afd17f9409e831d48192e840a6d6da27cb82f1efce"
FAILED_SHA = "81e8727acb90989e198f13e17d0d1cdf14ee59b750aac57d59b0f8061167d965"

def identity_bytes(data):
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())

def read(path):
    data=path.read_bytes()
    return identity_bytes(data),data

def save(path,value):
    data=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    return identity_bytes(data)

def rejects(action):
    try:action()
    except ValueError:return True
    return False

def independent_read(text):
    """Independent left-to-right base-10 accumulation, in at most 512-digit blocks."""
    def integer(s):
        negative=s.startswith("-");s=s[1:] if negative else s
        first=len(s)%512 or 512
        value=int(s[:first])
        for i in range(first,len(s),512):
            part=s[i:i+512];value=value*(10**len(part))+int(part)
        return -value if negative else value
    n,d=text.split("/")
    return F(integer(n),integer(d))

def main():
    assert sys.flags.isolated and sys.flags.no_site and not sys.flags.optimize and __debug__
    assert sys.get_int_max_str_digits()==4300
    began,cpu=time.perf_counter_ns(),time.process_time_ns()
    supplied=json.load(sys.stdin)
    OUT.mkdir(parents=True,exist_ok=False)
    records=[];checks=0;failures=[]
    work=dict(candidate_record_calls=0,candidate_read_calls=0,independent_read_calls=0,
              generated_text_bytes=0,model_calls=0,npz_decodes=0,scientific_pipeline_calls=0)
    before={};candidate=None
    def case(name):
        row=dict(name=name,checks=[]);records.append(row)
        def check(label,condition):
            nonlocal checks
            checks+=1;row["checks"].append(dict(name=label,passed=bool(condition)))
            if not condition:raise AssertionError(name+":"+label)
        return row,check
    def encode(value):
        work["candidate_record_calls"]+=1
        text=candidate.bounded_exact_record(value);work["generated_text_bytes"]+=len(text)
        return text
    def decode(text):
        work["candidate_read_calls"]+=1
        return candidate.read_bounded_exact_record(text)
    def oracle(text):
        work["independent_read_calls"]+=1
        return independent_read(text)
    try:
        old_id,old_raw=read(OLD);failed_id,failed_raw=read(FAILED)
        assert old_id["sha256"]==OLD_SHA and failed_id["sha256"]==FAILED_SHA and failed_id["bytes"]==1513342
        before.update(old=old_id,failed=failed_id)
        for name in ("interval_math.py","law_validation.py"):
            data=supplied[name]["text"].encode()
            assert identity_bytes(data)==supplied[name]["identity"]
            with (OUT/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
            before[name]=identity_bytes(data)
        tree=ast.parse(old_raw)
        old_function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="exact_record")
        new_tree=ast.parse((OUT/"interval_math.py").read_bytes())
        new_function=next(n for n in new_tree.body if isinstance(n,ast.FunctionDef) and n.name=="exact_record")
        assert ast.dump(old_function)==ast.dump(new_function)
        law=(OUT/"law_validation.py").read_text()
        assert law.count("bounded_exact_record(")==2
        assert "actor_rounding_CE_error_upper=bounded_exact_record(error)" in law
        assert "transferred_LB_q=bounded_exact_record(transferred)" in law
        spec=importlib.util.spec_from_file_location("_bounded_record_candidate",OUT/"interval_math.py")
        candidate=importlib.util.module_from_spec(spec);sys.modules[spec.name]=candidate;spec.loader.exec_module(candidate)
        assert candidate.EXACT_RECORD_MAX_BITS==PLAN["max_integer_bits"]
        assert candidate.EXACT_RECORD_MAX_BYTES==PLAN["max_record_bytes"]
        assert "torch" not in sys.modules and "numpy" not in sys.modules
        failure_fixture=json.loads(failed_raw)
        row,check=case("legacy_small_record_bytes")
        for index,value in enumerate((F(0),F(1,2),F(-7,3))):
            text=encode(value)
            check(str(index)+"_old_bytes",text==candidate.exact_record(value))
            check(str(index)+"_independent_read",oracle(text)==value)
            check(str(index)+"_candidate_read",decode(text)==value)
        check("global_limit_unchanged",sys.get_int_max_str_digits()==4300)
        for name in PLAN["saved_aggregate_fields"]:
            row,check=case("actual_saved_"+name)
            item=failure_fixture[name];value=F(int(item["numerator_hex"],16),int(item["denominator_hex"],16))
            check("old_actual_failure",rejects(lambda:candidate.exact_record(value)))
            check("saved_integer_shape",abs(value.numerator).bit_length()==item["numerator_bits"]
                  and value.denominator.bit_length()==item["denominator_bits"])
            text=encode(value)
            check("bounded_text",len(text)<=PLAN["max_record_bytes"])
            check("independent_read",oracle(text)==value)
            check("candidate_read",decode(text)==value)
            check("strict_json_roundtrip",json.loads(json.dumps({"exact":text},allow_nan=False))=={"exact":text})
            data=(text+"\n").encode()
            with (OUT/("ACTUAL_"+name.upper()+"_RECORD.txt")).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
            row.update(record_identity=identity_bytes(data),numerator_bits=item["numerator_bits"],
                       denominator_bits=item["denominator_bits"],text_bytes=len(text),
                       numerator_digits=len(text.split("/")[0].lstrip("-")),denominator_digits=len(text.split("/")[1]))
        row,check=case("maximum_legal_integer_bits")
        value=F((1<<PLAN["max_integer_bits"])-1,1<<(PLAN["max_integer_bits"]-1))
        check("old_rejects",rejects(lambda:candidate.exact_record(value)))
        text=encode(value)
        check("record_cap",len(text)<=PLAN["max_record_bytes"])
        check("independent_read",oracle(text)==value)
        check("candidate_read",decode(text)==value)
        check("global_limit_unchanged",sys.get_int_max_str_digits()==4300)
        row.update(text_bytes=len(text),bits=PLAN["max_integer_bits"])
        row,check=case("oversize_refusals")
        too_large=1<<PLAN["max_integer_bits"]
        for name,value in (("positive",F(too_large)),("negative",F(-too_large)),("denominator",F(1,too_large+1))):
            check(name,rejects(lambda v=value:encode(v)))
        excessive="1"+"0"*candidate.EXACT_RECORD_MAX_DIGITS
        check("numerator_text",rejects(lambda:decode(excessive+"/1")))
        check("denominator_text",rejects(lambda:decode("1/"+excessive)))
        check("reader_integer_bits",rejects(lambda:decode("9"*candidate.EXACT_RECORD_MAX_DIGITS+"/1")))
        check("whole_record",rejects(lambda:decode("1"*(PLAN["max_record_bytes"]+1))))
        row,check=case("malformed_record_refusals")
        for index,text in enumerate(("1/0","1/-1","-0/1","01/1","+1/1","1.0/1","1//1","\u0661/1",True)):
            check(str(index),rejects(lambda t=text:decode(t)))
        assert len(records)==PLAN["cases"] and checks==PLAN["checks"]
        assert sys.get_int_max_str_digits()==4300
        after=dict(old=read(OLD)[0],failed=read(FAILED)[0],
                   **{n:read(OUT/n)[0] for n in ("interval_math.py","law_validation.py")})
        assert before==after
    except BaseException:
        failures.append(traceback.format_exc());after=None
    cases_id=save(OUT/"CASES.json",records)
    result=dict(schema="hepta.scalar-c.bounded-record-regression.v1",passed=not failures,plan=PLAN,
        cases=len(records),checks=checks,failures=failures,identities_before=before,identities_after=after,
        original_int_limit=4300,final_int_limit=sys.get_int_max_str_digits(),work=work,cases_identity=cases_id,
        wall_ns=time.perf_counter_ns()-began,cpu_ns=time.process_time_ns()-cpu,
        MaxRSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(OUT/"RESULT.json",result)
    save(OUT/"MANIFEST.json",{p.name:read(p)[0] for p in sorted(OUT.iterdir()) if p.is_file()})
    print(json.dumps(dict(passed=result["passed"],cases=len(records),checks=checks)),flush=True)
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

