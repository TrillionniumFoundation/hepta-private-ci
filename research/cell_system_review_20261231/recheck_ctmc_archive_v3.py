#!/usr/bin/env python3
"""Read immutable CTMC artifacts; no original model/solver import or new trajectories."""
import argparse
import ast
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
import zipfile

ARCHIVE_SHA="029d2916828923c54cb472af6d80d0c8535f1af075f58fc9afed289fee973188"
ARCHIVE_BLOB="83ab88d7ddeff5974ba5d7ca5b7d85d58e64b434"
INNER_SHA="cd9c03fa55d7e21bf760d23cbafdb95e81ae8159645824de6f69996c3b40b2f2"
RESULT_SHA="89768037bafbebacd36c2141d793361071e7f78f0504ab946039f4f295617d9e"
SOURCE_REF="91a95f434195d249c56f75e8a0da54df0572452d"
RESULT_REF="ba65f02cbb486286772e24f98bc7031063977e1c"
PREFIX="tools/hcsn/state_generator_20261230_r5/"
SCIENCE_ID="d3165cf3-0b59-40fd-882f-14966d85ec46"
REQUEST="hcsn-state-generator-r5-20261230-v1"
LIMITS={"weight_table":24,"exp_series_term":1176,"exp_square":216,
    "poisson_update":8472,"generator":6,"generator_row":1704,
    "power_step":2112,"power_components":691968,"cdf_query":240,
    "weighted_terms":84720,"component_count":72,"checkpoint":36}
OUTER={"CLOUD_WRAPPER.json","OWNED_REQUEST.json","RESOURCE_HANDSHAKE.json",
    "RESOURCE_LIMITS.json","STDERR.log","STDOUT.log","child.py",
    "science/CTMC_RESULTS.zip","science/EXECUTION_RECEIPT.json"}
U=F(1,2**53)
TINY=F(1,2**1074)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def blob(raw): return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def envelope(n): return (n*U+n*TINY)/(1-n*U)
def q(value): return F(value)
def ceil_div(a,b): return -(-a//b)

def audit(archive, readback):
    started=time.perf_counter()
    checks=Counter()
    def need(ok, group, label=""):
        checks[group]+=1
        if not ok: raise AssertionError(group+": "+label)
    def readzip(raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            need(len(names)==len(set(names)),"unique_zip_names")
            need(all(not n.startswith("/") and ".." not in Path(n).parts for n in names),"safe_zip_names")
            need(z.testzip() is None,"zip_crc")
            return {n:z.read(n) for n in names}
    raw=archive.read_bytes()
    need(len(raw)==8350220 and sha(raw)==ARCHIVE_SHA and blob(raw)==ARCHIVE_BLOB,"outer_identity")
    outer=readzip(raw)
    need(set(outer)==OUTER,"outer_member_set")
    inner_raw=outer["science/CTMC_RESULTS.zip"]
    need(len(inner_raw)==8341086 and sha(inner_raw)==INNER_SHA,"inner_identity")
    inner=readzip(inner_raw)
    manifest=json.loads(inner["ARTIFACT_MANIFEST.json"])
    need(set(manifest)==set(inner)-{"ARTIFACT_MANIFEST.json"},"manifest_coverage")
    for name, item in manifest.items():
        need(len(inner[name])==item["bytes"] and sha(inner[name])==item["sha256"],"member_identity",name)
    need(sha(inner["RESULTS.json"])==RESULT_SHA,"result_identity")
    d=json.loads(inner["RESULTS.json"])
    cw=json.loads(outer["CLOUD_WRAPPER.json"])
    receipt=json.loads(outer["science/EXECUTION_RECEIPT.json"])
    ref=json.loads(inner["REFERENCE_INPUTS.json"])
    source_rows=json.loads(readback.read_bytes())["sources"]
    need(len(source_rows)==18 and len({r["path"] for r in source_rows})==18,"readback_coverage")
    stored={}
    source_identity=[]
    for row in source_rows:
        b=row["content"].encode()
        need(blob(b)==row["git_blob_sha"],"source_git_blob",row["path"])
        need(row["ref"]==(RESULT_REF if "/results/" in row["path"] else SOURCE_REF),
             "source_fixed_ref",row["path"])
        stored[row["path"]]=b
        source_identity.append(dict(path=row["path"],ref=row["ref"],bytes=len(b),sha256=sha(b),git_blob_sha=blob(b)))
    def pub(name): return json.loads(stored[PREFIX+"results/"+name])
    pub_receipt=pub("CTMC_CLOUD_RECEIPT.json")
    provenance=pub("EXECUTION_PROVENANCE.json")
    comparative=pub("CHECKPOINTS_36.json")
    original_review=pub("SAVED_DATA_REVIEW.json")
    need(cw==pub_receipt["wrapper"],"outer_wrapper_matches_published")
    need(receipt==pub("EXECUTION_RECEIPT.json")==cw["final_science_receipt"],"inner_receipt_matches_published")
    need(pub_receipt["archive_bytes"]==len(raw) and pub_receipt["archive_sha256"]==sha(raw),"outer_receipt_binding")
    need(cw["inner_archive"]=={"bytes":len(inner_raw),"sha256":sha(inner_raw)},"wrapper_inner_binding")
    need(receipt["archive_bytes"]==len(inner_raw) and receipt["archive_sha256"]==sha(inner_raw),"inner_receipt_binding")
    need(d["execution_id"]==cw["science_execution_id"]==receipt["execution_id"]==
         provenance["science_execution_id"]==comparative["science_execution_id"]==SCIENCE_ID,"science_identity")
    need(d["request_id"]==cw["request_id"]==receipt["request_id"]==provenance["request_id"]==REQUEST,"request_identity")
    need(d["source_commit"]==cw["source_commit"]==SOURCE_REF and
         provenance["science_source_commit"]==SOURCE_REF,"scientific_source_ref")
    need(d["status"]=="completed" and d["acceptance"] and len(d["checks"])==15 and all(d["checks"].values()),
         "original_science_acceptance")
    need(pub_receipt["acceptance"] and cw["accepted"] and receipt["acceptance"],"original_wrapper_acceptance")
    need(d["source_sha256_before"]==d["source_sha256_after"],"source_before_after")
    for path,digest in cw["source_sha256"].items():
        need(sha(stored[path])==digest,"wrapper_source_sha",path)
    need(len(cw["source_progress"])==10 and cw["source_bytes"]==72986,"ten_source_inventory")
    for row in cw["source_progress"]:
        b=stored[row["path"]]
        need(row["status"]=="completed" and row["bytes"]==len(b) and row["sha256"]==sha(b),
             "source_materialization_identity",row["path"])
    for path,digest in d["source_sha256_before"].items():
        need(sha(stored[path])==digest,"scientific_source_sha",path)
    for name in ("EXECUTION_PROTOCOL_ZH.md","REFERENCE_INPUTS.json","SOURCE_MANIFEST.json"):
        need(inner[name]==stored[PREFIX+name],"frozen_source_copied_bytes",name)
    need(sha(outer["child.py"])==cw["child_source_sha256"],"actual_child_source_identity")
    need(d["reference_input_sha256"]==sha(inner["REFERENCE_INPUTS.json"]),"reference_input_identity")
    need(ref["source_sha256"]==comparative["r4_result_sha256"]==
         "4fcebf11262eaf2780d280599e41061c494be31b0fc8843c4d81fab556f0cb28",
         "original_r4_reference_pin")
    need(ref["source_acceptance"] is False and ref["original_reference_requests"]==39 and
         ref["new_reference_evaluations"]==0 and d["reference_rows_read"]==39,"retained_reference_scope")
    need(all(d[k]==0 for k in ("new_financial_evaluations","new_gaussian_evaluations",
        "new_reference_evaluations","new_stochastic_paths","new_lp_solves","new_optimizations")),
        "no_added_original_oracles")
    need(d["full_spatial_weak_bound_available"] is False,"original_point_scope")
    need(d["budget"]["counts"]==d["budget"]["limits"]==LIMITS and not d["budget"]["blocked"],"frozen_cost_counts")
    logs=[json.loads(b) for b in gzip.decompress(inner["REQUESTS.jsonl.gz"]).splitlines()]
    need(len(logs)==4980 and d["journal"]["closed"] and d["journal"]["events"]==4980,
         "journal_count")
    need(d["journal"]["sha256"]==sha(inner["REQUESTS.jsonl.gz"]) and
         d["journal"]["bytes"]==len(inner["REQUESTS.jsonl.gz"]),"journal_identity")
    scope_counts=Counter()
    pending={}
    completed=set()
    for sequence,event in enumerate(logs):
        need(event["sequence"]==sequence,"journal_sequence",str(sequence))
        rec=event["record"];idx=rec["index"]
        need(type(idx) is int and 0<=idx<2490,"journal_scope_index",str(sequence))
        if event["kind"]=="started":
            need(rec["status"]=="started" and idx not in pending and idx not in completed,
                 "journal_unique_start",str(idx))
            pending[idx]=rec
        elif event["kind"]=="completed":
            need(rec["status"]=="completed" and idx in pending and idx not in completed,
                 "journal_completed_started_scope",str(idx))
            initial=pending.pop(idx)
            need({k:v for k,v in initial.items() if k!="status"}==
                 {k:v for k,v in rec.items() if k not in ("status","seconds")},
                 "journal_scope_arguments",str(idx))
            need(math.isfinite(rec["seconds"]) and rec["seconds"]>=0,"journal_elapsed",str(idx))
            completed.add(idx);scope_counts[rec["kind"]]+=1
        else:
            need(False,"unexpected_journal_failure",str(idx))
    need(not pending and completed==set(range(2490)),"journal_all_scopes_closed")
    for kind,count in scope_counts.items():need(count==LIMITS[kind],"journal_kind_count",kind)
    need(d["budget"]["events"]==2490 and d["budget"]["event_status_counts"]==
         {"completed":2490,"failed":0,"started":0},"journal_budget_reconciliation")
    # Saved interval recurrences and storage identities only; no new exp evaluation.
    weights={}
    need(len(d["weights"])==24,"weight_table_count")
    weight_terms=0
    for key,t in d["weights"].items():
        K=192 if t["grid"]=="coarse" else 512
        delta=F(1,8 if t["grid"]=="coarse" else 16)
        nu=F(16,25)/delta**2
        z=nu*q(t["duration"])
        denominator=int(t["denominator"])
        need(t["status"]=="completed" and t["K"]==K and t["weights_completed"]==K+1 and
             len(t["weights"])==K+1 and denominator==2**512 and q(t["nu"])==nu and q(t["z"])==z,
             "weight_table_contract",key)
        lo_sum=hi_sum=0
        mass=err=F(0)
        floats=[]
        previous=None
        for j,row in enumerate(t["weights"]):
            lo,hi=int(row["low_count"]),int(row["high_count"])
            value=float.fromhex(row["float_hex"])
            exact=F(value)
            need(row["j"]==j and 0<=lo<=hi<=denominator and math.isfinite(value) and 0<=value<=1,
                 "saved_coefficient_contract",key)
            if previous is not None:
                pl,ph=previous
                need(lo==pl*z.numerator//(z.denominator*j) and
                     hi==min(denominator,ceil_div(ph*z.numerator,z.denominator*j)),
                     "saved_poisson_recurrence",key)
            need(exact==q(row["stored_exact"]) and value==float(F(lo+hi,2*denominator)),
                 "coefficient_storage_rounding",key)
            er=max(abs(exact-F(lo,denominator)),abs(exact-F(hi,denominator)))
            need(er==q(row["coefficient_error"]),"coefficient_error_identity",key)
            lo_sum+=lo;hi_sum+=hi;mass+=exact;err+=er;floats.append(value);previous=lo,hi
            weight_terms+=1
        nxt=tuple(map(int,t["next_weight_counts"]))
        need(nxt==(previous[0]*z.numerator//(z.denominator*(K+1)),
             min(denominator,ceil_div(previous[1]*z.numerator,z.denominator*(K+1)))),
             "next_saved_coefficient",key)
        tail=F(nxt[1],denominator)/(1-z/F(K+2))
        need(q(t["tail_upper"])==tail<=F(1,10**20),"geometric_tail_identity",key)
        need(q(t["stored_weight_mass"])==mass and q(t["coefficient_l1_error"])==err and
             tuple(map(q,t["prefix_mass_interval"]))==(F(lo_sum,denominator),F(hi_sum,denominator)),
             "coefficient_sums",key)
        need(F(lo_sum,denominator)<=1<=F(hi_sum,denominator)+tail,"saved_mass_enclosure",key)
        weights[(t["grid"],q(t["duration"]))]=(t,floats)
    # Read all actual array payloads with a bounded literal NPY parser; no NumPy import.
    array_raw=inner["POWERS_AND_GENERATORS.npz"]
    need(sha(array_raw)=="0898ee80fbbd46021ebb0b215c8ac598ec3a0b2d760ff680c4debc400458f381",
         "saved_array_archive_identity")
    arrays={}
    array_info=[]
    for name,b in readzip(array_raw).items():
        need(b[:6]==b"\x93NUMPY" and b[6] in (1,2),"npy_header_magic",name)
        off=10 if b[6]==1 else 12
        size=int.from_bytes(b[8:off],"little")
        hdr=ast.literal_eval(b[off:off+size].decode("latin1"))
        need(set(hdr)=={"descr","fortran_order","shape"} and hdr["fortran_order"] is False and
             hdr["descr"] in ("<i8","<u8","<f8") and all(type(n) is int and n>0 for n in hdr["shape"]),
             "npy_header_contract",name)
        payload=b[off+size:]
        need(len(payload)==8*math.prod(hdr["shape"]),"npy_extent",name)
        code={"<i8":"<q","<u8":"<Q","<f8":"<d"}[hdr["descr"]]
        vals=tuple(x[0] for x in struct.iter_unpack(code,payload))
        arrays[name.removesuffix(".npy")]=(hdr,vals)
        array_info.append(dict(name=name,bytes=len(b),sha256=sha(b),dtype=hdr["descr"],shape=hdr["shape"]))
    need(len(arrays)==24 and sum(8*math.prod(r["shape"]) for r in array_info)==
         d["saved_array_payload_bytes"]==5672064,"complete_array_payload")
    components={}
    cdf_count=component_count=dot_terms=power_values=generator_rows=0
    for key,m in d["models"].items():
        grid=m["grid"];K=192 if grid=="coarse" else 512;dim=188 if grid=="coarse" else 380
        need(m["status"]=="completed" and m["dimension"]==dim and m["K"]==K and
             m["cascade_blocks"]==6 and m["upper_exit"]=="absorbing failure; never reset" and
             m["exact_deterministic_refractory_shift"] and m["per_step_projection"] is False,
             "frozen_model_contract",key)
        ar={}
        for kind in ("destinations","counts","probabilities","powers"):
            hdr,v=arrays[key+"__"+kind]
            shape=(K+1,dim) if kind=="powers" else (dim,3)
            need(tuple(hdr["shape"])==shape,"array_shape",key+kind);ar[kind]=v
        need(len(m["rows"])==dim,"generator_row_count",key)
        rowmax=F(0)
        for i,row in enumerate(m["rows"]):
            dest=tuple(ar["destinations"][3*i:3*i+3]);count=tuple(ar["counts"][3*i:3*i+3])
            prob=tuple(ar["probabilities"][3*i:3*i+3])
            width=len(row["destinations"])
            need(1<=width<=3 and len(row["stored_counts"])==width and
                 len(row["ideal"])==width and row["index"]==i and
                 tuple(row["destinations"])==dest[:width] and
                 tuple(row["stored_counts"])==count[:width] and
                 dest[width:]==(0,)*(3-width) and count[width:]==(0,)*(3-width) and
                 sum(count)==2**48 and all(0<=j<dim for j in dest) and
                 tuple(sorted(set(dest[:width])))==dest[:width],
                 "stored_generator_row_with_zero_padding",key)
            need(sum(map(q,row["ideal"]),F())==1 and
                 all(0<=q(v)<=1 for v in row["ideal"]),"ideal_generator_row",key)
            need(all(F(p)==F(n,2**48) for p,n in zip(prob,count)),"stored_generator_dyadics",key)
            err=sum((abs(F(n,2**48)-q(v)) for n,v in zip(count,row["ideal"])),F())
            need(err==q(row["row_l1_error"]),"generator_row_l1",key)
            rowmax=max(rowmax,err);generator_rows+=1
        need(rowmax==q(m["epsilon_p"]),"generator_l1_max",key)
        power=ar["powers"]
        power_limit=1+envelope(5*K)
        need(all(math.isfinite(v) and v>=0 and (v<=1 or F(v)<=power_limit) for v in power),
             "all_saved_power_values_finite_bounded",key)
        power_values+=len(power)
        # Reconstruction of stored scalar dot products; no generator/power evaluation.
        for query in m["cdf_queries"]:
            t,w=weights[(grid,q(query["active_time"]))]
            init=m["initial_projections"][query["distance"]]
            a,b=map(float,map(q,init["stored_weights"]))
            i,j=init["nodes"];offset=query["initial_block"]*m["active_nodes"]
            exact_sum=F();acc=0.
            for k,weight in enumerate(w):
                v=a*power[k*dim+offset+i]+b*power[k*dim+offset+j]
                exact_sum+=F(weight)*F(v)
                acc=acc+weight*v
            need(F(acc)==F(query["value"]) and exact_sum==q(query["exact_weighted_sum"]),
                 "saved_dot_reconstruction",key)
            parts={k:q(v) for k,v in query["error_parts"].items()}
            need(parts["poisson_tail"]==q(t["tail_upper"]) and
                 parts["weight_storage"]==q(t["coefficient_l1_error"]) and
                 parts["power_and_initial_dot"]==q(t["stored_weight_mass"])*envelope(5*K+3) and
                 parts["initial_distribution_storage"]==q(init["epsilon"]) and
                 parts["generator_storage"]==q(t["z"])*rowmax and
                 parts["observed_weighted_sum_arithmetic"]==abs(F(acc)-exact_sum),
                 "cdf_error_parts",key)
            error=sum(parts.values(),F())
            need(error==q(query["numeric_error"])<=F(1,10**10) and query["numeric_gate"] and
                 tuple(map(q,query["cdf_interval"]))==(max(F(),F(acc)-error),min(F(1),F(acc)+error)),
                 "cdf_error_enclosure",key)
            n=2*(K+1)
            need(q(query["weighted_sum_arithmetic_bound"])==(n*U*exact_sum+n*TINY)/(1-n*U) and
                 abs(F(acc)-exact_sum)<=q(query["weighted_sum_arithmetic_bound"]),
                 "dot_roundoff_bound",key)
            dot_terms+=K+1;cdf_count+=1
        for comp in m["component_counts"]:
            total=0.;exact=error=F()
            for n,term in enumerate(comp["terms"],1):
                active=q(comp["duration"])-(n-1)*F(1,5)
                need(term["n"]==n and q(term["active_time"])==active,"refractory_clock_identity",key)
                if term.get("exact_zero"):
                    need(active<=0 and term is comp["terms"][-1],"zero_inactive_term",key)
                    continue
                query=m["cdf_queries"][term["cdf_query_index"]]
                need(active>0 and q(query["active_time"])==active and
                     query["distance"]==comp["distance"] and query["remaining_hits"]==n,
                     "component_query_binding",key)
                value=query["value"];total+=value;exact+=F(value);error+=q(query["numeric_error"])
            rounding=abs(F(total)-exact);error+=rounding
            need(F(total)==F(comp["value"]) and rounding==q(comp["actual_count_sum_arithmetic"]) and
                 error==q(comp["numeric_error"]),"count_assembly",key)
            need(tuple(map(q,comp["interval"]))==(max(F(),F(total)-error),min(F(6),F(total)+error))
                 and comp["numeric_gate"]==(error<=F(1,10**10)),"count_interval",key)
            ck=(key,q(comp["distance"]),q(comp["duration"]))
            need(ck not in components,"unique_component_key",key)
            components[ck]=(total,error);component_count+=1
    need((generator_rows,cdf_count,component_count,dot_terms)==(1704,240,72,84720),"saved_operation_totals")
    need(power_values==693672,"all_saved_power_value_count")
    need(len(d["models"])==6 and len(d["cases"])==12,"model_case_inventory")
    comparison_rows={(r["case"],q(r["time"])):r for r in comparative["checkpoints"]}
    need(len(comparison_rows)==len(comparative["checkpoints"])==36,"comparison_inventory")
    need(comparative["scientific_result_sha256"]==RESULT_SHA,"comparison_ctmc_binding")
    point_results=[]
    old_gates=Counter()
    max_by_grid={}
    for key,case in d["cases"].items():
        model_key=key.rsplit("_",1)[0]
        grid=case["grid"];initial=case["initial"]
        tolerance=F(1,50 if grid=="coarse" else 100)
        need(case["status"]=="completed" and case["accepted"] and
             {q(p["time"]) for p in case["checkpoints"]}=={F(1,5),F(3,5),F(6,5)} and
             q(case["tolerance"])==tolerance,"case_contract",key)
        for point in case["checkpoints"]:
            t=q(point["time"]);value=point["value"]
            if initial=="fresh":
                assembled,error=components[(model_key,F(9,20),t)]
                rounding=F()
            else:
                x=components[(model_key,F(1,4),t)]
                y=components[(model_key,F(5,4),t)]
                z=components[(model_key,F(17,20),t-F(1,10))]
                assembled=.5*x[0]+.25*y[0]
                assembled=assembled+.25*z[0]
                exact=F(x[0])/2+F(y[0])/4+F(z[0])/4
                rounding=abs(F(assembled)-exact)
                error=x[1]/2+y[1]/4+z[1]/4+rounding
            actual=F(value)
            need(value==float.fromhex(point["value_hex"])==assembled and
                 error==q(point["numerical_error_upper"]) and
                 rounding==q(point["initial_mixture_arithmetic"]),"point_saved_assembly",key)
            lo,hi=map(q,point["reference_interval"])
            target=ref["references"]["drifts"][case["mu"]]["targets"][initial+"@"+str(t)]
            need((lo,hi)==tuple(map(q,target)) and lo<=hi,"same_frozen_reference",key)
            observed_upper=max(abs(actual-lo),abs(actual-hi))
            observed_lower=max(F(),lo-actual,actual-hi)
            true_upper=observed_upper+error
            true_lower=max(F(),observed_lower-error)
            need(observed_upper==q(point["observed_binary64_reference_error_upper"]) and
                 observed_lower==q(point["observed_binary64_reference_error_lower"]) and
                 true_upper==q(point["finite_ctmc_reference_error_upper"]) and
                 true_lower==q(point["finite_ctmc_reference_error_lower"]),"point_exact_error_bounds",key)
            need(tuple(map(q,point["numerical_ctmc_interval"]))==
                 (max(F(),actual-error),actual+error),"point_numeric_interval",key)
            need(point["point_gate"]==(true_upper<=tolerance) and point["point_gate"] and
                 point["numerical_gate"]==(error<=F(1,10**10)) and point["numerical_gate"] and
                 q(point["point_tolerance"])==tolerance and point["global_spatial_error_bound"] is False,
                 "unchanged_point_gates",key)
            row=comparison_rows[(key,t)]
            need(row["ctmc_value"]==value and row["ctmc_value_hex"]==point["value_hex"] and
                 tuple(map(q,row["reference_interval"]))==(lo,hi),"published_point_binding",key)
            old=F(float.fromhex(row["r4_value_hex"]))
            need(old==F(row["r4_value"]) and actual-old==q(row["ctmc_minus_r4_exact"]),
                 "saved_r4_dyadic_comparison",key)
            old_lower=max(F(),lo-old,old-hi);old_upper=max(abs(old-lo),abs(old-hi))
            need(q(row["r4_saved_error_lower_decimal"])<=old_lower and
                 q(row["r4_saved_error_upper_decimal"])>=old_upper,"r4_directed_display",key)
            need(q(row["ctmc_true_error_lower_decimal"])<=true_lower and
                 q(row["ctmc_true_error_upper_decimal"])>=true_upper and
                 q(row["ctmc_numerical_error_upper_decimal"])>=error,
                 "ctmc_directed_display",key)
            need(true_upper<old_lower and row["ctmc_true_error_strictly_below_r4_saved_error"] and
                 row["ctmc_original_point_gate"],"strict_same_point_improvement",key)
            old_gates[str(row["r4_original_split_gate"])]+=1
            point_results.append(dict(case=key,time=str(t),grid=grid,
                ctMC_value_hex=point["value_hex"],ctmc_error_upper_exact=str(true_upper),
                numerical_error_upper_exact=str(error),r4_saved_error_lower_exact=str(old_lower),
                strict_ctmc_below_saved_r4=True,original_point_gate=True,
                r4_original_split_gate=row["r4_original_split_gate"]))
            entry=max_by_grid.setdefault(grid,{"true":(F(),None),"numeric":(F(),None),"r4":(F(),None)})
            for metric,bound in (("true",true_upper),("numeric",error),("r4",old_upper)):
                if bound>entry[metric][0]:entry[metric]=(bound,dict(case=key,time=str(t)))
    need(len(point_results)==36 and old_gates=={"True":21,"False":15},"original_36_point_outcomes")
    # Original lifetime/resource facts; these are receipt checks, not new provider queries.
    status=pub("ROG_STATUS.json")
    need(provenance["scientific_executions"]==1 and provenance["cloud_scientific_submissions"]==0,
         "single_original_rog_execution")
    need(status["job_id"]==provenance["science_job_id"]=="1a2cc41b94c-13a23-4981" and
         status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and
         status["terminal_publication_confirmed"] and not status["automatic_retry"],
         "original_rog_terminal")
    need(cw["child_attempts"]==cw["child_processes_started"]==cw["science_gate_writes"]==1 and
         cw["child_spawn_outcome"]=="popen_returned" and cw["child_termination_confirmed"] and
         not cw["child_launch_confirmed_absent"] and cw["child_returncode"]==0,
         "original_child_single_dispatch_reaped")
    need(cw["parent_limit_bytes"]==268435456 and cw["child_limit_bytes"]==1073741824 and
         cw["total_process_address_limit_bytes"]==pub_receipt["total_process_address_limit_bytes"]==
         provenance["total_address_limit_bytes"]==1342177280,"total_parent_child_memory_contract")
    resources=json.loads(outer["RESOURCE_LIMITS.json"])
    need(resources==cw["resource_limits"],"actual_resource_receipt_binding")
    need(resources["rlimit_as_actual"]==resources["rlimit_as_after"]==[2**30,2**30] and
         resources["affinity_actual"]==resources["affinity_after"]==[0] and
         resources["rounding_mode_before"]==resources["rounding_mode_after"]==0 and
         resources["set_before_numpy_import"] and not resources["numpy_already_loaded"] and
         resources["parent_death_signal_readback"]==resources["parent_death_signal_after"]==9,
         "actual_child_resource_and_rounding")
    need(cw["parent_resource_admitted"]["rlimit_as"]==[2**28,2**28] and
         cw["parent_resource_admitted"]["affinity"]==[0],"actual_parent_resources")
    need(d["science_seconds"]==provenance["science_seconds"]<=180 and
         receipt["total_seconds"]==provenance["science_including_inner_archive_seconds"]<=240 and
         provenance["science_seconds"]<=provenance["science_including_inner_archive_seconds"]<=
         provenance["child_seconds"]<=provenance["wrapper_seconds_through_archive"],
         "nested_timing_not_added")
    need(pub_receipt["conservative_parent_child_peak_sum_bytes"]==
         pub_receipt["owned_child_peak_rss_bytes"]+
         pub_receipt["parent_resource_final"]["memory"]["peak_rss_bytes"],"separate_peak_sum_identity")
    quarantine=pub("TOMAS_QUARANTINE.json")
    need(quarantine["state"]=="RECONCILIATION_REQUIRED" and quarantine["cloud_execution_stopped"] is False,
         "separate_unknown_owner_not_reclassified")
    need(original_review["passed"] and len(original_review["checks"])==9 and
         all(original_review["checks"].values()) and original_review["new_scientific_core_calls"]==0,
         "published_original_review_status")
    maxima={grid:{kind:dict(exact=str(value),approximate=float(value),**where)
        for kind,(value,where) in kinds.items()} for grid,kinds in max_by_grid.items()}
    return dict(schema="hepta.ctmc.independent-raw-audit.v1",accepted=True,
        original_ref=RESULT_REF,source_ref=SOURCE_REF,science_execution_id=SCIENCE_ID,
        archive=dict(bytes=len(raw),sha256=sha(raw),git_blob_sha=blob(raw)),
        outer_members=[dict(name=n,bytes=len(b),sha256=sha(b)) for n,b in sorted(outer.items())],
        inner_archive=dict(bytes=len(inner_raw),sha256=sha(inner_raw)),
        inner_members=[dict(name=n,bytes=len(b),sha256=sha(b)) for n,b in sorted(inner.items())],
        source_readback=source_identity,assertions=sum(checks.values()),
        assertions_by_group=dict(sorted(checks.items())),saved_arrays=array_info,
        checked_counts=dict(generators=6,generator_rows=generator_rows,weight_tables=24,
            stored_weight_terms=weight_terms,power_values_parsed=power_values,
            cdf_assemblies=cdf_count,saved_dot_terms=dot_terms,component_counts=component_count,
            reference_points=36,journal_events=4980,completed_scopes=2490),
        original_scientific_cost_counts=LIMITS,point_results=point_results,
        original_r4_split_gates=dict(passed=21,failed=15),maxima=maxima,
        original_execution=dict(provider="HeptaRuntime ROG CPU fallback",scientific_executions=1,
            cloud_scientific_submissions=0,child_reaped=True,total_address_limit_bytes=1342177280,
            science_seconds=provenance["science_seconds"],
            science_including_inner_archive_seconds=provenance["science_including_inner_archive_seconds"],
            wrapper_through_archive_seconds=provenance["wrapper_seconds_through_archive"],
            timing_is_nested=True,peak_rss_sum_is_not_simultaneous=True,
            independent_unknown_owner_remains_unknown=True),
        scope=dict(original_model_imports=0,new_generator_constructions=0,new_matrix_power_steps=0,
            new_trajectories=0,new_reference_or_financial_calls=0,new_provider_calls=0,
            saved_power_recurrences_recomputed=False,stored_dot_arithmetic_reconstructed=True,
            exponential_Taylor_seed_proof_reexecuted=False,original_R4_full_raw_reopened=False,
            R4_scope="Immutable exported dyadics and identical frozen reference intervals.",
            all_state_all_time_proof=False,
            newer_uniform_theory_and_runs="Separate fixed-cutoff status matrix; not inherited by R5."),
        review_elapsed_seconds=time.perf_counter()-started)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--source-readback",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=audit(args.archive,args.source_readback)
    result["checker_sha256"]=sha(Path(__file__).read_bytes())
    with args.output.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({k:result[k] for k in ("accepted","assertions","checked_counts","review_elapsed_seconds")},sort_keys=True))
if __name__=="__main__":main()
