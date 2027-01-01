"""Recovery-identity saved-only recount; does not recreate the lost original review."""
import time
START = time.monotonic()
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import zipfile

MIB = 1024**2
KEY = "wsp-bd719729-representation48-fixed-head-once-v1"
AUDIT_KEY = "wsp-bd719729-representation48-saved-recovery-audit-once-v2"
ORIGINAL_AUDIT_SOURCE_SHA = "717a0b1cdf14679495f83ed65889fa651644d29dbcb9e50459fa27e564589258"
MISSING_REVIEW = {"bytes":62221,"sha256":"d164b6d0e47ba179563519df0af617afcc598eb0f3777d9fe54db4a71b647ddc"}
FIELDS = ("hcsn_parent","hcsn_mixed_sign_control","hcsn_nonnegative_residual",
          "ewma_parent","ewma_mixed_sign_control","ewma_nonnegative_residual")
ARMS = ("ORIGINAL_JOINT","ORIGINAL_INDEPENDENT","GAUSSIAN_MARGINAL_ONLY",
        "GAUSSIAN_INDEPENDENT","GAUSSIAN_JOINT_PUSHFORWARD")
CANONICAL = ("ORIGINAL_JOINT_MARGINAL","GAUSSIAN_JOINT_MARGINAL","LAST_OBSERVATION")
MARGINALS = CANONICAL[:2]
METHODS = tuple(f+"::"+a for f in FIELDS for a in ARMS)+CANONICAL
FAMILIES = ("markov_iid","markov_high_hazard")
SOURCE_SHA = "99ec5d7a994ba6016a0f2bdbb4ced449723cde285a7542ef207ea894d60ec3d3"
INPUT_SHA = "c0fe9faefdb4a8b1a0ce667fce109018ae0e28c5a6fbf75a07156e28e3e1e1aa"
RESULT_SHA = "96290d203306d1aa669a5f7d18f1a9b2e18845811d31001818db3d6ebf216476"
WORK = Counter()
CHECKS = []


def need(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate JSON key")
        out[k]=v
    return out


def load_json(raw):
    WORK["json_documents_decoded"] += 1
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def desc(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}


def wire(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),
                       allow_nan=False)+"\n").encode()


def rel(path):
    need(type(path) is str and 0<len(path)<=1024 and "\\" not in path,"bounded path")
    p=PurePosixPath(path)
    need(not p.is_absolute() and str(p)==path and all(x not in ("",".","..") for x in p.parts),
         "canonical relative archive path")
    return path


def rational(obj):
    need(type(obj) is dict and set(obj)=={"numerator","denominator"},"exact rational schema")
    n,d=obj["numerator"],obj["denominator"]
    need(type(n) is str and type(d) is str and 0<len(n)<=8192 and 0<len(d)<=8192,
         "bounded rational strings")
    a,b=int(n),int(d)
    need(b>0 and str(a)==n and str(b)==d,"canonical rational integers")
    value=Fraction(a,b)
    need(value.numerator==a and value.denominator==b,"canonical reduced rational")
    return value


def qwire(q):
    return {"numerator":str(q.numerator),"denominator":str(q.denominator)}


def exact_saved_float(value, *, nonnegative=False):
    need(type(value) is str and 0<len(value)<128,"bounded saved float.hex")
    x=float.fromhex(value)
    need(math.isfinite(x) and x.hex()==value,"canonical finite saved float.hex")
    if nonnegative:
        need(x>=0,"nonnegative saved float")
    WORK["saved_float_values_decoded"] += 1
    return x


def span(value):
    need(type(value) is dict and set(value)=={"lower_hex","upper_hex"},"outward interval schema")
    lo=exact_saved_float(value["lower_hex"])
    hi=exact_saved_float(value["upper_hex"])
    need(lo<=hi,"ordered saved interval")
    return Fraction.from_float(lo),Fraction.from_float(hi)


def check(ok, name):
    need(ok,name)
    CHECKS.append(name)


def read_file_bound(d, maximum=64*MIB):
    p=Path(d["path"])
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_size==d["bytes"]<=maximum,"bounded input file")
        with os.fdopen(fd,"rb",closefd=False) as f:
            raw=f.read(maximum+1)
        post=os.fstat(fd)
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==
             (post.st_dev,post.st_ino,post.st_size,post.st_mtime_ns),"stable file read")
        need(desc(raw)=={k:d[k] for k in ("bytes","sha256")},"bound file bytes")
        WORK["external_files_hashed"] += 1
        WORK["external_bytes_hashed"] += len(raw)
        return raw
    finally:
        os.close(fd)


class Archive:
    def __init__(self, descriptor):
        raw=read_file_bound(descriptor)
        import io
        self.z=zipfile.ZipFile(io.BytesIO(raw))
        self.inventory={}
        need(len(self.z.infolist())<=2048,"archive member count")
        total=0
        for item in self.z.infolist():
            need(not item.is_dir(),"only file members")
            name=rel(item.filename)
            need(name not in self.inventory,"unique archive members")
            mode=(item.external_attr>>16)&0xFFFF
            need(not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0,stat.S_IFREG),
                 "regular archive member")
            need(not item.flag_bits&1 and item.file_size<=8*MIB,"unencrypted bounded member")
            total+=item.file_size
            need(total<=64*MIB,"archive uncompressed bound")
            data=self.z.read(item)  # ZipFile independently verifies stored CRC.
            need(len(data)==item.file_size,"complete member")
            self.inventory[name]=desc(data)
            WORK["zip_members_crc_sha_verified"] += 1
            WORK["zip_member_bytes_hashed"] += len(data)
        self.total=total

    def read(self,path):
        path=rel(path)
        need(path in self.inventory,"requested member exists")
        raw=self.z.read(path)
        need(desc(raw)==self.inventory[path],"re-read archive identity")
        return raw

    def json(self,path):
        return load_json(self.read(path))

    def bound(self,path,d):
        need(self.inventory[path]=={k:d[k] for k in ("bytes","sha256")},"member binding")
        return self.read(path)


def contrasts():
    adjacent=[
        ("ORIGINAL_INDEPENDENT","ORIGINAL_JOINT","remove_original_association"),
        ("GAUSSIAN_MARGINAL_ONLY","ORIGINAL_INDEPENDENT","replace_sign_marginal"),
        ("GAUSSIAN_INDEPENDENT","GAUSSIAN_MARGINAL_ONLY","replace_hypothesis_mass"),
        ("GAUSSIAN_JOINT_PUSHFORWARD","GAUSSIAN_INDEPENDENT","restore_gaussian_association"),
        ("GAUSSIAN_JOINT_PUSHFORWARD","ORIGINAL_JOINT","complete_fixed_bridge")]
    values=[(f+"::"+a,f+"::"+b,role) for f in FIELDS for a,b,role in adjacent]
    values += [(stem+"_nonnegative_residual::"+a,stem+"_parent::"+a,
                "same_design_primary_vs_parent") for stem in ("hcsn","ewma") for a in ARMS]
    values += [(CANONICAL[1],CANONICAL[0],"canonical_current_Z"),
               (CANONICAL[0],CANONICAL[2],"old_marginal_vs_last"),
               (CANONICAL[1],CANONICAL[2],"gaussian_marginal_vs_last")]
    need(len(values)==43 and len({(a,b) for a,b,_ in values})==43,"fixed 43 comparisons")
    return values


def lines(archive,path,d):
    raw=archive.bound(path,d)
    parts=raw.splitlines(keepends=True)
    need(len(parts)==64 and all(x.endswith(b"\n") and len(x)<=65536 for x in parts),
         "64 bounded complete rows")
    need(d.get("rows")==64 and d.get("path")==PurePosixPath(path).name,"row descriptor")
    return tuple(load_json(x) for x in parts)

def verify_original_inputs(ar, package, input_freeze):
    roles=input_freeze["roles"]
    need(len(roles["mixed_inputs"])==2,"two original input files")
    out=[]
    for family_index,path in enumerate(roles["mixed_inputs"]):
        rows=ar.json(package+rel(path))
        need(type(rows) is list and len(rows)==32,"32 saved mixed rows")
        for local,row in enumerate(rows):
            pair,position=divmod(local,2)
            expected={"family":FAMILIES[family_index],"family_index":family_index,
                "pair":pair,"seed":202701030900000+10000*family_index+pair,
                "mirror":1 if position==0 else -1,
                "hazard_denominator":8 if family_index==0 else 4}
            need(set(row)==set(expected)|{"observations","latent_truth"},"mixed row fields")
            for key,value in expected.items():
                need(type(row[key]) is type(value) and row[key]==value,"fixed saved row role")
            for key in ("observations","latent_truth"):
                seq=row[key]
                need(type(seq) is list and len(seq)==64 and
                     all(type(x) is int and x in (-1,1) for x in seq),"binary saved sequences")
                WORK["original_"+key+"_values_read"]+=len(seq)
                if position:
                    need(all(x==-y for x,y in zip(seq,rows[local-1][key])),"dependent mirror")
            out.append({"label":row["latent_truth"][-1],"last":row["observations"][-1],
                "metadata":{"flow":len(out),"family":expected["family"],"family_index":family_index,
                    "pair":pair,"original_seed":expected["seed"],"mirror":expected["mirror"]}})
    need(len(out)==64 and len({x["metadata"]["original_seed"] for x in out})==32,
         "32 fixed independent-seed identities,64 dependent flows")
    return out


def verify_rows(predictions,evaluations,originals):
    correct={m:[] for m in METHODS}
    brier={m:[] for m in MARGINALS}
    nll={m:[] for m in MARGINALS}
    private_index=[]
    score_inventory=Counter()
    for i,(p,e,original) in enumerate(zip(predictions,evaluations,originals)):
        need(type(p) is dict and p.get("schema")=="hepta.representation48.prediction-row.v1"
             and type(p.get("flow")) is int and p["flow"]==i,"ordered prediction schema")
        need(p.get("observations_consumed")==64 and p.get("label_access") is False
             and p.get("new_weight_words")==0,"prediction boundary")
        need(type(e) is dict and e.get("schema")=="hepta.representation48.evaluation-row.v1"
             and type(e.get("flow")) is int and e["flow"]==i
             and e.get("prediction_flow")==i and e.get("new_blind_holdout") is False,
             "ordered evaluation schema")
        truth=e["terminal_label"]
        need(type(truth) is int and truth in (-1,1) and truth==original["label"],"original terminal label")
        need(e["evaluation_metadata"]==original["metadata"],"frozen pair and seed role")
        need(e.get("payoff_definition")=="one terminal correct-state payoff; zero other costs",
             "terminal payoff scope")
        need(set(p["scores"])==set(FIELDS) and set(p["canonical_actions"])==set(CANONICAL)
             and set(p["canonical_probabilities"])==set(MARGINALS)
             and set(e["payoffs"])==set(METHODS)
             and set(e["proper_scores"])==set(MARGINALS),"complete fixed method inventory")
        actions={}
        for field in FIELDS:
            need(set(p["scores"][field])==set(ARMS),"five designs in each fixed field")
            observed_bits=[]
            for arm in ARMS:
                v=p["scores"][field][arm]
                x=exact_saved_float(v["actual_score_hex"])
                action=v["action"]
                need(type(action) is int and action==(1 if x>0 else -1),"strict score action")
                need(v.get("uniform_backend_error_bound") is False,"pointwise only error")
                il,iu=span(v["ideal_score"])
                el,eu=span(v["pointwise_total_error"])
                need(0<=el<=eu,"nonnegative saved pointwise error interval")
                ax=Fraction.from_float(x)
                distance_min=max(il-ax,ax-iu,Fraction(0))
                distance_max=max(abs(il-ax),abs(iu-ax))
                need(eu>=distance_min and el<=distance_max,
                     "saved ideal and error intervals mutually consistent")
                actions[field+"::"+arm]=action
                observed_bits.append(v["actual_score_hex"])
                score_inventory[field]+=1
                WORK["saved_score_action_checks"]+=1
            if field.endswith("_parent"):
                need(len(set(observed_bits))==1,"zero-posterior parent bitwise negative control")
                WORK["parent_five_design_bitwise_checks"]+=1
        for method in CANONICAL:
            action=p["canonical_actions"][method]
            need(type(action) is int and action in (-1,1),"canonical action")
            actions[method]=action
        need(actions["LAST_OBSERVATION"]==original["last"],"saved last observation baseline")
        for method in METHODS:
            observed=e["payoffs"][method]
            want=int(actions[method]==truth)
            need(type(observed) is int and observed in (0,1) and observed==want,"individual payoff identity")
            correct[method].append(want)
            WORK["individual_payoffs_recounted"]+=1
        for method in MARGINALS:
            pplus=rational(p["canonical_probabilities"][method])
            need(0<pplus<1 and actions[method]==(1 if pplus>Fraction(1,2) else -1),
                 "exact marginal threshold")
            expected=(pplus-int(truth==1))**2
            actual=rational(e["proper_scores"][method]["brier_exact"])
            need(actual==expected,"individual exact Brier from saved p and label")
            brier[method].append(actual)
            nll[method].append(exact_saved_float(e["proper_scores"][method]["nll_hex"],nonnegative=True))
            WORK["saved_nll_values_checked_not_recomputed"]+=1
            WORK["individual_exact_brier_recounts"]+=1
        # Hash-only row review index; labels/actions remain in original private records.
        private_index.append({"flow":i,"family":original["metadata"]["family"],
            "pair":original["metadata"]["pair"],"all_33_payoffs_match":True,
            "all_30_score_actions_match":True,"both_exact_brier_match":True,
            "saved_nll_values_only":True})
    need(WORK["saved_score_action_checks"]==1920 and WORK["individual_payoffs_recounted"]==2112
         and WORK["individual_exact_brier_recounts"]==128,"complete row audit counts")
    return correct,brier,nll,private_index


def compare_aggregates(evaluation,correct,brier,nll):
    need(evaluation["schema"]=="hepta.representation48.terminal-evaluation.v1"
         and evaluation.get("exploratory") is True and evaluation.get("new_blind_holdout") is False
         and tuple(evaluation["methods"])==METHODS,"evaluation method schema")
    for key in ("financial_or_stop_control_claim","quality_adoption","beta_or_delta_selected"):
        need(evaluation.get(key) is False,"unchanged objective/adoption scope")
    for key in ("numerical_NDU_evaluations","random_calls","model_calls","field_updates"):
        need(type(evaluation.get(key)) is int and evaluation[key]==0,"zero new evaluation activity")
    need(set(evaluation["families"])==set(FAMILIES),"two fixed families")
    report={}
    for group,family in enumerate(FAMILIES):
        target=evaluation["families"][family]
        need(target.get("independent_seed_pairs")==16 and target.get("dependent_flows")==32
             and target.get("confidence_intervals_computed") is False
             and target.get("significance_claim") is False,"pair unit/no inferential upgrade")
        need(set(target["methods"])==set(METHODS) and set(target["proper_scores"])==set(MARGINALS),
             "complete family methods")
        start,end=group*32,(group+1)*32
        method_report={}
        for method in METHODS:
            hits=sum(correct[method][start:end])
            m=Fraction(hits,32)
            saved=target["methods"][method]
            need(type(saved["correct"]) is int and saved["correct"]==hits and saved["flows"]==32,
                 "family correct count")
            need(rational(saved["mean_G"])==m and rational(saved["second_moment_G"])==m
                 and rational(saved["variance_G"])==m*(1-m)
                 and saved.get("population_moments_claimed") is False,"exact empirical moments")
            method_report[method]={"correct":hits,"flows":32,"mean_G":qwire(m),
                "variance_G":qwire(m*(1-m))}
            WORK["family_method_aggregate_recounts"]+=1
        proper_report={}
        for method in MARGINALS:
            mean_b=sum(brier[method][start:end],Fraction(0))/32
            # Each saved binary64 log is exact as a rational here; no logarithm call.
            mean_n=sum((Fraction.from_float(x) for x in nll[method][start:end]),Fraction(0))/32
            saved=target["proper_scores"][method]
            need(rational(saved["terminal_brier_exact"])==mean_b,"exact aggregate Brier")
            observed=saved["terminal_nll_mean"]
            need(type(observed) is float and math.isfinite(observed)
                 and observed.hex()==float(mean_n).hex(),"once-rounded mean of saved NLL values")
            proper_report[method]={"terminal_brier_exact":qwire(mean_b),
                "terminal_brier_decimal":float(mean_b),"terminal_nll_mean":observed,
                "nll_checked_from_saved_values_only":True}
        comparison_report={}
        specs=contrasts()
        need(set(target["comparisons"])=={a+"__vs__"+b for a,b,_ in specs},"all43 contrasts")
        for first,second,role in specs:
            a,b=correct[first][start:end],correct[second][start:end]
            difference=[x-y for x,y in zip(a,b)]
            nums=[difference[k]+difference[k+1] for k in range(0,32,2)]
            repairs=difference.count(1)
            regressions=difference.count(-1)
            key=first+"__vs__"+second
            saved=target["comparisons"][key]
            need(saved["role"]==role and type(saved["repairs"]) is int and saved["repairs"]==repairs
                 and type(saved["regressions"]) is int and saved["regressions"]==regressions
                 and type(saved["each_pair_denominator"]) is int and saved["each_pair_denominator"]==2,
                 "paired contrast roles and repairs")
            need(type(saved["paired_delta_numerators"]) is list
                 and all(type(x) is int for x in saved["paired_delta_numerators"])
                 and saved["paired_delta_numerators"]==nums
                 and rational(saved["mean_delta"])==Fraction(sum(difference),32),
                 "16 pair differences and exact mean")
            need(sum(nums)==repairs-regressions,"paired identity")
            comparison_report[key]={"role":role,"repairs":repairs,"regressions":regressions,
                "paired_delta_numerators":nums,"each_pair_denominator":2,
                "mean_delta":qwire(Fraction(sum(difference),32)),
                "delta_percentage_points":100*(repairs-regressions)/32}
            WORK["paired_contrasts_recounted"]+=1
        report[family]={"independent_seed_pairs":16,"dependent_flows":32,
            "methods":method_report,"proper_scores":proper_report,"comparisons":comparison_report,
            "confidence_intervals_computed":False,"significance_claim":False}
    need(WORK["paired_contrasts_recounted"]==86,"all86 paired comparisons")
    return report

def verify_provenance(ar,cfg):
    package=cfg["package_prefix"]
    actual=cfg["actual_prefix"]
    need(type(package) is str and package.endswith("/") and
         type(actual) is str and actual==package+"actual_once/","explicit package/actual prefix")
    rel(package[:-1]); rel(actual[:-1])
    docs=cfg["documents"]
    required={"result","worker_terminal","owner_terminal","prediction_seal","evidence_manifest",
              "actual_runtime","input_role_receipt","source_freeze","input_freeze",
              "runtime_admission","execution_config","final_review","science_intent"}
    need(set(docs)==required,"complete typed document role map")
    values={role:ar.json(path) for role,path in docs.items()}
    d={role:ar.inventory[path] for role,path in docs.items()}
    need(d["result"]=={"bytes":72322,"sha256":RESULT_SHA},"root-observed original RESULT identity")
    need(d["source_freeze"]["sha256"]==SOURCE_SHA and d["input_freeze"]["sha256"]==INPUT_SHA,
         "original r3 source and selected inputs")
    sf,inf=values["source_freeze"],values["input_freeze"]
    need(sf.get("schema")=="hepta.representation48.source-freeze.v1"
         and inf.get("schema")=="hepta.representation48.input-freeze.v1"
         and sf.get("execution_id")==inf.get("execution_id")==KEY,"source/input schemas")
    for name,freeze,expected in (("source",sf,58),("selected_input",inf,70)):
        entries=freeze["files"]
        need(type(entries) is list and len(entries)==expected
             and len({row["path"] for row in entries})==expected,"complete frozen inventory")
        for row in entries:
            ar.bound(package+rel(row["path"]),row)
            WORK[name+"_bound_files_hashed"]+=1
            WORK[name+"_bound_bytes_hashed"]+=row["bytes"]
    need(not {x["path"] for x in sf["files"]}&{x["path"] for x in inf["files"]},
         "separate source/selected inputs")
    result=values["result"]
    need(result.get("schema")=="hepta.representation48.result.v1"
         and result.get("execution_id")==KEY and result.get("completed") is True
         and result.get("status")=="completed_diagnostic","original completed result")
    for key in ("quality_adoption","new_blind_holdout","financial_or_continuation_value_claim",
                "scalar_operations_exhaustively_counted"):
        need(result.get(key) is False,"original limited scope")
    need(result.get("exploratory") is True
         and result.get("original_saved_gaussian_cost_not_included_in_this_worker") is True,
         "historical state cost/exposure retained")
    need(result.get("explicit_terminal_labels")==64 and result.get("explicit_method_payoffs")==2112,
         "explicit row inventory")
    for key in ("new_parameter_words","new_samples","new_algorithm_rng_calls"):
        need(type(result.get(key)) is int and result[key]==0,"no new weights/sample/algorithmRNG")
    bindings={k:d[v] for k,v in (
        ("config","execution_config"),("source_freeze","source_freeze"),("input_freeze","input_freeze"),
        ("runtime_admission","runtime_admission"),("final_review","final_review"))}
    need(result["bindings"]==bindings,"result immutable bindings")
    owner,worker=values["owner_terminal"],values["worker_terminal"]
    need(owner["schema"]=="hepta.representation48.owner-terminal.v1"
         and owner["execution_id"]==KEY and owner["status"]=="completed_diagnostic"
         and owner["bindings"]==bindings and owner.get("production_adoption") is False,"owner result")
    need(worker["schema"]=="hepta.representation48.worker-terminal.v1"
         and worker["execution_id"]==KEY and worker["intended_exit_code"]==0
         and worker["complete_scientific_result"] is True
         and worker["phase"]=="postcheck" and worker["counts"]==result["counters"]
         and 0<=worker["elapsed"]<60,"worker terminal consistent")
    physical=owner["physical"]
    need(physical["worker_submissions"]==1 and physical["worker_return_observed_WNOWAIT"] is True
         and physical["direct_child_reaped"] is True
         and physical["same_group_descendants_cleanup_requested_before_reap"] is True
         and physical["returncode"]==0 and physical["automatic_retry"] is False,
         "one child,WNOWAIT,cleanup then reap,true child exit")
    need(physical["WNOWAIT_status"]=={"si_code":1,"si_status":0}
         and 0<=physical["worker_elapsed_until_exit_observation"]<60
         and physical["worker_elapsed_until_exit_observation"]==
             physical["WNOWAIT_observed_monotonic"]-physical["spawn_monotonic"],
         "observed worker exit within deadline")
    need(physical["worker_absolute_deadline"]==physical["spawn_monotonic"]+60
         and 0<=owner["elapsed_before_terminal_write"]<84,"owner/worker absolute limit")
    need(physical["result"]==d["result"] and physical["worker_terminal"]==d["worker_terminal"],
         "owner binds raw worker outputs")
    for key,name in (("stdout","worker.stdout"),("stderr","worker.stderr")):
        observed=ar.inventory[actual+name]["bytes"]
        need(physical["worker_log_bytes_after_reap"][key]==observed<=MIB,"post-reap log bound")
    manifest=values["evidence_manifest"]
    need(manifest["schema"]=="hepta.representation48.evidence-manifest.v1","typed evidence manifest")
    records=manifest["files"]
    needed={actual+rel(row["path"]) for row in records}
    need(len(needed)==len(records),"unique evidence inventory")
    for row in records:
        ar.bound(actual+row["path"],row)
    actual_members={path for path in ar.inventory if path.startswith(actual)}
    need(actual_members==needed|{docs["evidence_manifest"],docs["owner_terminal"]},
         "all original actual members including manifest and terminal")
    actual_bytes=sum(ar.inventory[path]["bytes"] for path in actual_members)
    need(len(actual_members)<=256 and actual_bytes<=8*MIB
         and all(ar.inventory[path]["bytes"]<=4*MIB for path in actual_members),"final evidence caps")
    config,review,env=values["execution_config"],values["final_review"],values["runtime_admission"]
    need(config["schema"]=="hepta.representation48.execution-config.v1"
         and config["execution_id"]==config["science_key"]==KEY and config["automatic_retry"] is False,
         "original execution config")
    for key,role in (("source_freeze_sha256","source_freeze"),("input_freeze_sha256","input_freeze"),
                     ("runtime_admission_sha256","runtime_admission"),("review_sha256","final_review")):
        need(config[key]==d[role]["sha256"],"config digest binding")
    need(review["schema"]=="hepta.representation48.final-source-review.v1"
         and review["execution_id"]==KEY and review["source_review_pass"] is True
         and review["scientific_execution_admitted"] is True,"root final source admission")
    for key,role in (("source_freeze_sha256","source_freeze"),("input_freeze_sha256","input_freeze"),
                     ("runtime_admission_sha256","runtime_admission")):
        need(review[key]==d[role]["sha256"],"review digest binding")
    need(env["schema"]=="hepta.representation48.runtime-admission.v1" and env["qualified"] is True
         and env["task_model_calls"]==0 and env["runtime"]["distribution_versions"]["numpy"]=="2.3.5",
         "actual runtime admission")
    runtime_files=env["runtime"]["runtime_files"]
    need(len({x["path"] for x in runtime_files})==len(runtime_files),"unique runtime descriptors")
    runtime_check={"files":len(runtime_files),"bytes":sum(x["bytes"] for x in runtime_files),
                   "all_hashes_equal":True}
    observed_runtime=values["actual_runtime"]
    need(observed_runtime["interpreter"]==env["runtime"]["interpreter"]
         and observed_runtime["runtime_file_check"]==runtime_check
         and observed_runtime["scipy_version_metadata"]==env["runtime"]["distribution_versions"]["scipy"]
         and observed_runtime["numerical_libraries_imported_by_this_check"] is False,
         "saved runtime precheck")
    need(result["counters"]["setup"]["runtime_file_postcheck"]==runtime_check,"saved runtime postcheck")
    intent=values["science_intent"]
    need(intent["schema"]=="hepta.representation48.owner-intent.v1" and intent["execution_id"]==KEY
         and intent["bindings"]==bindings and intent["automatic_retry"] is False
         and intent["worker_submissions_maximum"]==1 and intent["production_adoption"] is False,
         "one-shot intent binding")
    need(intent["resources"]==config["resources"],"resources preserved")
    seal=values["prediction_seal"]
    need(seal["schema"]=="hepta.representation48.prediction-seal.v1" and seal["execution_id"]==KEY
         and seal["source_freeze_sha256"]==SOURCE_SHA and seal["input_freeze_sha256"]==INPUT_SHA
         and seal["prediction_rows"]==result["prediction_rows"]
         and seal["evaluation_started"] is False
         and seal["old_mixed_labels_were_read_by_role_split"] is True
         and seal["new_blind_holdout"] is False
         and seal["completed_prediction_calls"]==result["counters"]["prediction"]
         and seal["cell_identities"]==result["cell_identities"],"typed durable prediction seal")
    need(result["prediction_seal"]==d["prediction_seal"],"result binds original prediction seal")
    ppath=actual+"science/"+result["prediction_rows"]["path"]
    epath=actual+"science/"+result["evaluation_rows"]["path"]
    predictions=lines(ar,ppath,result["prediction_rows"])
    evaluations=lines(ar,epath,result["evaluation_rows"])
    return values,predictions,evaluations,{
        "actual_files":len(actual_members),"actual_bytes":actual_bytes,
        "source_files":len(sf["files"]),"input_files":len(inf["files"]),
        "runtime_file_count":len(runtime_files),"runtime_bound_bytes":runtime_check["bytes"],
        "runtime_versions":env["runtime"]["distribution_versions"],
        "runtime_boundary":"saved observations of the frozen listed files; not a complete OS/runtime image",
        "worker_exit_observed_seconds":physical["worker_elapsed_until_exit_observation"],
        "worker_reported_seconds":worker["elapsed"],
        "owner_preterminal_seconds":owner["elapsed_before_terminal_write"],
        "worker_rusage_after_reap":physical["worker_rusage_after_reap"]}

def verify_counts(values):
    result=values["result"]
    counts=result["counters"]
    need(set(counts)=={"setup","split","loader","prediction","evaluation"},"complete counter groups")
    expected_prediction={"node_bin_map":1,"core_initial":128,"core_step":8320,
        "observation_bank_construct":64,"observation_bank_observe":4096,"observation_bank_terminal":64,
        "old_bayes_forecast":4096,"old_bayes_observe":4096,"old_bayes_latent_score":64,
        "expert_gate_forecast":4096,"expert_gate_observe":4096,"original_joint":64,
        "gaussian_pushforward":64,"five_designs":64,"ideal_fixed_head_interval":384,
        "original_C_score":1920,"pointwise_readout_error":1920,"primary_association_identity":640,
        "complete_prediction_row_write":64}
    p=counts["prediction"]
    need(p["started"] is True and p["completed"] is True and p["rows_completed"]==64
         and set(p["calls"])==set(expected_prediction),"completed prediction interface ledger")
    for name,n in expected_prediction.items():
        observed=p["calls"][name]
        need(set(observed)=={"entered","completed","raised"} and
             all(type(x) is int for x in observed.values()) and
             observed=={"entered":n,"completed":n,"raised":0},"prediction call count")
    need(p["successful_control_flow_inferred"]=={
        "original_features_calls":128,"original_old_bayes_hypothesis_updates":49152,
        "logical_F64_readout_row_dots":3840,"scalar_operations_exhaustively_counted":False},
        "inferred counts separately marked")
    for key in ("new_gaussian_steps","new_direct_steps","new_rng_calls",
                "new_samples","new_seed_choices","parameter_updates"):
        need(type(p[key]) is int and p[key]==0,"no new sampling/parameter work")
    expected_split={"mixed_json_objects_decoded":64,"original_observation_values_read":4096,
        "original_latent_values_read":4096,"emitted_terminal_labels":64,"new_labels":0,
        "new_samples":0,"rng_calls":0}
    need(counts["split"]==expected_split,"mixed input exposure count")
    role=values["input_role_receipt"]
    need(role["schema"]=="hepta.representation48.input-role-receipt.v1"
         and role["counters"]==expected_split and role["new_blind_holdout"] is False,"role split receipt")
    setup=counts["setup"]
    for key in ("original_C_load_fields_entered","original_C_load_fields_returned",
                "original_CLOCK_load_cells_entered","original_CLOCK_load_cells_returned"):
        need(type(setup[key]) is int and setup[key]==1,"original loader API count")
    need(setup["successful_control_flow_inferred"]=={
        "field_npz_loads":3,"field_arrays_decoded":8,"field_F32_words":768,"Stem_loads":2,
        "cell_tensor_scalar_decodes_not_exhaustively_instrumented":True,
        "library_import_internal_rng_not_exhaustively_instrumented":True},"loader scope")
    l=counts["loader"]
    need(l["started"] is True and l["completed"] is True,"complete saved-state load")
    expected_loader={"rule_calls_entered":2,"rule_calls_completed":2,"frames_entered":64,
        "frames_completed":64,"F64_mass_values_decoded":139392,"rule_F64_literals_inferred_on_success":132,
        "Gaussian_constructors":0,"Gaussian_steps":0,"direct_steps":0}
    for key,n in expected_loader.items():
        need(type(l[key]) is int and l[key]==n,"saved Gaussian/rule load count")
    e=counts["evaluation"]
    expected_eval={"label_rows_entered":64,"evaluation_rows_written":64,
        "payoff_assignments_completed":2112,"proper_score_rows_completed":128,
        "math_log_entered":128,"math_log_completed":128,"paired_comparisons_completed":86}
    need(e["started"] is True and e["completed"] is True,"completed evaluation")
    for key,n in expected_eval.items():
        need(type(e[key]) is int and e[key]==n,"evaluation counter")
    need(result["evaluation"]["counters"]==e,"inner/outer evaluation counters match")
    return {"original_scientific_calls":expected_prediction,"original_evaluation_calls":expected_eval,
        "original_loader_calls":expected_loader,"original_split":expected_split,
        "auditor_replayed_original_scientific_calls":0,
        "instrumentation_scope":"original interface entered/completed/raised plus explicitly inferred counts; not all internal scalar/library operations"}


def pointer(value,path):
    for key in path:
        need((type(value) is dict and type(key) is str and key in value) or
             (type(value) is list and type(key) is int and 0<=key<len(value)),"explicit JSON pointer")
        value=value[key]
    return value


def verify_external(cfg,archive,provenance):
    external=cfg["external_terminal"]
    raw=read_file_bound(external["file"])
    root_observation=load_json(raw)
    terminal=pointer(root_observation,external["object_path"])
    mapping=external["field_names"]
    expected={"job_id":"1a2d25f0706-5600-16e5","state":"succeeded","exit_code":0,
        "output_complete":True,"output_durable":True,"terminal_publication_confirmed":True,
        "timed_out":False}
    need(set(mapping)==set(expected),"required real terminal fields mapped")
    for key,value in expected.items():
        observed=pointer(terminal,mapping[key])
        need(type(observed) is type(value) and observed==value,"saved authoritative terminal "+key)
    stdout_raw=read_file_bound(cfg["owner_stdout"]["file"],4*MIB)
    need(root_observation["scientific_stdout"]["text"].encode()==stdout_raw
         and root_observation["scientific_stdout"]["bytes"]==len(stdout_raw)
         and root_observation["scientific_stdout"]["sha256"]==sha(stdout_raw),
         "Root-retained original stdout matches separate raw file")
    need(root_observation["scientific_dispatches"]==1
         and root_observation["raw_provider_replies_retained_by_root"] is True,
         "one original scientific dispatch with retained authority layer")
    archive_observed=root_observation["archive_result"]["archive"]
    need({k:archive_observed[k] for k in ("bytes","sha256")}==
         {k:cfg["archive"][k] for k in ("bytes","sha256")},"Root archive identity")
    records=[load_json(line) for line in stdout_raw.decode("utf-8").splitlines() if line.strip()]
    observed=[x for x in records if type(x) is dict and
              x.get("schema")=="hepta.representation48.owner-exit-observation.v1"]
    need(len(observed)==1,"one actual owner stdout observation")
    exit_observed=observed[0]
    need(exit_observed["execution_id"]==KEY and exit_observed["status"]=="completed_diagnostic"
         and type(exit_observed["intended_exit"]) is int and exit_observed["intended_exit"]==0
         and 0<=exit_observed["elapsed"]<84
         and exit_observed["evidence_files"]==provenance["actual_files"]
         and exit_observed["evidence_bytes"]==provenance["actual_bytes"],"owner post-fsync stdout")
    return {"job_id":expected["job_id"],"real_process_terminal_fields":expected,
        "external_terminal_file":desc(raw),"owner_stdout_file":desc(stdout_raw),
        "owner_elapsed_after_fsync_seconds":exit_observed["elapsed"],
        "owner_stdout_intended_exit_is_not_external_exit":True,
        "evidence_layer":external["evidence_layer"],"no_new_H_status_query_by_auditor":True,
        "cancelled_field_not_in_retained_projection":True,
        "packaging_failure_preserved":root_observation["archive_packaging_failure_preserved"]}


def create(path,raw):
    p=Path(path)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            need(f.write(raw)==len(raw),"complete audit output")
            f.flush();os.fsync(f.fileno())
    finally:
        os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--admission",required=True)
    parser.add_argument("--admission-sha256",required=True)
    args=parser.parse_args()
    def stop(*unused):raise TimeoutError("saved-only auditor wall/CPU bound")
    signal.signal(signal.SIGALRM,stop); signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+30-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(20,22))
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0)); resource.setrlimit(resource.RLIMIT_FSIZE,(8*MIB,8*MIB))
    need(sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode,
         "isolated no-site no-pyc audit")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    admission_path=Path(args.admission)
    need(admission_path.is_absolute() and admission_path.is_file(),"admission path")
    raw=admission_path.read_bytes()
    need(len(raw)<=65536 and sha(raw)==args.admission_sha256,"frozen audit admission")
    cfg=load_json(raw)
    need(cfg["schema"]=="hepta.representation48.saved-only-audit-inputs.v2"
         and cfg["audit_execution_id"]==AUDIT_KEY
         and cfg["original_audit_source_sha256"]==ORIGINAL_AUDIT_SOURCE_SHA
         and cfg["old_review_state"]=="MISSING_ORIGINAL_BYTES"
         and cfg["missing_original_review"]==MISSING_REVIEW
         and cfg["scientific_execution_admitted"] is False
         and cfg["audit_source_sha256"]==sha(Path(__file__).read_bytes()),"audit-only exact source")
    protocol=read_file_bound(cfg["protocol"],65536)
    out=Path(cfg["output_root"])
    need(out.is_absolute() and not out.exists(),"fresh one-shot local audit")
    out.mkdir(mode=0o700)
    create(out/"AUDIT_INTENT.json",wire({"schema":"hepta.representation48.saved-audit-intent.v2",
         "audit_execution_id":AUDIT_KEY,"old_review_state":"MISSING_ORIGINAL_BYTES",
         "missing_original_review":MISSING_REVIEW,
        "admission":desc(raw),"source_sha256":cfg["audit_source_sha256"],"protocol":desc(protocol),
        "wall_seconds":30,"cpu_seconds":[20,22],"memory_bytes":256*MIB,
        "new_scientific_execution":False,"automatic_retry":False}))
    status=1
    try:
        ar=Archive(cfg["archive"])
        values,predictions,evaluations,provenance=verify_provenance(ar,cfg)
        counts=verify_counts(values)
        originals=verify_original_inputs(ar,cfg["package_prefix"],values["input_freeze"])
        correct,brier,nll,row_index=verify_rows(predictions,evaluations,originals)
        aggregates=compare_aggregates(values["result"]["evaluation"],correct,brier,nll)
        external=verify_external(cfg,ar,provenance)
        need(not any(name.split(".")[0] in
            {"numpy","scipy","torch","jax","tensorflow","random","hepta","heptaruntime"}
            for name in sys.modules),"no numerical/task/RNG library import")
        report={"schema":"hepta.representation48.saved-only-recovery-review.v2",
             "audit_execution_id":AUDIT_KEY,"repeat_saved_data_recount":True,
             "old_review_state":"MISSING_ORIGINAL_BYTES","missing_original_review":MISSING_REVIEW,
             "original_audit_source_sha256":ORIGINAL_AUDIT_SOURCE_SHA,
             "recovered_old_review_or_repeated_original_science":False,
            "review_pass":True,"scientific_execution_admitted":False,
            "original_science_completed":True,"original_quality_adoption":False,
            "original_result":ar.inventory[cfg["documents"]["result"]],
            "original_archive":{k:cfg["archive"][k] for k in ("bytes","sha256")},
            "source_freeze_sha256":SOURCE_SHA,"input_freeze_sha256":INPUT_SHA,
            "audit_admission":desc(raw),"audit_source_sha256":cfg["audit_source_sha256"],
            "archive_members":len(ar.inventory),"archive_uncompressed_bytes":ar.total,
            "provenance":provenance,"external_execution":external,"original_counts":counts,
            "independent_saved_recounts":dict(WORK),"families":aggregates,
            "prediction_before_evaluation":{
                "original_prediction_rows_hash_bound_by_seal_and_result":True,
                "complete_seal_evaluation_started_false":True,
                "basis":"frozen worker source and successful typed control-flow receipts; fsync/readback before evaluator entry",
                "independent_physical_timestamp_proof_claimed":False,
                "all_old_mixed_latent_values_decoded_before_prediction":True,
                "OS_information_isolation_claimed":False},
            "numeric_scope":{"score_values_and_actions_compared":1920,"score_function_reexecutions":0,
                "payoff_recounts":2112,"exact_Brier_recounts":128,
                "saved_NLL_values_reaggregated":128,"new_logarithm_calls":0,
                "independent_libm_NLL_error_bound_claimed":False,
                "pair_contrasts_recounted":86,"independent_units":32,"dependent_flows":64},
            "limits":["already exposed diagnostic streams,not a new blind holdout",
                "terminal binary-Z payoff only; no actual financial PnL or continuation control",
                "no new confidence intervals,bootstrap,significance test,hyperparameter selection or candidates",
                "Gaussian historical state-generation cost remains outside this worker",
                "stored pointwise intervals are consistency-checked,not a whole-domain backend proof",
                "runtime descriptors are saved before/after observations,not an exhaustive OS closure"],
            "new_activity":{"models":0,"scorers":0,"filters":0,"oracles":0,"RNG":0,
                            "solvers":0,"fit":0,"parameter_edits":0,"SDK_native":0,"H_processes":0},
            "wall_before_publication":time.monotonic()-START}
        create(out/"ROW_RECOUNT_INDEX.private.json",wire(row_index))
        create(out/"INDEPENDENT_SAVED_RECOUNT_REVIEW.v2.json",wire(report))
        status=0
    except BaseException as exc:
        create(out/"FAILURE.private.json",wire({"schema":"hepta.representation48.saved-audit-failure.v2",
            "audit_execution_id":AUDIT_KEY,"old_review_state":"MISSING_ORIGINAL_BYTES",
            "error_type":type(exc).__name__,"message":str(exc)[:4096],"counts":dict(WORK),
            "elapsed":time.monotonic()-START,"automatic_retry":False,
            "scientific_execution_performed":0}))
        raise
    finally:
        print(json.dumps({"audit_execution_id":AUDIT_KEY,"audit_intended_exit":status,
                           "elapsed_after_saved_outputs":time.monotonic()-START,
                          "scientific_execution_performed":0},sort_keys=True),flush=True)
    return status


if __name__=="__main__":
    raise SystemExit(main())

