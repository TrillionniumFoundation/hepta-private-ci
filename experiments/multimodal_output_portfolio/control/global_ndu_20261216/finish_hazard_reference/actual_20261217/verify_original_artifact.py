"""Read one platform-downloaded FINISH artifact; never execute archived source.
The caller preserves the platform artifact-id/download binding; this reader verifies bytes and run pins.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import sys
import traceback
import zipfile
from decimal import Decimal, localcontext
from fractions import Fraction

RUN = 50085041044
HEAD = "9dfea12208a53375df33c4f9e173c7a408de56f1"
MANIFEST_SHA = "156b6174142860edb861e69895e3c63c310b1de9d917447865ca008d338017ad"
PREFIX = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/finish_hazard_reference/"
TRIGGER = "RUN_FINISH_HAZARD_TORCH_20261217.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite JSON: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def near(a, b, atol=2e-12, rtol=2e-11):
    require(type(a) in (int, float) and type(b) in (int, float)
            and math.isfinite(a) and math.isfinite(b), "nonfinite numeric comparison")
    require(abs(a-b) <= atol+rtol*abs(b), f"numeric mismatch {a} {b}")
    return abs(a-b)


def independent_forward_product(profile, parameters, risk):
    """Different primal derivative: direct terminal products, no log-score or backward V."""
    theta = [float(Fraction(x)) for x in parameters["theta"]]
    K, width = profile["expected_decisions"], parameters["width"]
    f = {key: Fraction(value) for key, value in parameters["fees"].items()}
    fees = [f["init"]+f["output"]+(k+1)*f["field"]+(k+int(k<K))*f["policy"]
            for k in range(K+1)]
    total, gradients, mass_rows = [], [], []
    for features, quality in zip(profile["observed_features"], profile["terminal_quality"]):
        hazards, derivatives = [], []
        for rawrow in features:
            row = [float(Fraction(x)) for x in rawrow]
            z = [math.fsum(theta[a*width+j]*row[j] for j in range(width))
                 + theta[2*width+a] for a in range(2)]
            tanh = [math.tanh(x) for x in z]
            h = 1/(1+math.exp(1.5*(tanh[1]-tanh[0])))
            dh = [0.0]*len(theta)
            for a, sign in enumerate((1, -1)):
                scale = sign*1.5*h*(1-h)*(1-tanh[a]**2)
                for j in range(width):
                    dh[a*width+j] = scale*row[j]
                dh[2*width+a] = scale
            hazards.append(h); derivatives.append(dh)
        values, grad, masses = [], [0.0]*len(theta), []
        for terminal in range(K+1):
            prefix = math.prod(1-hazards[j] for j in range(terminal))
            factor = hazards[terminal] if terminal<K else 1.0
            probability = prefix*factor; masses.append(probability)
            reward = float(Fraction(quality[terminal]))-float(fees[terminal])
            utility = reward if risk=="neutral" else -math.expm1(-3*reward)/3
            values.append(probability*utility)
            for coordinate in range(len(theta)):
                derivative = math.fsum(
                    -derivatives[j][coordinate]*factor*
                    math.prod(1-hazards[l] for l in range(terminal) if l!=j)
                    for j in range(terminal))
                if terminal<K:
                    derivative += prefix*derivatives[terminal][coordinate]
                grad[coordinate] += derivative*utility
        near(math.fsum(masses), 1, 2e-14, 0)
        total.append(math.fsum(values)); gradients.append(grad); mass_rows.append(masses)
    n = len(total)
    return dict(value=math.fsum(total)/n,
        gradient=[math.fsum(row[j] for row in gradients)/n for j in range(len(theta))],
        terminal_probabilities=mass_rows)


def review_numeric(result, fixture, manifest):
    require(result["status"]=="passed", "original verifier did not pass")
    require((result["python"], result["numpy"], result["torch"], result["threads"],
             result["python_optimization"])==("3.12.16","2.4.6","2.14.1+cpu",1,0), "environment mismatch")
    for name in ("training", "scientific_artifacts_examined"):
        require(result[name] is False, "scope mismatch")
    require(result["rng_state_unchanged"] is True and result["source_identity_after_verified"] is True,
            "runtime identity/RNG guard missing")
    require(result["actual_backbone_calls"]==0, "unexpected backbone call")
    groups = result["groups"]
    require([g["name"] for g in groups]==manifest["expected_stage_names"] and
            all(g["passed"] is True for g in groups), "stage coverage")
    profiles = fixture["profiles"]; parameters = fixture["parameters"]
    expected_pairs = [(p["name"], r) for p in profiles for r in ("neutral","eta3")]
    budgets = groups[0]["results"]; require(len(budgets)==6, "budget cohort count")
    prices = {k:Fraction(v) for k,v in parameters["fees"].items()}
    for profile, row in zip(profiles, budgets):
        b=profile["budget"]
        K=min(b["grid_steps"]-1,(b["total"]-b["init"]-b["field"]-b["output"])//(b["policy"]+b["field"]))
        require(row["profile"]==profile["name"] and row["decisions"]==K, "budget identity")
        require(len(row["terminals"])==K+1, "terminal coverage")
        expected_fees=[]
        for k, terminal in enumerate(row["terminals"]):
            calls=k+int(k<K); spent=b["init"]+b["output"]+(k+1)*b["field"]+calls*b["policy"]
            require((terminal["planned_spent"],terminal["planned_remaining"],terminal["planned_policy_calls"],
                     terminal["planned_field_queries"],terminal["planned_backbone_nfe"],terminal["voluntary"])==
                    (spent,b["total"]-spent,calls,k+1,2*(k+1),k<K), "terminal ledger")
            require(spent<=b["total"], "overspent")
            expected_fees.append(str(prices["init"]+prices["output"]+(k+1)*prices["field"]+calls*prices["policy"]))
        require(row["independent_fraction_fees"]==expected_fees, "fee identity")
        require(row["terminals"][-1]["forced_causes"]==profile["expected_forced"], "forced cause")
    decimal_rows=groups[1]["results"]; require(len(decimal_rows)==6, "Decimal coverage")
    with localcontext() as ctx:
        ctx.prec=120
        dec=lambda x:Decimal(x.numerator)/Decimal(x.denominator)
        for quality_kind in range(3):
            for risk_index, risk in enumerate(("neutral","eta3")):
                pieces=[]
                for world, raw_hazards in enumerate(fixture["rational_hazard_rows"]):
                    hazards=[Fraction(x) for x in raw_hazards]; survival=Fraction(1); masses=[]
                    for h in hazards:
                        masses.append(survival*h); survival*=1-h
                    masses.append(survival)
                    for k, probability in enumerate(masses):
                        value=(Fraction.from_float(float(Fraction(profiles[0]["terminal_quality"][world][k])))
                               if quality_kind==0 else Fraction(quality_kind-1))
                        fee=prices["init"]+prices["output"]+(k+1)*prices["field"]+(k+int(k<len(hazards)))*prices["policy"]
                        reward=dec(value-fee)
                        utility=reward if risk=="neutral" else (1-(-3*reward).exp())/3
                        pieces.append(dec(probability)*utility)
                want=sum(pieces)/Decimal(parameters["worlds"])
                row=decimal_rows[2*quality_kind+risk_index]
                require(row["risk"]==risk, "Decimal risk ordering")
                near(row["actual"],float(want),5e-13,0)
                near(float(row["expected_decimal"]),float(want),5e-13,0)
    gradients=groups[2]["results"]
    require([(r["profile"],r["risk"]) for r in gradients]==expected_pairs, "gradient coverage")
    independent={}; max_gradient=0.0; max_value=0.0
    for row in gradients:
        profile=next(p for p in profiles if p["name"]==row["profile"])
        want=independent_forward_product(profile,parameters,row["risk"])
        for key in ("grad","analytic","lr","mean_path_score"):
            require(len(row[key])==8,"gradient length")
        for a,b,c,d,e in zip(row["grad"],row["analytic"],row["lr"],row["mean_path_score"],want["gradient"]):
            max_gradient=max(max_gradient,near(a,e),near(b,e),near(c,e)); near(d,0,2e-12,0)
        max_value=max(max_value,near(row["actual_value"],want["value"],5e-13,0))
        near(row["expected_value"],want["value"],5e-13,0)
        if profile["expected_decisions"]==0:
            require(row["grad"]==[0.0]*8, "empty policy graph gradient")
        independent[(row["profile"],row["risk"])]=want
    directions=[[float(i==j) for i in range(8)] for j in range(8)]
    for raw in fixture["gradient"]["dense_directions"]:
        d=[float(Fraction(x)) for x in raw]; norm=math.sqrt(math.fsum(x*x for x in d))
        directions.append([x/norm for x in d])
    expected_keys={(p,r,d,h) for p,r in expected_pairs for d in range(10)
                   for h in fixture["gradient"]["finite_difference_steps"]}
    fds=groups[3]["results"]; keys=[(r["profile"],r["risk"],r["direction"],r["h"]) for r in fds]
    require(len(keys)==240 and len(set(keys))==240 and set(keys)==expected_keys,"FD coverage")
    max_fd=0.0
    for row in fds:
        want=math.fsum(a*b for a,b in zip(independent[(row["profile"],row["risk"])]["gradient"],
                                        directions[row["direction"]]))
        near(row["expected"],want)
        max_fd=max(max_fd,near(row["actual"],want,2e-8,2e-6))
    observed=groups[4]["results"]
    require([(r["profile"],r["risk"]) for r in observed]==expected_pairs, "observation coverage")
    for row in observed:
        profile=next(p for p in profiles if p["name"]==row["profile"])
        require(row["future_quality_not_in_law"] is True and
                row["noncontiguous_checked"] is (profile["expected_decisions"]>1), "layout/causality report")
    rejected=groups[5]["results"]
    require([r["case"] for r in rejected]==fixture["invalid_cases"] and len(rejected)==27,"rejection coverage")
    require(all(r["exception"] in ("ValueError","TypeError") and r["message"] for r in rejected),"rejection report")
    require((result["full_gradient_cohorts"],result["finite_difference_pairs"],result["rejections"])==(12,240,27),
            "summary counts")
    return dict(full_gradients=12,independent_decimal_rows=6,saved_fd_pairs_checked=240,rejection_receipts_witnessed=27,
        max_abs_gradient_error=max_gradient,max_abs_saved_fd_error=max_fd,max_abs_value_error=max_value,
        forward_product_reference=[dict(profile=p,risk=r,**v) for (p,r),v in independent.items()],
        executed_archived_source=False,torch_imported=False,reran_engineering_gate=False,
        natural_quality_verified=False,population_expectation_verified=False)


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--zip",required=True)
    parser.add_argument("--artifact-id",type=int,required=True); parser.add_argument("--output",required=True)
    args=parser.parse_args(); out=Path(args.output); out.mkdir(parents=True,exist_ok=False)
    report=dict(schema="hepta.finish-original-artifact-independent-review.v1",status="running",
                run_id=RUN,attempt=1,head=HEAD,artifact_id=args.artifact_id,actual_uploaded_zip_verified=False)
    try:
        with Path(args.zip).open("rb") as source:
            raw=source.read(16*1024**2+1)
        require(len(raw)<=16*1024**2,"ZIP byte cap")
        report["zip"]=identity(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos=archive.infolist(); names=[i.filename for i in infos]
            require(len(names)==len(set(names)),"duplicate ZIP member")
            require(sum(i.file_size for i in infos)<=64*1024**2,"ZIP expansion cap")
            files={}
            for info in infos:
                name=info.filename.rstrip("/") if info.is_dir() else info.filename
                path=PurePosixPath(name)
                require(name and "\\" not in name and "\0" not in name and not path.is_absolute()
                        and ".." not in path.parts and path.as_posix()==name,"unsafe ZIP path")
                require(stat.S_IFMT(info.external_attr>>16)!=stat.S_IFLNK,"ZIP symlink")
                if not info.is_dir():
                    require(info.file_size<=8*1024**2,"member cap")
                    files[name]=archive.read(info)
            require(archive.testzip() is None,"ZIP CRC")
        require(hashlib.sha256(files[TRIGGER]).hexdigest()==MANIFEST_SHA,"external manifest anchor")
        manifest=parse(files[TRIGGER]); inventory=parse(files["artifact_manifest.json"])
        require(sorted(files)==inventory["expected_zip_members"],"exact ZIP member set")
        require(set(files)==set(inventory["files"])|{"artifact_manifest.json"},"inventory closure")
        for name,pin in inventory["files"].items():
            require({k:identity(files[name])[k] for k in ("bytes","sha256")}==pin,"member identity "+name)
        require(len(manifest["files"])==17,"source count")
        for name,pin in manifest["files"].items():
            require(identity(files["source/"+name])==pin,"source pin "+name)
        require("source/.github/workflows/ndu-finish-hazard-engineering.yml" in files,"hidden workflow")
        report.update(actual_uploaded_zip_verified=True,file_count=len(files),source_count=17)
        execution=parse(files["execution_identity.json"])
        require((execution["commit"],str(execution["run_id"]),str(execution["attempt"]))==(HEAD,str(RUN),"1"),
                "execution identity")
        require(execution["manifest"]==identity(files[TRIGGER]),"execution manifest")
        preflight=parse(files["source_preflight.json"])
        require(preflight["status"]=="passed" and preflight["files"]==manifest["files"],"source preflight")
        for phase in ("install","gate"):
            receipt=parse(files[phase+"_phase_receipt.json"])
            require(receipt["status"]=="passed" and receipt["source_unchanged"] is True,"phase failure")
            require(receipt["source_before"]==manifest["files"]==receipt["source_after"],"phase source pins")
            require(receipt["manifest"]==identity(files[TRIGGER]),"phase manifest")
            for command in receipt["commands"]:
                require(command["passed"] is True and command["returncode"]==0 and
                        command["owned_group_absent"] is True and command["wall_timeout"] is False,
                        "bounded command failure")
                for suffix,pin in command["log_files"].items():
                    require(identity(files[command["name"]+suffix])==pin,"log identity")
        child=parse(files["finish_gate.receipt.json"]); limits=child["child_limits_observed"]
        require(limits["affinity"]==[child["requested_cpu"]] and limits["address_space"]==[4*1024**3]*2
                and limits["cpu_seconds"]==[90,100] and limits["core"]==[0,0]
                and limits["python_optimization"]==0 and limits["bounded_gate"] is True,"child limits")
        require(child["requested_limits"]==manifest["gate_limits"],"requested limits")
        formatting=parse(files["format_receipt.json"])
        require(formatting["status"]=="passed" and all(c["returncode"]==0 for c in formatting["commands"]),
                "format command status")
        require([c["argv"] for c in formatting["commands"]]==[["just","--version"],
                ["just","fmt","--base",manifest["format_base"]],["git","diff","--exit-code"]],"actual format argv")
        fixture=parse(files["source/"+PREFIX+"fixtures.json"]); result=parse(files["result.json"])
        require(parse(files["gate_phase_receipt.json"])["result"]==identity(files["result.json"]),"result anchor")
        require(set(result["source_sha256"])=={"finish_budget.py","finish_hazard.py","fixtures.json"},"result source coverage")
        for name,digest in result["source_sha256"].items():
            require(digest==manifest["files"][PREFIX+name]["sha256"],"result source")
        report["numeric"]=review_numeric(result,fixture,manifest)
        report.update(status="passed",actual_uploaded_zip_verified=True,file_count=len(files),source_count=17,
            members={k:identity(v) for k,v in files.items()},resource_receipt=child,
            format_receipt=formatting,format_stdout=files["format.stdout"].decode(),
            all_science_or_model_execution_performed_by_this_reader=False)
    except BaseException:
        report.update(status="failed",traceback=traceback.format_exc())
    (out/"independent_review.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ("status","run_id","artifact_id","actual_uploaded_zip_verified")}))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
