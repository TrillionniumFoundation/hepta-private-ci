"""Evidence-only verification of the frozen scalar NDU and second-order delta."""
import argparse
import base64
from collections import Counter
import json
import lzma
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import (SCI, RES, HCSN, ENTRY, PUBLIC, EARLIER, ADDENDUM, RAW, OLD, NEW,
                     CHAIN_HEAD, EARLIER_SHA, PINS, blob, check, collect, desc, dump, sha)

ADJ = "max_adjoint_error_by_parameter"
FD = "max_five_point_difference_error_by_parameter"
PARAMETERS = ["initial_encoder","drift","diffusion","driver_u","driver_z","running_reward","terminal_scale"]
STEMS = ("second_order.py","second_order_stem.py","test_second_order.py")
GIT = "dcf21de7635ae7f295f87748bee040bc49f62bd5"
BLOBS = {"evidence.xz64":"165af75ab28956c0bfa0c71a0c94d8607912e68fecb09f4a69251d48ee142cbe",
         "sources.json":"12512cf18205198f04ea03521b31d9c033c5b46cfaef32fa7d3bc4ec477625d5"}


def expanded(b):
    return lzma.decompress(base64.b64decode(b.strip(),validate=True))


def inputs(source=False):
    raw = {k:(HERE/k).read_bytes() for k in BLOBS}
    for k,h in BLOBS.items():
        check(sha(raw[k])==h,"seal "+k)
    if source:
        for k,b in collect().items():
            check((expanded(b)==expanded(raw[k]) if k.endswith("xz64") else raw[k]==b), "original "+k)
    content = json.loads(expanded(raw["evidence.xz64"]))
    check(set(content)==set(PINS)|{SCI+n for n in RAW},"archive names")
    for k,h in PINS.items():
        check(sha(content[k].encode())==h,"original metadata "+k)
    return json.loads(raw["sources.json"]),content


def metadata(src, content):
    delta = json.loads(content["delta183.json"])
    check((delta["oldh"],delta["newh"],delta["total"])==(OLD,NEW,4)
          and len(set(delta["changes"]))==len(delta["changes"])==4
          and delta["changes"][-1]==NEW,"delta")
    before, after = [json.loads(content["mains"+v+".json"])["heads"] for v in ("178","183")]
    check(before==[[0,CHAIN_HEAD],[1,OLD]] and after==[[0,CHAIN_HEAD],[1,NEW]],"head positions")
    files = src["records"]
    check(len(delta["files"])==len(files)==22 and len({f["filename"] for f in delta["files"]})==22,
          "changed path count")
    for f in delta["files"]:
        name = f["filename"]
        check(f["status"]=="added" and files[name]["git"]==f["sha"],"git metadata "+name)
    for name in RAW:
        raw = content[SCI+name].encode()
        check(dict(**desc(raw),git=blob(raw))==files[SCI+name],"selected bytes "+name)
    check(content[SCI+"qualification_stderr.log"]=="","empty stderr")
    artifact = json.loads(content[SCI+"ARTIFACTS_SHA256.json"])
    check(artifact["source_base_sha"]==GIT,"declared base")
    listed = {SCI+k:v for k,v in artifact["files"].items()} | artifact["related_files"]
    check(len(artifact["files"])==13 and len(artifact["related_files"])==4 and len(listed)==17,
          "manifest counts")
    for name,info in listed.items():
        check({k:files[name][k] for k in ("sha256","bytes")}==info,"manifest pointer "+name)
    check(set(files)-set(listed)=={SCI+"ARTIFACTS_SHA256.json",
          HCSN+"SECOND_ORDER_PROFILE.md",*(HCSN+n for n in STEMS)},"outside manifest")
    check(src["proof_review_mentions"]==listed[RES+"GENERAL_NDU_SENSITIVITY_ZH.md"],"proof review")
    cross = json.loads(content["cross169/result.json"])
    check(cross["hepta"] not in (OLD,NEW) and cross["receiver"]!=CHAIN_HEAD and
          not cross["production"] and not cross["external_adoption"],"older development pair")
    syntax = src["python"]
    check(set(syntax)=={SCI+"affine_bsde.py",SCI+"qualify.py",*(HCSN+n for n in STEMS)},
          "five new python programs")
    test = syntax[HCSN+"test_second_order.py"]
    names = {n:l for n,l in test["definitions"].items() if n.startswith("test_")}
    check(len(names)==3 and test["calls"]["torch.autograd.gradgradcheck"]==[74]
          and test["calls"]["candidate.load_state_dict"]==[83],"HVP test definitions")
    check(all(not s.endswith(".step") for v in syntax.values() for s in v["calls"]),"optimizer call")
    return listed,dict(
        old=OLD,new=NEW,public_head_recorded=CHAIN_HEAD,declared_scientific_base=GIT,
        commits=4,added_paths=len(files),added_bytes=sum(x["bytes"] for x in files.values()),
        empty_blobs=[k for k,v in files.items() if v["bytes"]==0],
        by_directory={n:sum(k.startswith(n) for k in files)for n in (SCI,RES,HCSN)},
        data_files_checked_against_manifest=len(listed),
        raw_changed_files_in_packet=len(RAW),all_changed_files_require_source_mode=True,
        second_order_tests=names,second_order_native_receipts_in_delta=0,
        other_project_reference_only=src["external_profile_reference"],
        earlier_build_pair={k:cross[k] for k in ("hepta","receiver","fixture")},
        same_pair_build_attested=False)


def finite(v):
    return type(v) in (float,int) and math.isfinite(v)


def extrema(data,key,field,limit):
    # Two orthogonal summaries of an unarchived 108x7 absolute-error table.
    columns = data[key]
    check(len(columns)==7 and all(finite(x) and 0<=x<=limit for x in columns),key)
    rows = []
    for i,r in enumerate(data["cases"]):
        values = r[field]
        check(len(values)==2 and all(finite(x) and 0<=x<=limit for x in values),field)
        rows.extend((v,i,j)for j,v in enumerate(values))
    top = max(columns)
    check(len(rows)==108 and top==max(y[0] for y in rows),"marginal maxima")
    return dict(absolute_max=top,limit=limit,coordinates=[PARAMETERS[i] for i,v in enumerate(columns)
        if v==top],row_locations_zero_based=[[i,j] for v,i,j in rows if v==top],
        stored_input_maxima=len(rows),stored_parameter_maxima=len(columns),raw_error_cells_available=False)


def qualified(data,hashes):
    check(data["passed"] is True and data["source_sha256"]==hashes,"scientific source")
    check(data["input_law"]["raw_inputs"]==[-.8,.6] and data["input_law"]["probabilities"]==[.3,.7]
          and data["input_law"]["outer_aggregator"].startswith("Fixed linear expectation"),"fixed input")
    check(data["parameter_names"]==PARAMETERS and data["quadrature"]==
          dict(normal_order=48,time_order=32,deterministic=True),"parameter order")
    check(data["parameter_configurations"]==len(data["cases"])==54 and
          data["input_parameter_cases"]==108,"case count")
    keys = []
    for i,r in enumerate(data["cases"]):
        values = [*r["theta"],r["horizon"]]
        check(type(r["case"]) is int and r["case"]==i and len(values)==8
              and all(finite(v) for v in values),"row")
        keys.append(tuple(values))
        if i<48:
            bounds = [(.2,1.4),(-.3,.3),(.2,1.),(-.4,.4),(-.7,.7),(-.2,.3),(.5,1.2),(.2,1.5)]
            check(all(lo<=v<=hi for v,(lo,hi) in zip(values,bounds)),"ordinary configuration")
        else:
            check(values==[.8,.15,.7,[0.,1e-12,-1e-12][(i-48)//2],[0.,.6][i%2],.1,.9,1.3],
                  "edge order")
    check(len(set(keys))==54, "repeated configuration")
    linear = data["linear_input_average_max_error"]
    check(finite(linear) and 0<=linear<=2e-11,"linear input average")
    ab = data["negative_ablation"]
    a,b = ab["true_gradient"],ab["incorrect_gradient"]
    check(ab["raw_input"]==.6 and ab["theta"]==[.8,.15,.7,.2,.6,.1,.9] and ab["horizon"]==1.3
          and len(a)==len(b)==7 and all(finite(x) for x in a+b),"ablation vector")
    error = [abs(i-j) for i,j in zip(a,b)]
    check(max(error)==ab["maximum_error"]>=.05 and ab["beta_zero_difference"]==0,"ablation")
    check(data["alpha_zero_extension"]=="passed" and data["invalid_times_rejected"] is True
          and data["runtime"]["device"]=="cpu" and len(data["limitations"])==4,"declared checks")
    return dict(runtime=data["runtime"],unique_configurations=len(set(keys)),raw_inputs=2,
        coordinates_checked_per_method=108*len(PARAMETERS),
        adjoint=extrema(data,ADJ,"quadrature_errors_by_input",2e-11),
        finite_difference=extrema(data,FD,"finite_difference_errors_by_input",2e-8),
        reported_linear_average_max_error=linear,ablation_max=max(error),
        ablation_max_coordinate=PARAMETERS[error.index(max(error))],ablation_beta_zero=ab["beta_zero_difference"])


def differences(a,b,archived):
    env, science, numeric = [],[],[]
    def walk(x,y,path=""):
        check(type(x) is type(y),"comparison type "+path)
        if type(x) is dict:
            check(list(x)==list(y),"field order")
            for key in x:
                walk(x[key],y[key],path+"/"+key)
        elif type(x) is list:
            check(len(x)==len(y),"list length")
            for i,(v,w) in enumerate(zip(x,y)):
                walk(v,w,path+"/"+str(i))
        elif path.startswith("/runtime/") or path=="/elapsed_seconds":
            if x!=y:
                env.append(dict(path=path,local=x,colab=y,category="environment_or_elapsed"))
        elif type(x) in (float,int):
            check(finite(x) and finite(y),"finite numbers")
            numeric.append(path)
            if x!=y:
                science.append(dict(path=path,local=x,colab=y,absolute_difference=abs(x-y),
                                    within_tolerance=math.isclose(x,y,rel_tol=2e-12,abs_tol=2e-12)))
        else:
            check(x==y,"non-numeric change "+path)
    walk(a,b)
    check(archived["tolerance"]["absolute"]==archived["tolerance"]["relative"]==2e-12,"tolerance")
    check(archived["source_identity_equal"] is True and archived["all_scientific_differences_within_tolerance"] is True
          and all(x["within_tolerance"] for x in science),"comparison thresholds")
    check(science==archived["scientific_differences"] and env==archived["environment_differences"],
          "exact difference list")
    high = max(science,key=lambda r:r["absolute_difference"])
    check(len(science)==archived["scientific_numeric_difference_count"]==25 and len(numeric)==750
          and high["absolute_difference"]==archived["max_scientific_absolute_difference"],"difference summary")
    return dict(numeric_leaves_including_design_and_indices=len(numeric),unequal=len(science),
                outside_tolerance=0,largest=high,
                fields=dict(Counter(r["path"].split("/")[3 if r["path"].startswith("/cases/") else 1]
                                    for r in science)),environment_or_time=len(env))


def independent(local,review,stdout,source,listed):
    check(review["exit_code"]==0 and review["source_sha256"]==source and
          review["original_sources_unchanged"]=={k:True for k in source},"isolated review sources")
    check(review["log_sha256"]==listed[SCI+"independent_review.log"]["sha256"]
          and review["review_sha256"]==listed[SCI+"INDEPENDENT_REVIEW_ZH.md"]["sha256"],"review metadata")
    check(0<stdout["elapsed_seconds"]<review["elapsed_seconds"],"review duration")
    for k in ["passed","parameter_configurations","input_parameter_cases",ADJ,FD]:
        check(stdout[k]==local[k],"review printed fields")
    # Correspondence to the prior declared hash only. No generated candidate is saved.
    candidate = dict(local, elapsed_seconds=stdout["elapsed_seconds"])
    wire = (json.dumps(candidate, indent=2)+"\n").encode()
    prior = review["isolated_qualification"]
    check(prior["included_as_canonical_scientific_result"] is False and prior["sha256"]==sha(wire),
          "isolated digest correspondence")
    check(review["readme_review"]["sha256"]!=listed[SCI+"README_ZH.md"]["sha256"],"README rotation")
    return dict(exit=0,declared_sha256=prior["sha256"],matches_local_with_reported_elapsed=True,
                independent_result_raw_present=False,earlier_readme_raw_present=False,
                new_tasks=0,internal_seconds=stdout["elapsed_seconds"],outer_seconds=review["elapsed_seconds"])


def cloud(src,listed,info,report,stdout,sources):
    pub = src["public"]
    check(pub["provider"]=="colab" and pub["state"]=="COLLECTED" and pub["bundle_all_passed"] is True
          and pub["outcome"]["compute_succeeded"] is True and pub["outcome"]["provider_terminal_state"]=="succeeded"
          and pub["actual_spec"]["accelerator"]=="NONE" and pub["outcome"]["accelerator_requested"]=="cpu"
          and pub["phase_exit_codes"]==dict(plan=0,execute=0,collect=0)
          and pub["missing_expected_artifacts"]==[],"cloud status")
    step, = pub["qualification_steps"]
    check(step["entry"]==ENTRY and step["timed_out"] is False and step["exit_code"]==0 and
          step["missing_expected_files"]==[] and step["artifact"]=="general_ndu_sensitivity_results.zip",
          "cloud scientific step")
    for channel in ("stdout","stderr"):
        check(step[channel+"_sha256"]==listed[SCI+"qualification_"+channel+".log"]["sha256"],"science output")
    check({k:report[k]for k in ("passed","parameter_configurations","input_parameter_cases",ADJ,FD,
                               "elapsed_seconds")}==stdout,"cloud stdout content")
    check(report["runtime"]["python"]==pub["runtime"]["python"] and
          0<report["elapsed_seconds"]<step["elapsed_seconds"]<=pub["qualification_elapsed_seconds"]<=step["timeout_seconds"],
          "cloud recorded execution")
    check(pub["scientific_source_sha256"]=={"science_repo/"+SCI+k:h for k,h in sources.items()} and
          info["source_checks"]=={k:dict(**listed[SCI+k],archive_matches_local=True,receipt_matches=True)
                                  for k in sources},"scientific source binding")
    expected = {step["artifact"],"bundle_evidence.zip","bundle_receipt.json"}
    check(set(info["archive_checks"])==expected,"archive names")
    for name in expected:
        entry = pub["artifact_manifest"][name]
        check(info["archive_checks"][name]==dict(bytes=entry["size"],sha256=entry["sha256"],matches_receipt=True),
              "declared archive binding")
    check(info["qualification"]==dict(**listed[SCI+"qualification_colab.json"],passed=True,
          configurations=54,input_parameter_cases=108,coordinate_checks=756)
          and info["public_execution_receipt"]==dict(**listed[RES+PUBLIC],path=RES+PUBLIC)
          and info["counter_phase_addendum"]==dict(**listed[RES+ADDENDUM],path=RES+ADDENDUM)
          and info["local_cloud_comparison"]==listed[SCI+"LOCAL_COLAB_COMPARISON.json"],"cloud verification pointers")
    check(set(src["counters"])=={EARLIER,PUBLIC},"phase receipt names")
    result = {}
    for name,entry in src["counters"].items():
        a = entry["addendum"]
        original = entry["original"]
        h = EARLIER_SHA if name==EARLIER else listed[RES+PUBLIC]["sha256"]
        check(a["original_public_receipt_sha256"]==h and a["original_field_snapshot_phase"]=="allocate"
              and a["original_kernel_submit_attempts_field"]==original["kernel_submit_attempts"]==0
              and a["final_kernel_counter_source"]=="receipts.release.kernel_submit_attempts",
              "original receipt pairing")
        counter = a["phase_counters"]
        check(counter["allocate"]==dict(kernel_submit_attempts=0,owned_kernel=False,owned_runtime=True,
              phase="runtime_ready",runtime_submit_attempts=1)
              and counter["bind"]==dict(kernel_submit_attempts=1,owned_kernel=True,owned_runtime=True,
              phase="bound",runtime_submit_attempts=1)
              and counter["run"]==dict(submit_attempts=1)
              and counter["release"]==dict(kernel_submit_attempts=1,owned_kernel=True,owned_runtime=True,
                  phase="released",release_submit_attempts=1,runtime_submit_attempts=1)
              and a["final_kernel_submit_attempts"]==1
              and original==dict(kernel_submit_attempts=0,runtime_submit_attempts=1,release_phase="released",
                                 science_submit_attempts=1,release_submit_attempts=1),"phase correction")
        result[name] = dict(original_sha256=h,kernel_allocate=0,kernel_bind=1,kernel_release=1,science_run=1)
    return dict(phase_counters=result,additional_submissions_for_metadata=0,
                provider="colab",scientific_exit=0,science_stdout_bytes=listed[SCI+"qualification_stdout.log"]["bytes"],
                outer_stdout_bytes=pub["artifact_manifest"]["stdout"]["size"],archives_declared=len(expected),
                raw_archive_payloads_verified=0,recorded_qualifier_seconds=report["elapsed_seconds"],
                recorded_step_seconds=step["elapsed_seconds"],
                reported_phase_sum_seconds=math.fsum(pub["phase_elapsed_seconds"].values()))


def verify(source=False):
    src, raw = inputs(source)
    listed,scope = metadata(src,raw)
    def read(k):
        return json.loads(raw[SCI+k])
    source_ids = {n:listed[SCI+n]["sha256"] for n in ("qualify.py","affine_bsde.py")}
    a,b = read("qualification_local.json"),read("qualification_colab.json")
    c = read("LOCAL_COLAB_COMPARISON.json")
    check(c["local"]==listed[SCI+"qualification_local.json"] and c["colab"]==listed[SCI+"qualification_colab.json"],
          "two original identities")
    run = read("LOCAL_EXECUTION_RECEIPT.json")
    check(run["exit_code"]==0 and run["command"]==["python","-m",ENTRY] and run["passed"] is True and
          run["runtime"]==a["runtime"] and run["source_sha256"]==source_ids and
          run["internal_elapsed_seconds"]==a["elapsed_seconds"] and
          run["result"]==dict(**c["local"],path="qualification_local.json"), "local receipt")
    return dict(scope=scope, local=qualified(a,source_ids),colab=qualified(b,source_ids),
                comparison=differences(a,b,c),
                independent=independent(a,read("INDEPENDENT_REVIEW.json"),read("independent_review.log"),
                                        source_ids,listed),
                cloud=cloud(src,listed,read("CLOUD_VERIFICATION.json"),b,read("qualification_stdout.log"),source_ids),
                limits=a["limitations"],learner_optimizer_steps_in_qualification=0,
                natural_tasks_attested=0,integration_builds_for_new_delta_attested=0,
                proof_review_rechecked_as_formal_proof=False,adoption_attested=False,decision="HOLD")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",action="store_true")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    result = dump(verify(args.source))
    if args.check:
        check(result==(HERE/"verified.json").read_bytes(),"saved result mismatch")
        print("OK: 22 recorded blobs, 2 original qualifications, 25 differences in tolerance, HOLD",sha(result))
    else:
        sys.stdout.buffer.write(result)
