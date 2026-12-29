"""Read retained robust CE v2 originals; no scientific imports or transcendental calls."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

COMMIT = "7dc00f24e0f87bbbf2efd8425c68f37e62729be2"
SOURCE = "db64134ed89dece1eda53f333fba23ebc555ad60533b94302b8c62569a647f22"
EXECUTOR = "c61af82b824ccc298cb032ab1cb44a61e54e120990f28852d46c7f1e8d1eaabc"
ZIP_SHA = "348c1005530b9627fe61f4852e9b86447643c39991026b0f704caf8f2b2fe3f1"
SCIENCE_MANIFEST = "6a8a9bb3ce4e89efa05c569dc679fb8aef5717bc0cf76afcee941155dddc126f"
S = 1 << 192
PREFIX = "experiments/multimodal_output_portfolio/robust_joint_law_margin_20261225/results/diagnostic_v2_readback/"
CHECKS = []
def check(ok, label):
    if not ok:
        raise AssertionError(label)
    CHECKS.append(label)
def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
def save(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
def obj(raw):
    return json.loads(raw)
def tool(result):
    check(result.get("isError") is not True, "original tool response is not error")
    if result.get("structuredContent") is not None:
        return result["structuredContent"]
    return obj("".join(x["text"] for x in result["content"] if x["type"]=="text"))
def f(x):
    result = F(int(x["numerator"]), int(x["denominator"]))
    check(x == {"numerator": str(result.numerator), "denominator": str(result.denominator)}, "canonical saved Fraction")
    return result
def ceil(n,d):
    return -((-n)//d)
def decimal(n, upper):
    q = ceil(n*10**30,S) if upper else n*10**30//S
    digits = str(abs(q)).rjust(31,"0")
    return ("-" if q<0 else "")+digits[:-30]+"."+digits[-30:]
def iv(x):
    lo, hi = int(x["lo_numerator"]), int(x["hi_numerator"])
    check(x["denominator"]==str(S) and lo<=hi, "ordered saved interval")
    check(x["lower_decimal"]==decimal(lo,False) and x["upper_decimal"]==decimal(hi,True), "directed decimal display")
    return (lo,hi)
def qr(x):
    return (x.numerator*S//x.denominator,ceil(x.numerator*S,x.denominator))
def add(a,b):
    return a[0]+b[0],a[1]+b[1]
def neg(a):
    return -a[1],-a[0]
def sub(a,b):
    return add(a,neg(b))
def mul(a,b):
    words=[x*y for x in a for y in b]
    return min(words)//S,ceil(max(words),S)
def divide(a,n):
    return a[0]//n,ceil(a[1],n)
def capmin(a,b):
    return min(a[0],b[0]),min(a[1],b[1])
def capmax(a,b):
    return max(a[0],b[0]),max(a[1],b[1])
def manifest(data, prefix, filename, expected, count):
    raw=data[prefix+filename]
    check(ident(raw)["sha256"]==expected, prefix+"manifest frozen SHA")
    value=obj(raw)
    files=value["files"]
    check(len(files)==count, prefix+"manifest payload count")
    for name,wanted in files.items():
        check(ident(data[prefix+name])==wanted, prefix+name+" member SHA")
    present={name[len(prefix):] for name in data if name.startswith(prefix)}
    check(present==set(files)|{filename}, prefix+"exact member set")
    return value

def main(args):
    started=time.monotonic()
    root=Path(args.root).resolve(strict=True)
    out=root/"robust_margin_first_diagnostic_v2_readback_v1"
    if out.exists():
        raise FileExistsError("Fixed readback output already exists; no retry permitted")
    out.mkdir(mode=0o700)
    try:
        own=Path(__file__).read_bytes()
        check(ident(own)["sha256"]==args.reader_sha256, "reader source binding")
        evraw=Path(args.evidence).read_bytes()
        check(ident(evraw)["sha256"]==args.evidence_sha256, "evidence binding")
        ev=obj(evraw)
        save(out/"READ_RETAINED_RESULTS.py",own)
        save(out/"EVIDENCE_IDENTITY.json",encoded(ident(evraw)))
        status=tool(ev["status"])
        logs=tool(ev["logs"])
        check(status["job_id"]=="1a2b02197ea-d253-2b411" and logs["job_id"]==status["job_id"],"same original completed scientific job")
        check(status["state"]=="succeeded" and status["exit_code"]==0 and not status["timed_out"] and not status["cancelled"] and not status["automatic_retry"],"original authoritative succeeded exit0")
        check(status["output_complete"] and status["output_durable"],"complete durable original logs")
        for name,n in (("stdout",948),("stderr",0)):
            stream=logs[name]
            check(stream["offset"]==0 and stream["next_offset"]==n and stream["size"]==n and stream["eof"],name+" entire original range")
            check(bytes.fromhex(stream["bytes_hex"])==stream["text"].encode(),name+" raw/text identity")
            check(not status["log_truncated"][name] and status["log_errors"][name] is None and status["log_synced"][name],name+" durable untruncated")
        receipt=obj(ev["receipt_text"])
        stdout_receipt=obj(logs["stdout"]["text"])
        check(stdout_receipt.pop("receipt_write_verified") is True and stdout_receipt==receipt,"original completion stdout/receipt match")
        check(receipt["passed"] and receipt["finalization_errors"]==[] and receipt["execution"]["source_commit"]==COMMIT,"original completion receipt")
        archive=root/"robust_margin_first_diagnostic_v2.original.zip"
        zraw=archive.read_bytes()
        check(ident(zraw)=={"bytes":303953,"sha256":ZIP_SHA},"original full ZIP SHA")
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            check(len(names)==len(set(names))==50 and z.testzip() is None,"50 unique original CRC-checked members")
            check(all(not n.startswith("/") and ".." not in Path(n).parts and not n.endswith("/") for n in names),"ordinary bounded archive paths")
            data={n:z.read(n) for n in names}
        allmanifest=obj(data["FILE_MANIFEST.json"])
        check(allmanifest.get("inventory_errors")==[] and len(allmanifest["files"])==49,"49 original payload declarations")
        check(set(data)==set(allmanifest["files"])|{"FILE_MANIFEST.json"},"original exact archive set")
        original_dir=root/"robust_margin_first_diagnostic_v2"
        for name,raw in data.items():
            original=original_dir/name
            check(not original.is_symlink() and original.read_bytes()==raw,"archive/original directory "+name)
            if name!="FILE_MANIFEST.json":
                check(ident(raw)==allmanifest["files"][name],"outer hash "+name)
        source_bindings=[]
        check(len(ev["git_sources"])==20,"20 actual Git source readbacks")
        for item in ev["git_sources"]:
            fetched=item["response"]["structuredContent"]
            check(item["response"].get("isError") is not True and fetched["encoding"]=="utf-8","actual UTF8 source readback")
            raw=fetched["content"].encode()
            gitsha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            check(gitsha==fetched["sha"] and raw==data[item["archive_path"]],"frozen Git exact bytes "+item["archive_path"])
            source_bindings.append({"archive_path":item["archive_path"],"git_path":item["git_path"],"git_blob":gitsha,**ident(raw)})
        manifest(data,"source/","SOURCE_MANIFEST.json",SOURCE,13)
        manifest(data,"executor/","EXECUTOR_MANIFEST.json",EXECUTOR,5)
        protocol=obj(data["source/PROTOCOL.json"])
        qualify_manifest=manifest(data,"qualification/","FILE_MANIFEST.json","372b323a3bf6ac5a935ee27414514e03d2266caf3116bb0c5db3d74d20feeda3",6)
        science_manifest=manifest(data,"science/","FILE_MANIFEST.json",SCIENCE_MANIFEST,16)
        journals={}
        for prefix,role in (("qualification/","qualify"),("science/","diagnose")):
            admission=obj(data[prefix+"ADMISSION.json"])
            proc=obj(data[prefix+"PROCESS.json"])
            check(admission["source_commit"]==COMMIT and admission["source_manifest"]==SOURCE and admission["role"]==role,"actual "+role+" source binding")
            cfg=protocol["resources"]
            expected={"CPU":cfg[role]["cpu"],"AS":[cfg["address_space_bytes"]]*2,"FSIZE":[cfg["file_size_bytes"]]*2,"NOFILE":[cfg["descriptor_limit"]]*2,"CORE":[0,0]}
            check(admission["actual_limits"]==admission["requested_limits"]==expected and len(admission["affinity"])==1 and admission["nice"]==15,"actual "+role+" resource limits")
            check(admission["numpy_or_torch_imported"] is False and admission["executable"]==protocol["python"]["resolved_executable"] and admission["python"].split()[0]==protocol["python"]["python_version"],"actual "+role+" interpreter")
            check(proc["status"]=="PASSED" and proc["error"] is None and proc["finalization_errors"]==[] and proc["role"]==role,"saved "+role+" process terminal")
            raw=data[prefix+"data/journal.jsonl"]
            lines=raw.splitlines()
            rows=[obj(x) for x in lines]
            close=obj(data[prefix+"data/JOURNAL_CLOSE.json"])
            check(raw.endswith(b"\n") and close["actual_bytes"]==close["complete_bytes"]==len(raw) and close["records_complete"]==len(rows) and close["exact_complete_prefix"],role+" full journal prefix")
            check(all(x["index"]==i for i,x in enumerate(rows)),role+" all journal indices")
            journals[role]=rows
        qualification=obj(data["qualification/data/RESULT.json"])
        check(qualification["passed"] and qualification["case_counts"]=={"exp":15,"log":10,"arithmetic":10,"refusal":12} and len(qualification["cases"])==47 and all(x["passed"] for x in qualification["cases"]),"retained 47-case prior admission")
        check(obj(data["qualification/LAST_JOURNAL_EVENT.json"])==journals["qualify"][-1] and journals["qualify"][-1]["kind"]=="qualification_complete","qualification LAST exact identity")
        result=obj(data["science/data/RESULT.json"])
        check(result["passed"] and result["source_commit"]==COMMIT and result["source_manifest"]==SOURCE,"saved diagnostic source/result")
        check(result["counts"]=={"complete_atoms":420,"laws":5,"sensitivity_rows":100},"saved diagnostic dimensions")
        check(all(result[k]==0 for k in ("new_model_calls","new_decoder_calls","new_reverse_calls","new_optimizer_steps","old_517_reads")),"zero original model/training/holdout calls")
        check(result["empirical_TV_or_score_error_calibrated"] is False and result["does_not_prove_original_full_NumPy_IEEE_pipeline"] is True,"saved scientific limitations")
        events=journals["diagnose"]
        check(len(events)==2433,"2433 original diagnostic events")
        exp_values,log_values={},{}
        event_counts=Counter(x["kind"] for x in events)
        pending=None
        engine_event=None
        last_counts=None
        for event in events:
            kind,value=event["kind"],event["value"]
            if kind=="call_intent":
                check(pending is None,"no overlapping original numerical call")
                pending=value
                engine_event=None
            elif kind in ("exp_return","log_return"):
                check(pending is not None and engine_event is None and pending["name"]==kind[:-7],"matching engine return")
                check(value["input"]==pending["argument"],"engine original argument binding")
                engine_event=value
                key=f(value["input"]) if kind=="exp_return" else iv(value["input"])
                table=exp_values if kind=="exp_return" else log_values
                output=iv(value["value"])
                check(key not in table or table[key]==output,"saved repeated engine return identity")
                table[key]=output
            elif kind=="call_return":
                check(pending is not None and engine_event is not None and pending["name"]==value["name"] and engine_event["value"]==value["value"],"complete original numerical return")
                check(set(value["engine_counts"])==set(pending["engine_counts"]) and all(value["engine_counts"][k]>=pending["engine_counts"][k] for k in value["engine_counts"]),"monotone saved engine counters")
                last_counts=value["engine_counts"]
                pending=None
                engine_event=None
        check(pending is None and event_counts["call_error"]==0 and event_counts["call_intent"]==event_counts["call_return"]==494 and event_counts["exp_return"]==434 and event_counts["log_return"]==60,"494 complete original call pairs")
        check(result["journal_calls"]=={"failures":0,"intents":494,"returns":494} and result["engine_counts"]==last_counts,"original reported numerical costs")
        check(len(exp_values)==80,"80 original distinct exp arguments")
        saved_sensitivity=[e["value"] for e in events if e["kind"]=="sensitivity_return"]
        check(len(saved_sensitivity)==100,"100 original sensitivity returns")
        for original,current in zip(saved_sensitivity,result["sensitivity"]):
            check(original=={k:v for k,v in current.items() if k!="sufficient_over_uncertain_bare"},"original pre-comparison row matches final numerical fields")
        last=obj(data["science/LAST_JOURNAL_EVENT.json"])
        check(last!=events[-1],"explicit diagnostic LAST identity mismatch retained")
        expected_last=json.loads(json.dumps(events[-1]))
        expected_last["value"]["sufficient_over_uncertain_bare"]=False
        check(last==expected_last and last["index"]==2432,"only documented mutable-reference extra field")
        exception={"status":"known_original_terminal_event_identity_mismatch","last_event_exact_identity":False,
            "journal_final_index":2432,"only_addition":{"value.sufficient_over_uncertain_bare":False},
            "all_other_saved_fields_equal":True,"originals_modified":False,
            "cause":"Recorder.last_event retained mutable value reference; diagnose appended this field after serializing journal row.",
            "repair_not_applied":"A future revision must bind LAST to the immutable successfully serialized event bytes.",
            "last_file":ident(data["science/LAST_JOURNAL_EVENT.json"]),"journal":ident(data["science/data/journal.jsonl"]),
            "atom_return_scope":"The original return row is the full seven-field atom because **record replaces its earlier ordinal; ordinal is separately retained in atom_moment_intent."}
        save(out/"LAST_EVENT_PROVENANCE_EXCEPTION.json",encoded(exception))
        save(out/"LAST_JOURNAL_EVENT.original.json",data["science/LAST_JOURNAL_EVENT.json"])
        save(out/"JOURNAL_LAST_LINE.original.jsonl",data["science/data/journal.jsonl"].splitlines(keepends=True)[-1])

        baseline=f(result["baseline_fixed_f64"])
        check(baseline==F(285404913913451,562949953421312) and result["eta"]==4,"unchanged fixed baseline and eta")
        eps=[F(0),F(1,100000),F(1,10000),F(1,1000),F(1,100)]
        ds=[F(0),F(1,10000),F(1,1000),F(1,100)]
        thresholds={d:exp_values[-4*(baseline+d)] for d in ds}
        atom_intents=defaultdict(list)
        atom_returns=defaultdict(list)
        active_atom=None
        for e in events:
            if e["kind"]=="atom_moment_intent":
                check(active_atom is None,"one pending atom at a time")
                active_atom=e["value"]
                atom_intents[active_atom["law"]].append(active_atom)
            elif e["kind"]=="atom_moment_return":
                check(active_atom is not None and active_atom["law"]==e["value"]["law"],"same atom law across original call")
                atom_returns[active_atom["law"]].append(e["value"])
                active_atom=None
        check(active_atom is None and sum(map(len,atom_returns.values()))==420,"420 complete atom intent/return pairs")
        law_summaries=[]
        gate_counts=Counter()
        radius_counts=Counter()
        by_name={law["name"]:law for law in result["laws"]}
        order=[]
        for spec in protocol["inputs"]:
            name=spec["name"]
            law=by_name[name]
            full=obj(data["science/data/"+name+"_STRICT_LAW.json"])
            check({k:v for k,v in full.items() if k!="atoms"}==law,"strict law/RESULT exact numerical summary "+name)
            raw_input=data["science/data/original_inputs/"+name+"_COMPLETE_ATOMS.json"]
            check(ident(raw_input)=={k:spec[k] for k in ("bytes","sha256")} and law["source"]==spec,"saved original input binding "+name)
            rows=obj(raw_input)["rows"]
            check(len(rows)==len(full["atoms"])==len(atom_intents[name])==len(atom_returns[name])==spec["rows"],"complete original row count "+name)
            keys={tuple(row[:4]) for row in rows}
            expected={(c,e,y,k) for c in (0,1) for e in range(spec["events"]) for y in range(3) for k in range(10)}
            check(len(keys)==len(rows) and keys==expected,"complete coordinate support "+name)
            masses=[sum((F.from_float(row[4]) for row in rows if row[0]==c),F(0)) for c in (0,1)]
            check([f(x) for x in law["original_conditional_mass"]]==masses and [f(x) for x in law["context_normalization_factors"]]==[1/(2*x) for x in masses],"saved exact conditional normalization "+name)
            cost=F.from_float(float.fromhex(law["original_cost_f64_hex"]))
            check(cost==f(law["cost_already_in_net_reward"]) and law["work"]==spec["work"],"saved already-charged cost "+name)
            check(law["original_cost_f64_hex"]=={19:"0x1.374bc6a7ef9dbp-7",37:"0x1.2f1a9fbe76c8bp-6"}[spec["work"]],"retained original F64 cost word "+name)
            a,b=exp_values[4*cost],exp_values[-4*(1-cost)]
            span=sub(a,b)
            check(iv(law["support_exp_max"])==a and iv(law["support_exp_min"])==b and iv(law["support_exp_span"])==span,"saved support exp lookup "+name)
            check(f(law["declared_saved_support"]["lower"])==-cost and f(law["declared_saved_support"]["upper"])==1-cost,"net support "+name)
            total=(0,0)
            raw_total=(0,0)
            total_q=F(0)
            absolute=F(0)
            for i,(row,atom,started_atom,returned_atom) in enumerate(zip(rows,full["atoms"],atom_intents[name],atom_returns[name])):
                pmass,g=F.from_float(row[4]),F.from_float(row[6])
                q=pmass/(2*masses[row[0]])
                check(pmass>=0 and -cost<=g<=1-cost and row[5]==spec["work"],"saved atom domain")
                check(atom["row"]==row and atom["saved_mass_hex"]==row[4].hex() and atom["saved_reward_hex"]==row[6].hex(),"original F64 word binding")
                check(f(atom["normalized_mass"])==q and f(atom["net_reward"])==g,"saved atom mass/reward rational")
                check(started_atom=={"law":name,"row":i,"mass":atom["normalized_mass"],"net_reward":atom["net_reward"]},"atom intent ordinal and value")
                check(returned_atom=={"law":name,**atom},"atom return saved full-row value, not ordinal")
                integrand=exp_values[-4*g]
                weighted=mul(qr(q),integrand)
                check(iv(atom["exponential_moment_integrand"])==integrand and iv(atom["weighted_term"])==weighted,"saved atom return and integer weighting")
                total=add(total,weighted)
                raw_total=add(raw_total,mul(qr(pmass/2),integrand))
                total_q+=q
                absolute+=abs(q-pmass/2)
            check(total_q==1 and f(law["normalized_unconditional_mass"])==1,"full normalized mass "+name)
            check(f(law["original_unconditional_mass"])==sum(masses,F(0))/2 and f(law["total_absolute_coefficient_change"])==absolute,"raw mass and normalization change "+name)
            check(iv(law["nominal_moment"])==total and iv(law["raw_unnormalized_moment"])==raw_total,"sum of retained weighted intervals "+name)
            check(iv(law["normalization_moment_difference_upper_bound"])==mul(qr(absolute),a),"saved normalization bound integer bookkeeping "+name)
            check(iv(law["nominal_CE"])==neg(divide(log_values[total],4)) and iv(law["raw_log_transform_not_probability_CE"])==neg(divide(log_values[raw_total],4)),"CE from actual retained log returns "+name)
            nominal=("strict_nominal_pass" if total[1]<=thresholds[F(0)][0] else "strict_nominal_fail" if total[0]>thresholds[F(0)][1] else "interval_unresolved")
            check(law["nominal_gate"]==nominal,"saved nominal gate "+name)
            for d,radius in zip(ds,law["sufficient_radius_by_score_error"]):
                t=thresholds[d]
                if a[1]<=t[0]:
                    expected_radius,reason=F(1),"support_upper_alone_suffices"
                elif total[1]<=t[0]:
                    expected_radius,reason=min(F(1),F(t[0]-total[1],span[1])),"directed_sufficient_margin"
                else:
                    expected_radius,reason=None,"no_nonnegative_margin_proved"
                actual_radius=None if radius["epsilon_sufficient"] is None else f(radius["epsilon_sufficient"])
                check(f(radius["score_error"])==d and iv(radius["threshold"])==t and actual_radius==expected_radius,"saved sufficient radius "+name)
                check(radius["certified"]==(expected_radius is not None) and radius["reason"]==reason and radius["not_claimed_exact_maximum_radius"],"null/certified radius semantics "+name)
                radius_counts["certified" if expected_radius is not None else "null"]+=1
            for epsilon in eps:
                shift=mul(qr(epsilon),span)
                high=capmin(a,add(total,shift))
                low=capmax(b,sub(total,shift))
                check(low[0]>0,"saved clipped lower moment is positive")
                lower_base=neg(divide(log_values[high],4))
                upper_base=neg(divide(log_values[low],4))
                for d in ds:
                    row=result["sensitivity"][len(order)]
                    check((row["name"],f(row["epsilon"]),f(row["score_error"]))==(name,epsilon,d),"fixed full sensitivity matrix order")
                    check(iv(row["clipped_upper_nominal_score_moment"])==high and iv(row["score_shifted_threshold"])==thresholds[d],"clipped moment and threshold from original returns")
                    check(iv(row["lower_CE_bound_enclosure"])==sub(lower_base,qr(d)) and iv(row["upper_CE_bound_enclosure"])==add(upper_base,qr(d)),"saved CE sensitivity endpoint arithmetic")
                    verdict=("sufficient_for_fixed_B" if high[1]<=thresholds[d][0] else "conservative_margin_not_satisfied" if high[0]>thresholds[d][1] else "interval_unresolved")
                    check(row["gate"]==verdict and row["bound_failure_is_not_actual_robust_infeasibility"],"saved sensitivity verdict and limitation")
                    gate_counts[verdict]+=1
                    order.append(row)
            law_summaries.append(law)
        check(len(order)==100 and gate_counts=={"sufficient_for_fixed_B":9,"conservative_margin_not_satisfied":91},"100 gates: 9 sufficient,91 conservative nonpass")
        check(radius_counts=={"certified":3,"null":17},"3 certified and17 null radii")
        bare={(f(x["epsilon"]),f(x["score_error"])):x for x in order if x["name"]=="bare"}
        for row in order:
            comparator=bare[(f(row["epsilon"]),f(row["score_error"]))]
            expected=iv(row["lower_CE_bound_enclosure"])[0]>=iv(comparator["upper_CE_bound_enclosure"])[1]
            check(row["sufficient_over_uncertain_bare"]==expected,"post-journal comparison rechecked from saved endpoints")
        check(sum(x["sufficient_over_uncertain_bare"] for x in order)==6,"6 sufficient uncertain-bare comparisons")
        check(not any(x in sys.modules for x in ("dyadic_intervals","diagnose","qualify","numpy","torch","scipy","mpmath")),"no scientific source import")
        summary={"schema":"hepta.robust-v2.readback.v1","status":"verified_with_disclosed_last_event_provenance_exception",
            "not_unqualified_all_artifacts_identical":True,"complete_numeric_bounds_and_100_gates_verified":True,
            "diagnostic_last_event_exact_identity":False,"qualification_last_event_exact_identity":True,
            "source_commit":COMMIT,"source_manifest":SOURCE,"executor_manifest":EXECUTOR,
            "original_archive":ident(zraw),"source_members":20,"original_payloads":49,"original_manifest_members":50,
            "science_manifest":ident(data["science/FILE_MANIFEST.json"]),"original_terminal_exit":0,
            "saved_counts":result["counts"],"gate_counts":dict(gate_counts),"radius_counts":dict(radius_counts),
            "sufficient_over_uncertain_bare":6,"original_diagnostic_journal_records":len(events),
            "original_engine_counts":result["engine_counts"],"original_calls":result["journal_calls"],
            "actual_original_phase_wall_seconds":result["phase_wall_seconds"],
            "actual_original_outer_wall_seconds":receipt["total_wall_seconds"],
            "metadata_only":True,"new_exp_log_solver_model_training_calls":0,
            "independent_transcendental_recomputation":False,"all_null_and_failure_boundaries_retained":True,
            "checks":len(CHECKS),"reader":ident(own),"evidence":ident(evraw)}
        public=out/"public"
        public.mkdir()
        save(public/"RESULT_READBACK.json",encoded(summary))
        save(public/"SCIENTIFIC_ANALYSIS_ZH.md",ev["analysis_text"].encode())
        save(public/"LAW_SUMMARY.json",encoded(law_summaries))
        small_rows=[{k:x[k] for k in ("name","epsilon","score_error","gate","sufficient_over_uncertain_bare")}|
                    {"lower_CE_decimal":x["lower_CE_bound_enclosure"]["lower_decimal"],"upper_CE_decimal":x["upper_CE_bound_enclosure"]["upper_decimal"]} for x in order]
        save(public/"SENSITIVITY_SUMMARY.json",encoded(small_rows))
        save(public/"SOURCE_BINDINGS.json",encoded({"commit":COMMIT,"files":source_bindings}))
        save(public/"ARCHIVE_CHECK.json",encoded({"original_archive":ident(zraw),"crc_verified":True,"exact_original_directory_match":True,"files":{n:ident(raw) for n,raw in sorted(data.items())}}))
        save(public/"SCIENCE_FILE_MANIFEST.original.json",data["science/FILE_MANIFEST.json"])
        save(public/"READ_RETAINED_RESULTS.py",own)
        for name in ("LAST_EVENT_PROVENANCE_EXCEPTION.json","LAST_JOURNAL_EVENT.original.json","JOURNAL_LAST_LINE.original.jsonl"):
            save(public/name,(out/name).read_bytes())
        save(out/"ALL_READONLY_CHECKS.json",encoded(CHECKS))
        packed={name:raw for name,raw in data.items() if name.startswith(("source/","executor/","science/","qualification/"))}
        packed["original_outer_FILE_MANIFEST.json"]=data["FILE_MANIFEST.json"]
        for path in sorted(public.iterdir()):
            packed["readback/"+path.name]=path.read_bytes()
        packed["readback/ALL_READONLY_CHECKS.json"]=(out/"ALL_READONLY_CHECKS.json").read_bytes()
        packed["MANIFEST.json"]=encoded({"files":{name:ident(raw) for name,raw in sorted(packed.items())},
            "scope":"original scientific bytes unchanged; no operator transport metadata; known LAST exception retained"})
        newzip=out/"SCIENTIFIC_ORIGINALS.zip"
        with zipfile.ZipFile(newzip,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,raw in sorted(packed.items()):
                z.writestr(name,raw)
        with zipfile.ZipFile(newzip) as z:
            check(z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==len(packed),"new derivative archive exact CRC/membership")
            for name,raw in packed.items():
                check(z.read(name)==raw,"new derivative member raw bytes "+name)
        newraw=newzip.read_bytes()
        zipmeta={**ident(newraw),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(newraw)).encode()+b"\0"+newraw).hexdigest(),
                 "payload_files":len(packed)-1,"manifest_members":len(packed),"every_member_byte_verified":True,
                 "original_archive_unchanged":ident(archive.read_bytes())==ident(zraw)}
        save(public/"GIT_ARCHIVE.json",encoded(zipmeta))
        public_files=[]
        for path in sorted(public.iterdir()):
            raw=path.read_bytes()
            public_files.append({"path":PREFIX+path.name,"content":raw.decode()})
        groups=[]
        group=[]
        for item in public_files:
            trial=group+[item]
            raw=encoded({"files":trial})
            if len(raw)>55000 and group:
                path=out/("PUBLICATION_GROUP_"+str(len(groups)+1).zfill(2)+".json")
                save(path,encoded({"files":group}))
                groups.append({"name":path.name,**ident(path.read_bytes()),"file_count":len(group)})
                group=[item]
            else:
                group=trial
            check(len(encoded({"files":group}))<=55000,"individual publication group cap")
        if group:
            path=out/("PUBLICATION_GROUP_"+str(len(groups)+1).zfill(2)+".json")
            save(path,encoded({"files":group}))
            groups.append({"name":path.name,**ident(path.read_bytes()),"file_count":len(group)})
        handoff={"schema":"hepta.robust-v2.readback-handoff.v1","root":str(out),"status":summary["status"],
            "result":ident((public/"RESULT_READBACK.json").read_bytes()),
            "science_file_manifest":ident(data["science/FILE_MANIFEST.json"]),
            "original_archive":ident(zraw),"git_archive":{"name":newzip.name,**zipmeta},
            "publication_prefix":PREFIX,"groups":groups,
            "public_files":[{"path":x["path"],**ident(x["content"].encode())} for x in public_files],
            "checks_including_packaging":len(CHECKS),"new_scientific_calls":0}
        save(out/"HANDOFF.json",encoded(handoff))
        save(out/"READBACK_PROCESS.json",encoded({"status":"completed_with_disclosed_original_identity_exception","wall_seconds":time.monotonic()-started,"new_scientific_calls":0,"automatic_retry":False}))
        save(out/"READBACK_MANIFEST.json",encoded({"files":{p.relative_to(out).as_posix():ident(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}}))
        print(json.dumps({"status":summary["status"],"checks":len(CHECKS),"handoff":ident((out/"HANDOFF.json").read_bytes()),"wall_seconds":time.monotonic()-started}),flush=True)
        return 0
    except BaseException as error:
        record={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"checks_completed":len(CHECKS),"new_scientific_calls":0}
        try:
            save(out/"READBACK_FAILURE.json",encoded(record))
        except BaseException as secondary:
            print(json.dumps({"failure_record_error":repr(secondary)}),file=sys.stderr,flush=True)
        print(json.dumps(record),file=sys.stderr,flush=True)
        return 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",required=True)
    parser.add_argument("--evidence",required=True)
    parser.add_argument("--evidence-sha256",required=True)
    parser.add_argument("--reader-sha256",required=True)
    raise SystemExit(main(parser.parse_args()))
