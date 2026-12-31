"""Read-only arithmetic audit of the one saved CTMC run; no model imports.

No new process simulation, reference/finance/Gaussian evaluation or optimization.
Saved sparse power and dot arithmetic is replayed only to audit retained bytes.
"""
import argparse
import array
import ast
import csv
from decimal import Decimal, localcontext, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import uuid
import zipfile

R5_SHA = "89768037bafbebacd36c2141d793361071e7f78f0504ab946039f4f295617d9e"
R4_SHA = "4fcebf11262eaf2780d280599e41061c494be31b0fc8843c4d81fab556f0cb28"
SCIENCE_COMMIT = "91a95f434195d249c56f75e8a0da54df0572452d"
SCIENCE_ID = "d3165cf3-0b59-40fd-882f-14966d85ec46"
DEN, PDEN = 1 << 48, 1 << 512
UNIT, TINY = F(1,1 << 53), F(1,1 << 1074)
EXPECTED_COUNTS = {"weight_table":24,"exp_series_term":1176,"exp_square":216,
    "poisson_update":8472,"generator":6,"generator_row":1704,
    "power_step":2112,"power_components":691968,"cdf_query":240,
    "weighted_terms":84720,"component_count":72,"checkpoint":36}


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as handle:
        for data in iter(lambda:handle.read(1 << 20),b""):
            h.update(data)
    return h.hexdigest()


def fp(value):
    value=float(value)
    require(math.isfinite(value),"Finite saved F64")
    return F.from_float(value)


def envelope(n):
    return (n*UNIT+n*TINY)/(1-n*UNIT)


def directed(value,up=True):
    value=F(value)
    with localcontext() as context:
        context.prec=18
        context.rounding=ROUND_CEILING if up else ROUND_FLOOR
        return str(Decimal(value.numerator)/Decimal(value.denominator))


def wire(value):
    if isinstance(value,F):
        return str(value)
    if isinstance(value,dict):
        return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [wire(v) for v in value]
    return value


def npy(zipped,name):
    raw=zipped.read(name+".npy")
    require(raw[:6]==b"\x93NUMPY","Retained NPY signature")
    version=tuple(raw[6:8])
    require(version in ((1,0),(2,0)),"Registered NPY versions")
    nbytes=2 if version==(1,0) else 4
    size=int.from_bytes(raw[8:8+nbytes],"little")
    offset=8+nbytes+size
    header=ast.literal_eval(raw[8+nbytes:offset].decode("latin1").strip())
    require(header["fortran_order"] is False,"C order saved arrays")
    dtype=header["descr"]
    require(dtype in ("<i8","<u8","<f8"),"Fixed little-endian eight-byte arrays")
    shape=tuple(header["shape"])
    count=math.prod(shape)
    require(len(shape)==2 and count*8==len(raw)-offset,"Saved array shape")
    values=array.array({"<i8":"q","<u8":"Q","<f8":"d"}[dtype])
    values.frombytes(raw[offset:])
    if sys.byteorder!="little":
        values.byteswap()
    return shape,values


def check_weights(table):
    K,z=table["K"],F(table["z"])
    rows=table["weights"]
    require(len(rows)==K+1 and int(table["denominator"])==PDEN,"Complete weights")
    values=[];mass=F(0);epsilon=F(0);prefix_low=prefix_high=0
    low=high=None
    for j,row in enumerate(rows):
        lo,hi=int(row["low_count"]),int(row["high_count"])
        require(row["j"]==j and 0<=lo<=hi<=PDEN,"Stored Poisson endpoints")
        if j:
            denominator=z.denominator*j
            require(lo==low*z.numerator//denominator and
                hi==min(PDEN,-((-high*z.numerator)//denominator)),
                "Outward saved Poisson recurrence")
        value=float.fromhex(row["float_hex"]);exact=fp(value)
        error=max(abs(exact-F(lo,PDEN)),abs(exact-F(hi,PDEN)))
        require(exact==F(row["stored_exact"]) and error==F(row["coefficient_error"]),
                "Actual F64 coefficient enclosure")
        values.append(value);mass+=exact;epsilon+=error
        prefix_low+=lo;prefix_high+=hi;low,high=lo,hi
    denominator=z.denominator*(K+1)
    following=(low*z.numerator//denominator,
        min(PDEN,-((-high*z.numerator)//denominator)))
    require(tuple(map(int,table["next_weight_counts"]))==following,
            "Recorded next Poisson interval")
    tail=F(following[1],PDEN)/(1-z/F(K+2))
    require(tail==F(table["tail_upper"]) and tail<=F(1,10**20),
            "Geometric tail bound")
    require(epsilon==F(table["coefficient_l1_error"]) and
        mass==F(table["stored_weight_mass"]),"Stored coefficient totals")
    require(tuple(map(F,table["prefix_mass_interval"]))==
        (F(prefix_low,PDEN),F(prefix_high,PDEN)),"Prefix probability interval")
    require(F(prefix_low,PDEN)<=1<=F(prefix_high,PDEN)+tail,
            "Pointwise positive mass plus tail")
    return dict(values=values,mass=mass,epsilon=epsilon,tail=tail,z=z,K=K)

def check_model(key,model,zipped,tables,summary,deadline):
    N,dim,K=model["active_nodes"],model["dimension"],model["K"]
    require(dim==6*N+2 and dim in (188,380),"Six-hit dimensions")
    delta,mu,nu=map(F,(model["delta"],model["mu"],model["nu"]))
    require(nu==F(16,25)/delta**2 and
        F(model["p_minus"])==F(1,2)-mu*delta/(4*F(8,25)) and
        F(model["p_plus"])==F(1,2)+mu*delta/(4*F(8,25)),
        "Fixed generator moment coefficients")
    loaded={name:npy(zipped,key+"__"+name)
            for name in ("destinations","counts","probabilities","powers")}
    destinations=loaded["destinations"][1];counts=loaded["counts"][1]
    probabilities=loaded["probabilities"][1];powers=loaded["powers"][1]
    require(all(loaded[name][0]==(dim,3)
        for name in ("destinations","counts","probabilities")) and
        loaded["powers"][0]==(K+1,dim),"Retained array dimensions")
    rows=model["rows"];require(len(rows)==dim,"All generator rows")
    epsilon_p=F(0)
    for i,row in enumerate(rows):
        require(row["index"]==i,"Generator row order")
        ideal=list(map(F,row["ideal"]))
        stored=list(map(int,row["stored_counts"]))
        dest=list(map(int,row["destinations"]))
        require(sum(ideal,F(0))==1 and min(ideal)>=0 and
            sum(stored)==DEN and min(stored)>=0,"Positive exact row mass")
        epsilon=sum((abs(a-F(b,DEN)) for a,b in zip(ideal,stored)),F(0))
        require(epsilon==F(row["row_l1_error"]),"Full-row L1 error")
        epsilon_p=max(epsilon_p,epsilon)
        for slot in range(3):
            index=i*3+slot
            want_dest=dest[slot] if slot<len(dest) else 0
            want_count=stored[slot] if slot<len(stored) else 0
            require(destinations[index]==want_dest and counts[index]==want_count and
                fp(probabilities[index])==F(want_count,DEN),"Stored dyadic matrix bytes")
    require(epsilon_p==F(model["epsilon_p"]),"Maximum matrix L1 bound")
    initials=model["initial_projections"]
    for distance,initial in initials.items():
        ideal=tuple(map(F,initial["ideal_weights"]))
        stored=tuple(map(F,initial["stored_weights"]))
        nodes=tuple(initial["nodes"])
        error=sum((abs(a-b) for a,b in zip(ideal,stored)),F(0))
        require(sum(ideal,F(0))==1 and sum(stored,F(0))==1 and
            min(ideal)>=0 and min(stored)>=0,"Positive initial projections")
        require(sum((a*(i+1)*delta for a,i in zip(ideal,nodes)),F(0))==F(distance),
            "Intended initial first moment")
        require(error==F(initial["epsilon"]) and
            tuple(F(n,DEN) for n in initial["counts"])==stored,
            "Initial actual dyadic storage")
    require(all(powers[i]==(1. if i==6*N else 0.) for i in range(dim)),
            "Saved initial success vector")
    for j in range(1,K+1):
        if time.perf_counter()>deadline:
            raise TimeoutError("Read-only saved arithmetic review budget")
        prior=(j-1)*dim;current=j*dim
        for i in range(dim):
            offset=3*i
            value=probabilities[offset]*powers[prior+destinations[offset]]
            value=value+probabilities[offset+1]*powers[prior+destinations[offset+1]]
            value=value+probabilities[offset+2]*powers[prior+destinations[offset+2]]
            actual=powers[current+i]
            require(value==actual and math.isfinite(actual) and actual>=0,
                    "Saved sparse F64 transition replay")
        maximum=max(powers[current:current+dim])
        require(fp(maximum)<=1+envelope(5*j),"Power arithmetic envelope")
    require(F(model["last_power_error_bound"])==envelope(5*K),"Last power bound")
    checked_queries=[]
    for index,q in enumerate(model["cdf_queries"]):
        table=tables[model["grid"]+"@"+str(F(q["active_time"]))]
        require(table["K"]==K and q["initial_block"]==6-q["remaining_hits"],
                "Shared table and correct remaining-hit block")
        initial=initials[str(F(q["distance"]))]
        a,b=(float(F(v)) for v in initial["stored_weights"]);i,j=initial["nodes"]
        offset=q["initial_block"]*N
        total=0.;exact=F(0)
        for n,weight in enumerate(table["values"]):
            v=a*powers[n*dim+offset+i]+b*powers[n*dim+offset+j]
            total=total+weight*v
            exact+=fp(weight)*fp(v)
        observed=abs(fp(total)-exact)
        require(total==q["value"] and exact==F(q["exact_weighted_sum"]),
                "Saved CDF F64/dyadic dot")
        pieces=dict(poisson_tail=table["tail"],weight_storage=table["epsilon"],
            power_and_initial_dot=table["mass"]*envelope(5*K+3),
            observed_weighted_sum_arithmetic=observed,
            initial_distribution_storage=F(initial["epsilon"]),
            generator_storage=table["z"]*epsilon_p)
        require(pieces=={k:F(v) for k,v in q["error_parts"].items()},
                "All six CDF numerical error terms")
        error=sum(pieces.values(),F(0));ops=2*(K+1)
        bound=(ops*UNIT*exact+ops*TINY)/(1-ops*UNIT)
        require(error==F(q["numeric_error"]) and observed<=bound and
            bound==F(q["weighted_sum_arithmetic_bound"]),"CDF arithmetic bounds")
        require(tuple(map(F,q["cdf_interval"]))==
            (max(F(0),fp(total)-error),min(F(1),fp(total)+error)),"CDF enclosure")
        require(q["numeric_gate"]==(error<=F(1,10**10)),"Original CDF numerical gate")
        checked_queries.append((total,error))
    components={}
    for component in model["component_counts"]:
        total=0.;exact=F(0);error=F(0)
        duration=F(component["duration"])
        for n,term in enumerate(component["terms"],start=1):
            require(term["n"]==n and F(term["active_time"])==duration-F(n-1,5),
                    "Exact deterministic refractory shift")
            if term.get("exact_zero"):
                require(F(term["active_time"])<=0,"Only nonpositive active time is zero")
                break
            v,e=checked_queries[term["cdf_query_index"]]
            total=total+v;exact+=fp(v);error+=e
        assembly=abs(fp(total)-exact);error+=assembly
        require(total==component["value"] and error==F(component["numeric_error"]) and
            assembly==F(component["actual_count_sum_arithmetic"]),
            "Saved nth-hit cumulative assembly")
        components[(str(F(component["distance"])),str(duration))]=(total,error)
    summary["model_checks"][key]=dict(generator_rows=dim,
        saved_power_steps=K,saved_power_components=K*dim,
        saved_cdf_queries=len(checked_queries),
        saved_dot_products=(K+1)*len(checked_queries),
        epsilon_p=str(epsilon_p),all_checks=True)
    return components

def run(science,cloud_path,r4_path,output):
    began=time.perf_counter();deadline=began+60
    science,cloud_path,r4_path,output=map(Path,(science,cloud_path,r4_path,output))
    require(not output.exists(),"New read-only review output")
    report=dict(schema="hepta.hcsn.ctmc.saved-arithmetic-review.v1",
        review_execution_id=str(uuid.uuid4()),source_sha256=sha(__file__),
        status="started",checks={},model_checks={},checkpoints=[],
        new_scientific_core_calls=0,new_gaussian_calls=0,new_reference_calls=0,
        scope="Retained-byte and saved-arithmetic audit only. No full-space/time weak bound.",
        interpretation="A passing audit does not replace or broaden the original scientific gates.")
    try:
        require(sha(science/"RESULTS.json")==R5_SHA and sha(r4_path)==R4_SHA,
                "Pinned two original scientific results")
        r=json.loads((science/"RESULTS.json").read_text())
        r4=json.loads(r4_path.read_text())
        receipt=json.loads((science/"EXECUTION_RECEIPT.json").read_text())
        cloud=json.loads(cloud_path.read_text())
        require(r["execution_id"]==SCIENCE_ID and r["source_commit"]==SCIENCE_COMMIT and
            r4["acceptance"] is False and r["acceptance"] is True,
            "Original scientific identities and different acceptance outcomes")
        require(receipt["execution_id"]==r["execution_id"] and
            receipt["acceptance"] is True and cloud["acceptance"] is True and
            cloud["wrapper"]["science_execution_id"]==r["execution_id"],
            "Independent science and final wrapper receipts")
        manifest=json.loads((science/"ARTIFACT_MANIFEST.json").read_text())
        for name,row in manifest.items():
            require(Path(name).name==name,"Simple manifest filename")
            path=science/name
            require(path.stat().st_size==row["bytes"] and sha(path)==row["sha256"],
                    "Original artifact manifest")
        inner=science/"CTMC_RESULTS.zip"
        outer=cloud_path.parent/"CTMC_CLOUD_RESULTS.zip"
        require(sha(inner)==receipt["archive_sha256"] and
            inner.stat().st_size==receipt["archive_bytes"],"Original inner ZIP")
        require(sha(outer)==cloud["archive_sha256"] and
            outer.stat().st_size==cloud["archive_bytes"],"Original outer ZIP")
        with zipfile.ZipFile(inner) as packed:
            require(packed.testzip() is None,"Original inner ZIP CRC")
        with zipfile.ZipFile(outer) as packed:
            require(packed.testzip() is None,"Original outer ZIP CRC")
        report["checks"]["pinned_raw_manifests_archives_and_receipts"]=True
        report["input_sha256"]={"RESULTS.json":R5_SHA,"R4_RESULTS.json":R4_SHA,
            "POWERS_AND_GENERATORS.npz":sha(science/"POWERS_AND_GENERATORS.npz"),
            "CTMC_RESULTS.zip":receipt["archive_sha256"],
            "CTMC_CLOUD_RESULTS.zip":cloud["archive_sha256"]}
        refs=json.loads((science/"REFERENCE_INPUTS.json").read_text())
        require(refs["references"]==r4["references"] and
            refs["source_sha256"]==R4_SHA and refs["source_acceptance"] is False,
            "Exactly the retained R4 reference subtree")
        require(r["source_sha256_before"]==r["source_sha256_after"] and
            r["reference_input_sha256"]==sha(science/"REFERENCE_INPUTS.json"),
            "Source and reference bytes unchanged")
        require(r["budget"]["counts"]==EXPECTED_COUNTS and
            r["budget"]["limits"]==EXPECTED_COUNTS and not r["budget"]["blocked"] and
            r["reference_rows_read"]==39 and
            all(r[k]==0 for k in ("new_financial_evaluations","new_gaussian_evaluations",
                "new_reference_evaluations","new_stochastic_paths","new_lp_solves","new_optimizations")),
            "Frozen counts and no new references")
        report["checks"]["unchanged_sources_and_existing_reference_counts"]=True
        tables={key:check_weights(value) for key,value in r["weights"].items()}
        require(len(tables)==24,"Twenty-four shared tables")
        report["checks"]["saved_positive_weight_recurrences_and_errors"]=True
        components={}
        with zipfile.ZipFile(science/"POWERS_AND_GENERATORS.npz") as arrays:
            require(len(arrays.namelist())==24,"Four arrays for each of six models")
            for key,model in r["models"].items():
                components[key]=check_model(key,model,arrays,tables,report,deadline)
        report["checks"]["saved_generators_powers_dots_and_numerical_bounds"]=True
        for key,case in r["cases"].items():
            model_key=key.rsplit("_",1)[0]
            old_case=r4["cases"][key]
            for index,p in enumerate(case["checkpoints"]):
                T=F(p["time"]);component=components[model_key]
                if case["initial"]=="fresh":
                    value,error=component[("9/20",str(T))]
                    assembly=F(0)
                else:
                    a,b,c=(component[("1/4",str(T))],component[("5/4",str(T))],
                           component[("17/20",str(T-F(1,10)))])
                    value=.5*a[0]+.25*b[0];value=value+.25*c[0]
                    exact=fp(a[0])/2+fp(b[0])/4+fp(c[0])/4
                    assembly=abs(fp(value)-exact)
                    error=a[1]/2+b[1]/4+c[1]/4+assembly
                require(value==p["value"] and value.hex()==p["value_hex"] and
                    error==F(p["numerical_error_upper"]) and
                    assembly==F(p["initial_mixture_arithmetic"]),"Point assembly")
                lo,hi=map(F,p["reference_interval"])
                target=refs["references"]["drifts"][case["mu"]]["targets"][
                    case["initial"]+"@"+str(T)]
                require((lo,hi)==tuple(map(F,target)),"Unchanged point reference interval")
                saved=fp(value)
                observed_lo=max(F(0),lo-saved,saved-hi)
                observed_hi=max(abs(saved-lo),abs(saved-hi))
                true_lo=max(F(0),observed_lo-error);true_hi=observed_hi+error
                require(observed_lo==F(p["observed_binary64_reference_error_lower"]) and
                    observed_hi==F(p["observed_binary64_reference_error_upper"]) and
                    true_lo==F(p["finite_ctmc_reference_error_lower"]) and
                    true_hi==F(p["finite_ctmc_reference_error_upper"]),
                    "Exact original point error bounds")
                gate=true_hi<=F(p["point_tolerance"])
                require(gate==p["point_gate"] and p["numerical_gate"]==(error<=F(1,10**10)),
                        "Unchanged original gates")
                old=old_case["checkpoints"][index]
                require(F(old["time"])==T and tuple(map(F,old["reference_interval"]))==(lo,hi),
                        "Same R4 point and saved interval")
                old_value=fp(old["floating_count"])
                old_lo=max(F(0),lo-old_value,old_value-hi)
                old_hi=max(abs(old_value-lo),abs(old_value-hi))
                require(old_hi==F(old["reference_error_upper"]["exact"]),
                        "Recomputed original R4 saved error")
                report["checkpoints"].append(dict(case=key,mu=case["mu"],grid=case["grid"],
                    initial=case["initial"],time=str(T),
                    source_pointer="/cases/"+key+"/checkpoints/"+str(index),
                    reference_interval=[str(lo),str(hi)],
                    ctmc_value=value,ctmc_value_hex=value.hex(),
                    ctmc_numerical_error_upper_decimal=directed(error),
                    ctmc_true_error_lower_decimal=directed(true_lo,False),
                    ctmc_true_error_upper_decimal=directed(true_hi),
                    ctmc_observed_error_upper_decimal=directed(observed_hi),
                    ctmc_original_point_gate=gate,
                    r4_value=old["floating_count"],r4_value_hex=float(old["floating_count"]).hex(),
                    r4_saved_error_lower_decimal=directed(old_lo,False),
                    r4_saved_error_upper_decimal=directed(old_hi),
                    r4_split_bound_upper_decimal=directed(F(old["split_bound"]["exact"])),
                    r4_original_split_gate=old["strict_bound_pass"],
                    ctmc_minus_r4_exact=str(saved-old_value),
                    ctmc_true_error_strictly_below_r4_saved_error=true_hi<old_lo,
                    comparison_scope="Same saved Brownian reference point; changed finite-state representation.",
                    decimal_scope="18 significant digits, directed outwards; exact originals remain in pinned raw JSON."))
        require(len(report["checkpoints"])==36,"All predeclared checkpoints")
        report["checks"]["all_checkpoint_fraction_assemblies_and_original_gates"]=True
        report["checks"]["all_r4_point_comparisons_use_identical_references"]=True
        seen={};events=0
        with gzip.open(science/"REQUESTS.jsonl.gz","rt") as handle:
            for line in handle:
                row=json.loads(line)
                require(row["sequence"]==events,"Original journal sequence")
                record=row["record"];index=record["index"]
                if row["kind"]=="started":
                    require(index not in seen and record["status"]=="started","Unique start")
                    seen[index]="started"
                else:
                    require(row["kind"]=="completed" and seen.get(index)=="started" and
                        record["status"]=="completed","One terminal record per request")
                    seen[index]="completed"
                events+=1
        require(events==4980 and len(seen)==2490 and all(v=="completed" for v in seen.values()),
                "Complete original request ledger")
        report["request_ledger"]=dict(events=events,completed_scopes=len(seen),failed=0)
        report["checks"]["complete_saved_request_lifecycle"]=True
        report["checks"]["original_success_and_r4_failure_preserved"]=(
            all(r["checks"].values()) and r["acceptance"] is True and r4["acceptance"] is False
            and r["full_spatial_weak_bound_available"] is False)
        report["checks"]["declared_point_scope_preserved"]=True
        report["summary"]={}
        for grid in ("coarse","fine"):
            rows=[p for p in report["checkpoints"] if p["grid"]==grid]
            def largest(field):
                row=max(rows,key=lambda p:F(p[field]))
                return dict(value_decimal=row[field],case=row["case"],time=row["time"],
                    source_pointer=row["source_pointer"])
            report["summary"][grid]=dict(points=len(rows),
                maximum_true_error_upper=largest("ctmc_true_error_upper_decimal"),
                maximum_numerical_error_upper=largest("ctmc_numerical_error_upper_decimal"),
                maximum_r4_saved_error_upper=largest("r4_saved_error_upper_decimal"),
                ctmc_error_strictly_smaller=sum(p["ctmc_true_error_strictly_below_r4_saved_error"] for p in rows))
        report.update(status="completed",passed=len(report["checks"])==9 and all(report["checks"].values()),
            original_science_acceptance=r["acceptance"],science_seconds=r["science_seconds"],
            original_f64_power_rows_checked=sum(x["saved_power_components"] for x in report["model_checks"].values()),
            original_f64_dot_terms_checked=sum(x["saved_dot_products"] for x in report["model_checks"].values()))
    except BaseException as error:
        report.update(status="failed",passed=False,error_type=type(error).__name__,error=str(error))
    report["review_seconds"]=time.perf_counter()-began
    with output.open("x",encoding="utf-8") as handle:
        json.dump(wire(report),handle,indent=2,allow_nan=False);handle.write("\n")
    compact=output.with_name("CHECKPOINTS_36.json")
    with compact.open("x",encoding="utf-8") as handle:
        json.dump(dict(scientific_result_sha256=R5_SHA,r4_result_sha256=R4_SHA,
            science_execution_id=SCIENCE_ID,checkpoints=report["checkpoints"]),
            handle,indent=2,allow_nan=False);handle.write("\n")
    if report["checkpoints"]:
        with output.with_name("CHECKPOINTS_36.csv").open("x",newline="",encoding="utf-8") as handle:
            fields=[k for k in report["checkpoints"][0] if k not in ("decimal_scope","comparison_scope")]
            writer=csv.DictWriter(handle,fieldnames=fields,extrasaction="ignore")
            writer.writeheader()
            for row in report["checkpoints"]:
                writer.writerow({**row,"reference_interval":json.dumps(row["reference_interval"])})
    print(json.dumps({k:v for k,v in report.items() if k not in ("checkpoints","model_checks")}))
    return 0 if report.get("passed") else 2


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--science",required=True)
    parser.add_argument("--cloud-receipt",required=True)
    parser.add_argument("--r4-result",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    raise SystemExit(run(args.science,args.cloud_receipt,args.r4_result,args.output))
