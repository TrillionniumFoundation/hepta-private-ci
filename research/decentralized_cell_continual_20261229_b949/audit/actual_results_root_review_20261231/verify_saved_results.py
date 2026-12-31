"""Read saved originals and recompute exact dual lower bounds; no model/LP."""
import ast, hashlib, io, json, math, re, struct, time, zipfile
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = "research/decentralized_cell_continual_20261229_b949"
START = time.perf_counter()
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(group,path): return (ROOT/group/P/path).read_bytes()
def obj(group,path): return json.loads(read(group,path))
identities=json.loads((ROOT/"ROOT_IDENTITIES.json").read_text())
for x in identities:
    data=(ROOT/x["group"]/x["path"]).read_bytes()
    assert len(data)==x["bytes"] and sha(data)==x["sha256"] and blob(data)==x["git_blob"]
report={"schema":"hepta.root-saved-results-review.v1","original_files_verified":len(identities),
        "scientific_model_calls":0,"new_lp_calls":0,"new_rust_tests":0,"new_python_unit_tests":0}

# Verify all original ZIP members and exact separately delivered copies.
reach="diagnostics/task_training_reachability_20261231_v1/run1/"
ix=obj("reach",reach+"ORIGINAL_FILE_INDEX.json")
zraw=read("reach",reach+"RUN1_ORIGINALS.zip")
assert sha(zraw)==ix["archive"]["sha256"] and len(zraw)==ix["archive"]["bytes"]
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
    assert z.testzip() is None and sorted(z.namelist())==sorted(v["path"] for v in ix["files"])
    for v in ix["files"]:
        b=z.read(v["path"])
        assert len(b)==v["bytes"] and sha(b)==v["sha256"] and blob(b)==v["git_blob"]
    selected_root=ROOT/"reach"/P/reach/"selected_originals"
    for f in selected_root.rglob("*"):
        if f.is_file():
            name=str(f.relative_to(selected_root))
            assert name in z.namelist() and f.read_bytes()==z.read(name)
    wr=json.loads(z.read("WRAPPER_RESULT.json"))
    assert wr["returncode"]==0 and not wr["timed_out"] and wr["sources_and_inputs_unchanged"]
    for key in ("source","input","runtime"):
        assert wr[key+"_before"]==wr[key+"_after"]
    def npy(data):
        assert data[:6]==b"\x93NUMPY"
        end=10 if data[6:8]==b"\x01\x00" else 12
        n=int.from_bytes(data[8:end],"little")
        h=ast.literal_eval(data[end:end+n].decode("latin1"))
        assert not h["fortran_order"]
        formats={"<f8":"d","<f4":"f","<i8":"q","|i1":"b"}
        count=math.prod(h["shape"])
        values=struct.unpack("<"+str(count)+formats[h["descr"]],data[end+n:])
        return list(values),h["shape"]
    duals=[]
    for rep in ("hcsn","ewma"):
        with zipfile.ZipFile(io.BytesIO(z.read("diagnostic/"+rep+"_INPUTS.npz"))) as nz:
            arrays={n[:-4]:npy(nz.read(n)) for n in nz.namelist()}
        H,hs=arrays["H"]; prior,ps=arrays["prior"]; scales,ss=arrays["RMS"]
        indices,ids=arrays["selected_indices"]; signs,_=arrays["signs"]
        assert hs==(384,24) and ps==(2,24) and ss==(24,) and ids==(354,)
        assert all(F(prior[j])==-F(prior[j+24]) for j in range(24))
        old=[F(prior[j+24])-F(prior[j]) for j in range(24)]
        sr=json.loads(z.read("diagnostic/"+rep+"_SOLVER_ORIGINAL.json"))
        dual=json.loads(z.read("diagnostic/"+rep+"_EXACT_DUAL.json"))
        raw=sr["ineqlin"]["marginals"]
        assert raw["shape"]==[402]
        weights=[-F(float.fromhex(v["float_hex"])) for v in raw["values"][:354]]
        assert all(v>=0 for v in weights)
        columns=[F(0)]*24;rhs=F(0)
        for row,sgn,lam in zip(indices,signs,weights):
            assert sgn in (-1,1)
            x=[F(v) for v in H[row*24:(row+1)*24]]
            rhs += lam*(F(1,10000)-sgn*sum((a*b for a,b in zip(x,old)),F(0)))
            for j in range(24): columns[j]+=lam*sgn*x[j]/F(scales[j])
        norm=max(map(abs,columns));gap=rhs-4*norm
        assert [str(v) for v in weights]==dual["weights"]
        assert [str(v) for v in columns]==dual["column_sums"]
        assert str(rhs)==dual["weighted_rhs"] and str(norm)==dual["support_infinity"]
        assert str(gap)==dual["contradiction_gap"] and gap>0 and norm>0
        lower=rhs/norm
        assert str(lower)==dual["lower_bound_l1"]
        cc=json.loads(z.read("diagnostic/"+rep+"_STORED_F32_CHECK.json"))
        assert not cc["accepted"] and not cc["metric_pass"]
        duals.append({"representation":rep,"exact_l1_lower_bound":str(lower),
                      "approx_l1_lower_bound":float(lower),"strict_gap":str(gap),
                      "nonzero_dual_rows":sum(v>0 for v in weights),
                      "stored_margin_failures":sum(not v["margin_pass"] for v in cc["rows"]),
                      "actual_candidate_rejected":not cc["accepted"]})
report["reachability"]={"zip_sha256":sha(zraw),"original_members":len(ix["files"]),
                       "wrapper_seconds":wr["wrapper_seconds_before_receipt"],
                       "source_input_runtime_unchanged":True,"dual_reconstruction":duals,
                       "scope":"Frozen354 training halfspaces including22 old incorrect dynamic signs; no general impossibility."}

journal="integration/cell_bundle_journal_20261230/qualification_525e873/terminal/"
ji=obj("journal",journal+"ARCHIVE_VERIFICATION.json");jz=read("journal",journal+"ORIGINAL_ARTIFACT.zip")
assert len(jz)==ji["zip_bytes"] and sha(jz)==ji["zip_sha256"]
with zipfile.ZipFile(io.BytesIO(jz)) as z:
    assert z.testzip() is None and len(z.namelist())==15
    assert sorted(z.namelist())==sorted(v["name"] for v in ji["members"])
    for v in ji["members"]:
        b=z.read(v["name"])
        assert b==read("journal",journal+"original/"+v["name"])
        assert len(b)==v["bytes"] and sha(b)==v["sha256"] and blob(b)==v["git_blob"]
        assert f'{z.getinfo(v["name"]).CRC:08x}'==v["crc32"]
js=obj("journal",journal+"original/SUMMARY.json")
stage=js["stages"]["01-bundle-journal"]
jlog=read("journal",journal+"original/"+stage["log_file"])
assert sha(jlog)==stage["log_sha256"] and len(jlog)==stage["log_bytes"]
assert (stage["observed_passed_tests"],stage["observed_failed_tests"])==(12,1)
assert js["locks_before"]==js["locks_after"] and not js["admissions"]["postprocess"]
assert js["derivative_identity"]["patch"]["bytes"]==0
assert jlog.count(b"fixture ID: InvalidCharacter")==2
assert b"13 tests run: 12 passed, 1 failed, 221 skipped" in jlog
assert len(re.findall(rb"^\s+PASS \[",jlog,re.M))==12
report["journal525"]={"run":52912415100,"job":163812812662,"zip_members":15,
    "zip_sha256":sha(jz),"passed_cases":12,"failed_cases":1,"same_case_attempts":2,
    "fix_fmt":"NOT_RUN","lockfiles_unchanged":True,"power_loss_or_whole_adoption_claim":False}

pft="integration/pft_scalar_boundary_20261230/"
pr=obj("pft",pft+"controls_v1/EXECUTION.json")
assert pr["exit_code"]==0 and not pr["timed_out"] and pr["source_before"]==pr["source_after"]
assert len(pr["source_before"])==19 and pr["expected_test_functions"]==8
for channel in ("stdout","stderr"):
    b=read("pft",pft+"controls_v1/"+channel+".log")
    assert len(b)==pr[channel+"_bytes"] and sha(b)==pr[channel+"_sha256"]
plog=read("pft",pft+"controls_v1/stderr.log")
assert len(re.findall(rb"^test_\S+ .+ \.\.\. ok$",plog,re.M))==8
assert b"Ran 8 tests" in plog and plog.rstrip().endswith(b"OK")
source_index={v["path"]:v for v in pr["source_before"]}
for v in identities:
    if v["group"]=="pft" and v["path"].startswith("tools/"):
        assert v["sha256"]==source_index[v["path"]]["sha256"]
        assert v["git_blob"]==source_index[v["path"]]["git_blob"]
assert obj("pft",pft+"formatting/FORMAT_STATUS.json")["status"]=="NOT_RUN"
report["pft"]={"tested_source":pr["source_commit"],"passed":8,"source_pins_unchanged":19,
 "wall_seconds":pr["elapsed_seconds"],"fmt":"NOT_RUN_H_TUNNEL_404","scientific_quality_claim":False}

guard="diagnostics/task_edit_input_contract_20261230/execution_run1/"
gr=obj("taskguard",guard+"RESULT.json")
assert gr["returncode"]==0 and gr["accepted"] and gr["sources_before"]==gr["sources_after"]
assert len(gr["sources_before"])==30 and gr["tests_exactly_matched"]
assert sorted(v["name"] for v in gr["test_successes"])==sorted(gr["expected_test_names"])
assert len(gr["test_successes"])==8
for channel in ("stdout","stderr"):
    b=read("taskguard",guard+channel+".log")
    assert len(b)==gr[channel]["bytes"] and sha(b)==gr[channel]["sha256"]
report["task_input_guard"]={"tested_source":gr["test_source_commit"],"passed":8,
 "source_pins_unchanged":30,"wrapper_seconds":gr["wrapper_elapsed_seconds"],"scientific_quality_claim":False}
ndu=obj("ndu","integration_20261230/ndu_cfd765_readonly_review/READ_ONLY_SOURCE_RECEIPT.json")
cfd=json.loads(Path("/home/agent/hepta-main-cfd-audit/IDENTITIES.json").read_text())
cindex={v["path"]:v for v in cfd}
assert len(ndu["research_sources"])==41
for v in ndu["research_sources"]:
    assert v["expected_blob"]==v["returned_blob"]==cindex[v["path"]]["git_blob"]
report["ndu"]={"snapshot":ndu["reviewed_commit"],"source_identities_cross_checked":41,
               "new_crate_execution":False,"natural_calibration_established":False}
report["elapsed_seconds"]=time.perf_counter()-START
destination=ROOT/"ROOT_SAVED_RESULTS_VERIFICATION.json"
assert not destination.exists(), "Refuse overwriting root result"
destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(report,ensure_ascii=False))

