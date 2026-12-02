"""Independent stored-artifact coherence audit, with zero model/world/activation calls."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import traceback
import types
import zipfile
import numpy as np

INPUTS = {}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def loads(raw):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            assert key not in result
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)
def read(path, expected=None):
    path = Path(path)
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    pin = {"bytes":len(raw),"sha256":sha(raw)}
    if expected is not None:
        assert pin == expected if isinstance(expected,dict) else pin["sha256"] == expected
    INPUTS[str(path)] = pin
    return raw
def dump(path,value):
    raw=(json.dumps(value,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==raw
    return {"bytes":len(raw),"sha256":sha(raw)}
def arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        assert len(set(z.files)) == len(z.files)
        return {name:z[name] for name in z.files}
def same(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
def canonical(values):
    h=hashlib.sha256()
    for name,a in sorted(values.items()):
        a=np.ascontiguousarray(a)
        h.update(name.encode()+b"\0"+a.dtype.str.encode()+b"\0")
        h.update(",".join(map(str,a.shape)).encode()+b"\0")
        h.update(a.tobytes())
    return h.hexdigest()
def budget(p):
    assert time.process_time()-CPU0 <= p["resources"]["CPU_seconds"]
    assert time.monotonic()-WALL0 <= p["resources"]["wall_seconds"]
def safe_name(name):
    assert not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name

def run(root, expected_seal):
    seal_raw=read(root/"SOURCE_SEAL.json",expected_seal)
    seal=loads(seal_raw)
    captured={name:read(root/name,pin) for name,pin in seal["files"].items()}
    p=loads(captured["PROTOCOL.json"])
    u=Path(p["qualification_root"]); execution=u/"execution_v1"
    out=root/"execution_v1";out.mkdir(mode=0o700,exist_ok=False)
    phase="identity"
    try:
        dump(out/"INTENT.json",{"source_seal_sha256":expected_seal,"source_commit":seal["git_commit"],
                                "new_model_forwards":0,"new_worlds":0,"new_activations":0})
        validator_raw=captured["authenticated_records_f3.py"]
        assert sha(validator_raw)==p["final_counts_bridge"]["sha256"]
        validator=types.ModuleType("wsp_final_counts_f3")
        validator.__file__=str(root/"authenticated_records_f3.py")
        exec(compile(validator_raw,validator.__file__,"exec"),validator.__dict__)
        frozen_raw=read(u/"SOURCE_FREEZE.json",p["original_source_freeze_sha256"])
        frozen=loads(frozen_raw)
        manifest_raw=read(execution/"MANIFEST.json",p["original_manifest_sha256"])
        manifest=loads(manifest_raw)
        evidence_raw=read(execution/"QUALIFICATION_EVIDENCE.zip",p["original_archive_sha256"])
        contents={}
        with zipfile.ZipFile(io.BytesIO(evidence_raw)) as z:
            names=z.namelist()
            assert len(names)==len(set(names))==106
            declared={row["path"]:{"bytes":row["bytes"],"sha256":row["sha256"]} for row in manifest["files"]}
            assert len(declared)==len(manifest["files"])==105
            assert set(names)==set(declared)|{"MANIFEST.json"}
            for name in names:
                budget(p);safe_name(name)
                raw=z.read(name)
                if name=="MANIFEST.json":
                    assert raw==manifest_raw
                else:
                    assert {"bytes":len(raw),"sha256":sha(raw)}==declared[name]
                    assert read(execution/name,declared[name])==raw
                contents[name]=raw
        assert contents["SOURCE_FREEZE.json"]==frozen_raw
        for name,pin in frozen["files"].items():
            assert read(u/name,pin)==contents["FROZEN_SOURCE/"+name]
        assert loads(contents["SOURCE_STABILITY.json"])["all_source_files_unchanged"] is True
        assert loads(contents["SOURCE_STABILITY.json"])["source_errors"]==[]
        original_input_raw=contents["FROZEN_INPUTS.zip"]
        assert {"bytes":len(original_input_raw),"sha256":sha(original_input_raw)}==frozen["input_zip"]
        bound={}
        with zipfile.ZipFile(io.BytesIO(original_input_raw)) as z:
            input_manifest_raw=z.read("INPUT_MANIFEST.json")
            assert sha(input_manifest_raw)==frozen["input_manifest_sha256"]
            im=loads(input_manifest_raw)
            assert set(z.namelist())==set(im["files"])|{"INPUT_MANIFEST.json"}
            assert len(z.namelist())==len(set(z.namelist()))
            for name,pin in im["files"].items():
                safe_name(name);budget(p)
                raw=z.read(name)
                assert {"bytes":len(raw),"sha256":sha(raw)}==pin
                assert read(execution/"work"/name,pin)==raw
                bound[name]=raw
        assert read(execution/"work/INPUT_MANIFEST.json")==input_manifest_raw
        r=loads(contents["work/output/RESULT.json"])
        pre=loads(contents["work/output/PRE_MODEL_SEAL.json"])
        assert sha(contents["work/output/RESULT.json"])==p["result_sha256"]
        assert sha(contents["work/output/PRE_MODEL_SEAL.json"])==p["pre_model_seal_sha256"]
        assert r["manifest_sha256"]==pre["manifest_sha256"]==sha(input_manifest_raw)
        runtime_raw=contents["runtime/RUNTIME_IDENTITY.json"]
        runtime=loads(runtime_raw)
        assert r["runtime_identity_sha256"]==pre["runtime_identity_sha256"]==sha(runtime_raw)
        expected=loads(bound["EXPECTED_RUNTIME.json"])
        assert all(runtime[key]==value for key,value in expected["required_fields"].items())
        assert runtime["native_files"]==expected["native_files"]
        assert set(expected["required_CPU_flags"])<=set(runtime["cpu"]["flags"].split())
        native_manifest=loads(bound["NATIVE_FILES.json"])
        assert len(native_manifest["files"])==135
        assert sha(bound["NATIVE_FILES.json"])==expected["all_native_files_manifest"]["sha256"]
        assert contents["runtime/NATIVE_FILES.json"]==bound["NATIVE_FILES.json"]
        assert pre["CPU_fp16_reduced_precision_reduction"] is False
        assert all(row["num_threads"]==1 for row in pre["threads"] if row["user_api"]=="blas")
        assert pre["new_forward_calls"]==pre["new_optimizer_steps"]==pre["new_final_worlds"]==0
        q=loads(bound["QUALIFICATION_PROTOCOL.json"])
        assert q["new_final_worlds"]==0 and q["development_seeds"]==list(range(4100000,4100128))
        assert q["profile_id"]=="hepta.weightcode.babyai.single-row.h-cpu-f32-f16.v1"
        assert q["statistical_families_unchanged"]=={"four_causal_controls_never_promoted":True,"quality_M":31,"quality_alpha":[1,40],"retention_K":10,"retention_alpha":[1,40]}
        assert sha(contents["SIX_FAMILY_COMPLETE.json"])==q["six_family_closure"]["sha256"]
        endpoint_spec=loads(bound["ENDPOINTS.json"])
        weights={}
        for name,spec in endpoint_spec["weights"].items():
            raw=bound[spec["path"]]
            assert len(raw)==spec["bytes"] and sha(raw)==spec["sha256"]
            values=arrays(raw)
            assert len(values)==20 and sum(a.size for a in values.values())==1151799
            assert all(a.dtype==np.float32 and np.isfinite(a).all() for a in values.values())
            assert canonical(values)==spec["canonical_sha256"]
            weights[name]={"stored_tensors":20,"stored_F32_words":1151799,"canonical_sha256":canonical(values),"file_sha256":sha(raw)}
        assert len(weights)==6
        spec=endpoint_spec["endpoints"];labels=[row["label"] for row in spec]
        assert len(labels)==len(set(labels))==15 and labels==q["endpoint_labels"]
        identities,first,aliases={},{},{}
        for row in spec:
            label=row["label"]
            ident={"canonical_weights":weights[row["weight"]]["canonical_sha256"],
                   "backend":row["backend"],"rule":row.get("rule"),
                   "epsilon":1e-5 if row["backend"].startswith("torch") else None,
                   "engine_sha256":sha(bound["rowwise_engine.py"]),"forward_sha256":sha(bound["forward.py"]),
                   "runtime_identity_sha256":sha(runtime_raw),"batch_size":1}
            digest=sha(json.dumps(ident,sort_keys=True,separators=(",",":")).encode())
            identity={"sha256":digest,"identity":ident}
            assert identity==pre["endpoint_identities"][label]==r["endpoints"][label]["policy_identity"]
            identities[label]=identity
            if digest in first:aliases[label]=first[digest]
            else:first[digest]=label
        assert aliases==endpoint_spec["expected_identity_aliases"]==pre["identity_aliases"]==r["identity_aliases"]
        assert len(aliases)==4 and len(first)==11
        lineage=loads(bound["SIX_SELECTION_LINEAGE.json"])
        assert sha(bound["SIX_SELECTION_LINEAGE.json"])==pre["six_family_lineage_sha256"]==endpoint_spec["six_family_lineage_sha256"]
        assert lineage["status"]=="complete" and len(lineage["selected_bindings"])==6
        for label,selection in lineage["selected_bindings"].items():
            row=next(row for row in spec if row["label"]==label)
            w=endpoint_spec["weights"][row["weight"]]
            assert all(selection[key]==w[key] for key in ("bytes","sha256","canonical_sha256"))
        assert len([row for row in spec if row["role"]=="causal_control"])==4
        assert len([row for row in spec if row["role"]=="candidate"])==10
        assert r["training_steps"]==r["final_test_worlds"]==r["parameter_edits"]==0
        assert r["no_backend_or_weight_selection_from_development_results"] is True
        closure=loads(read(u/"evidence_closure_v1/NATIVE_CLOSURE.json",p["native_closure_sha256"]))
        cfiles={name:read(u/"evidence_closure_v1"/name,pin) for name,pin in closure["files"].items()}
        status=loads(cfiles["NATIVE_STATUS.json"]);request=loads(cfiles["NATIVE_REQUEST.json"])
        assert status["job_id"]==request["job_id"]==closure["original_job_id"]==p["original_native_job"]
        assert status["launch_nonce"]==request["launch_nonce"]
        assert status["state"]=="succeeded" and status["exit_code"]==0 and not status["timed_out"]
        assert status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"]
        assert request["timeout_seconds"]==1200 and request["cpu_quota_percent"]==100 and request["memory_max_bytes"]==8589934592
        assert request["args"][-1]==p["original_source_freeze_sha256"]
        assert len(cfiles["NATIVE_STDERR.log"])==0
        native_stdout=loads(cfiles["NATIVE_STDOUT.log"])
        assert native_stdout["archive"]=={"bytes":len(evidence_raw),"sha256":sha(evidence_raw)}
        hreceipt=loads(contents["H_RECEIPT.json"])
        assert hreceipt["error"] is None and hreceipt["science_exit_code"]==0 and hreceipt["science_started"] is True
        assert hreceipt["outcome"]["status"]=="qualification_complete"
        assert hreceipt["outcome"]["scientific_result"]=={"bytes":len(contents["work/output/RESULT.json"]),"sha256":p["result_sha256"]}
        assert len(hreceipt["children"])==2 and all(c["requested"] and c["returned"] and c["returncode"]==0 for c in hreceipt["children"])
        assert hreceipt["cost"]["new_training_steps"]==hreceipt["cost"]["new_final_worlds"]==0
        phase="stored_probes_episodes_and_counters"
        bridge=loads(contents["work/output/ORIGINAL_ENGINE_BRIDGE.json"])
        assert len(bridge)==4
        bridge_decisions=sum(len(row["actions"]) for row in bridge)
        seen_initial={};all_records={};summary=[];final_count_checks=[];episode_ledgers={};probe_total=episode_total=element_count=0
        global_ledger=Counter()
        healthy_torch_modules=("obj_emb","col_emb","state_emb","word_emb","instr","conv1","film1","conv2","film2","fc","ln","head")
        assert sha(bound["official/weightcode/models/e14_policy.py"])==p["pinned_policy_source_sha256"]
        assert validator.POLICY_SOURCE_SHA256==p["pinned_policy_source_sha256"]
        assert tuple(validator.MODULES)==healthy_torch_modules
        expected_fields={"seeds":np.dtype("int64"),"success":np.dtype("bool"),"length":np.dtype("int64"),
          "article":np.dtype("int64"),"obj_type":np.dtype("int64"),"obj_color":np.dtype("int64"),
          "n_pickups":np.dtype("int64"),"decision_attempts":np.dtype("int64"),"numerical_failure":np.dtype("bool"),
          "failure_stage":np.dtype("U64"),"failure_nonfinite_values":np.dtype("int64"),
          "initial_row_sha256":np.dtype("U64"),"terminated":np.dtype("bool"),"truncated":np.dtype("bool")}
        for operation in ("make","reset","step","close"):
            for side in ("requested","returned"):expected_fields[operation+"_"+side]=np.dtype("int64")
        for endpoint in spec:
            budget(p)
            label=endpoint["label"];entry=r["endpoints"][label]
            assert entry["role"]==endpoint["role"] and entry["qualified"] is True
            if label in aliases:
                assert entry["alias_of"]==aliases[label]
                assert entry["added_model_calls"]==entry["added_worlds"]==0
                assert not any(name.startswith("work/output/"+label+"/") for name in contents)
                summary.append({"label":label,"alias_of":aliases[label],"added_probes":0,"added_episodes":0,"qualified":True})
                continue
            prefix="work/output/"+label+"/"
            assert loads(contents[prefix+"RESULT.json"])==entry
            counts=loads(contents[prefix+"FINAL_COUNTERS.json"])
            assert counts==entry["counts"]
            probes=loads(contents[prefix+"PROBES.json"])
            pa=arrays(contents[prefix+"PROBE_ARRAYS.npz"])
            records=[loads(line) for line in contents[prefix+"EPISODES.jsonl"].splitlines()]
            dev=arrays(contents[prefix+"DEVELOPMENT.npz"])
            assert len(probes)==101 and [row["index"] for row in probes]==list(range(101))
            assert len(records)==256 and set(dev)=={m+"_"+f for m in ("old","new") for f in expected_fields}
            stages=Counter();probe_failed=0
            for i,row in enumerate(probes):
                rowprefix=f"row{i:03}_";trace={k[len(rowprefix):]:v for k,v in pa.items() if k.startswith(rowprefix)}
                if row["numerical_failure"]:
                    probe_failed+=1;stages[row["failure_stage"]]+=1
                    assert row["failure_nonfinite_values"]>0
                    if row["failure_stage"]=="parameter_cast":
                        assert trace=={} and row["failure_nonfinite_values"]==entry["load_summary"]["nonfinite_parameters"]
                    elif row["failure_stage"]=="fc.output":
                        assert set(trace)=={"preFC","preLN"}
                        assert np.isfinite(trace["preFC"]).all()
                        assert int((~np.isfinite(trace["preLN"])).sum())==row["failure_nonfinite_values"]
                    else:
                        raise AssertionError("unregistered retained failure stage")
                else:
                    assert row["failure_stage"]=="" and row["failure_nonfinite_values"]==0
                    assert trace["logits"].shape==(1,7) and np.isfinite(trace["logits"]).all()
                    assert int(np.argmax(trace["logits"][0]))==row["argmax"]
                    assert all(a.shape[0]==1 and np.isfinite(a).all() for a in trace.values())
                    if endpoint["backend"].startswith("torch"):
                        assert set(trace)=={"preFC","preLN","LN_output","LN_cache_output","LN_mean","LN_rstd","logits"}
                        assert same(trace["LN_output"],trace["LN_cache_output"])
                    else:assert set(trace)=={"logits"}
            assert all(k[:7] in {f"row{i:03}_" for i in range(101)} for k in pa)
            assert probe_failed==entry["probe_numerical_failures"]
            actions=decisions=failed=0;outcomes={}
            for mission in ("old","new"):
                selected=[row for row in records if row["mission"]==mission]
                assert [row["seed"] for row in selected]==list(range(4100000,4100128))
                for field,dtype in expected_fields.items():
                    key=mission+"_"+field;json_key="seed" if field=="seeds" else field
                    observed=np.asarray([row[json_key] for row in selected],dtype=dtype)
                    assert dev[key].dtype==dtype and dev[key].shape==(128,) and same(dev[key],observed)
                    element_count+=128
                for row in selected:
                    assert len(row["actions"])==row["length"]==row["step_requested"]==row["step_returned"]
                    assert 0<=row["length"]<=64 and all(type(a) is int and 0<=a<7 for a in row["actions"])
                    assert row["n_pickups"]==sum(a==3 for a in row["actions"])
                    assert row["decision_attempts"]==row["length"]+int(row["numerical_failure"])
                    assert all(row[op+"_"+side]==1 for op in ("make","reset","close") for side in ("requested","returned"))
                    init=(row["initial_row_sha256"],row["article"],row["obj_type"],row["obj_color"])
                    key=(mission,row["seed"])
                    assert len(init[0])==64
                    if key in seen_initial:assert seen_initial[key]==init
                    else:seen_initial[key]=init
                    if row["numerical_failure"]:
                        assert not row["success"] and not row["terminated"] and not row["truncated"]
                        assert row["failure_nonfinite_values"]>0
                        stages[row["failure_stage"]]+=1
                        assert row["failure_stage"] in ("parameter_cast","fc.output")
                    else:
                        assert row["failure_stage"]=="" and row["failure_nonfinite_values"]==0
                        assert row["terminated"] or row["truncated"]
                    if row["success"]:assert row["terminated"] and not row["numerical_failure"]
                successes=sum(row["success"] for row in selected);nf=sum(row["numerical_failure"] for row in selected)
                count=sum(row["length"] for row in selected)
                assert entry["outcomes"][mission]=={"successes":successes,"numerical_failures":nf,"episodes":128,"actions":count}
                outcomes[mission]={"successes":successes,"episodes":128,"numerical_failures":nf,"actions":count}
                actions+=count;decisions+=sum(row["decision_attempts"] for row in selected);failed+=nf
            all_records[label]=records
            extra=bridge_decisions if label=="base" else 0
            attempted=101+decisions+extra;nf=probe_failed+failed;valid=attempted-nf;load_rejected=stages["parameter_cast"]
            expected_counts={"decision_attempts":attempted,"full_model_requested_rows":attempted-load_rejected,
                             "full_model_returned_rows":valid,"valid_decisions":valid,
                             "nonfinite_decisions":nf,"parameter_load_rejected_decisions":load_rejected}
            if endpoint["backend"].startswith("torch"):
                expected_counts.update(partial_LN_cache_requested_calls=valid,partial_LN_cache_returned_calls=valid)
                assert entry["load_summary"]["epsilon"]==1e-5 and entry["load_summary"]["construction_CPU_RNG_restored"] is True
                assert entry["state_seal"]["Torch_RNG_unchanged"] is True
                assert entry["state_seal"]["rng_hash"]==entry["load_summary"]["restored_CPU_RNG_sha256"]
                assert entry["state_seal"]["runtime_parameter_hash"]==entry["load_summary"]["runtime_parameter_hash"]
                assert set(counts["modules"])==set(healthy_torch_modules)
                for module,mc in counts["modules"].items():
                    n=valid if module in ("ln","head") else attempted-load_rejected
                    assert all(mc.get(k,0)==n for k in ("entered","returned","input_checks","output_checks"))
                    assert set(mc)<=set(("entered","returned","input_checks","output_checks"))
            else:
                assert counts["modules"]=={}
                assert entry["state_seal"]["parameter_hash"]==entry["load_summary"]["parameter_hash"]==weights[endpoint["weight"]]["canonical_sha256"]
            assert entry["state_seal"]["parameters_unchanged"] is True
            assert set(counts["decisions"])<=set(expected_counts)
            assert all(counts["decisions"].get(k,0)==v for k,v in expected_counts.items())
            # Deduct only evidenced101 probe prefixes and the4 base bridge records.
            # Qualification preLN maxima are not additive; do not relabel them as episode-only.
            probe_cast=sum(row["failure_stage"]=="parameter_cast" for row in probes)
            probe_fc_bad=sum(row["failure_stage"]=="fc.output" for row in probes)
            probe_good=101-probe_failed
            removed={"decision_attempts":101+extra,"full_model_requested_rows":101-probe_cast+extra,
                     "full_model_returned_rows":probe_good+extra,"valid_decisions":probe_good+extra,
                     "nonfinite_decisions":probe_failed,"parameter_load_rejected_decisions":probe_cast}
            if endpoint["backend"].startswith("torch"):
                removed.update(partial_LN_cache_requested_calls=probe_good,partial_LN_cache_returned_calls=probe_good)
            episode_counts={"decisions":{},"modules":{}}
            for name,value in counts["decisions"].items():
                assert value>=removed.get(name,0)
                episode_counts["decisions"][name]=value-removed.get(name,0)
            assert all(value==0 or name in counts["decisions"] for name,value in removed.items())
            for name,mc in counts["modules"].items():
                per_probe=probe_good+(probe_fc_bad if name not in ("ln","head") else 0)
                episode_counts["modules"][name]={}
                for key,value in mc.items():
                    assert value>=per_probe
                    episode_counts["modules"][name][key]=value-per_probe
            final_view={"role":entry["role"],"load_summary":entry["load_summary"],"state_seal":entry["state_seal"],
                        "counts":episode_counts,"episodes":256}
            for record in records:
                validator.validate_episode(record,record["seed"],record["mission"],endpoint["backend"])
            checked=validator.validate_counts(endpoint,records,final_view,entry)
            final_count_checks.append({"label":label,"episode_result":checked,"deducted_decision_counters":removed,
                                       "probe_prefix_rows":101,"base_bridge_forward_rows":extra})
            episode_ledgers[label]=final_view
            assert entry["finite_on_all_qualification"]==(nf==0)
            assert (nf==0 or endpoint["role"]=="causal_control")
            for k,v in expected_counts.items():global_ledger[k]+=v
            probe_total+=101;episode_total+=256
            summary.append({"label":label,"role":endpoint["role"],"qualified":True,
                            "finite_on_all_qualification":nf==0,"probe_failures":probe_failed,
                            "failure_stages":dict(stages),"outcomes":outcomes,
                            "derived_decision_ledger":expected_counts})
        base_arrays=arrays(contents["work/output/base/PROBE_ARRAYS.npz"])
        original_evidence=arrays(bound["evidence.npz"])
        original_logits=np.concatenate((original_evidence["logits_new"],original_evidence["logits_old"]))
        current_logits=np.concatenate([base_arrays[f"row{i:03}_logits"] for i in range(101)])
        assert original_evidence["x_new"].shape==(37,197) and original_evidence["x_old"].shape==(64,197)
        assert current_logits.dtype==original_logits.dtype==np.float32
        assert current_logits.shape==original_logits.shape==(101,7)
        assert np.array_equal(current_logits,original_logits)
        differing=current_logits.view(np.uint32)!=original_logits.view(np.uint32)
        assert np.all(current_logits[differing]==0) and np.all(original_logits[differing]==0)
        parity=loads(contents["work/output/base/ORIGINAL101_PARITY.json"])
        assert parity["numeric_equal"] is True and parity["different_F32_words"]==int(differing.sum())
        assert {(row["mission"],row["seed"]) for row in bridge}=={(m,s) for m in ("old","new") for s in (4100000,4100001)}
        for row in bridge:
            original=next(r0 for r0 in all_records["base"] if r0["mission"]==row["mission"] and r0["seed"]==row["seed"])
            assert row["actions"]==original["actions"] and row["new_forward_rows"]==len(row["actions"])
            assert row["all_equal"] is True and row["new_episodes"]==1
            assert row["fields"]==["seeds","success","length","article","obj_type","obj_color","n_pickups"]
            assert all(row["operations"][op+"_"+side]==1 for op in ("make","reset","close") for side in ("requested","returned"))
            assert row["operations"]["step_requested"]==row["operations"]["step_returned"]==len(row["actions"])
        assert probe_total==1111 and episode_total==2816 and len(seen_initial)==256
        assert r["progress"]["completed_endpoints"]==labels
        assert r["progress"]["models_constructed"]==6 and r["progress"]["probe_attempts"]==probe_total
        assert r["progress"]["episodes_started"]==r["progress"]["episodes_completed"]==episode_total
        assert r["progress"]["extra_bridge_episodes"]==4
        assert r["progress"]["new_optimizer_steps"]==r["progress"]["new_final_worlds"]==0
        assert r["status"]=="complete" and r["all_15_labels_qualified"] is True
        budget(p)
        assert (root/"SOURCE_SEAL.json").read_bytes()==seal_raw
        assert all((root/name).read_bytes()==raw for name,raw in captured.items())
        assert (u/"SOURCE_FREEZE.json").read_bytes()==frozen_raw and (execution/"MANIFEST.json").read_bytes()==manifest_raw
        assert (execution/"QUALIFICATION_EVIDENCE.zip").read_bytes()==evidence_raw
        report={"schema":"hepta.babyai.rowwise.independent-artifact-audit.v1","status":"ARTIFACT_COHERENCE_PASS",
                "source_seal_sha256":expected_seal,"qualification_source_commit":frozen["commit"],
                "original_native_job":p["original_native_job"],"authoritative_native_completion_verified":True,
                "archive_members_verified":106,"frozen_source_files_verified":len(frozen["files"]),
                "frozen_input_members_verified":len(bound),"weights":weights,"labels":15,
                "unique_identities":11,"identity_aliases":aliases,"endpoint_reports":summary,
                "probe_rows_checked":probe_total,"episode_rows_checked":episode_total,
                "episode_array_elements_compared":element_count,"extra_bridge_episodes":4,"extra_bridge_forward_rows":bridge_decisions,
                "original101_numeric_parity":True,"original101_word_mismatches":int(differing.sum()),
                "probe_LayerNorm_output_cache_words_compared":True,"captured_runtime_native_files":135,
                "global_derived_decision_ledger":dict(global_ledger),"all_episode_lifecycles_verified":True,
                "final_counts_bridge":p["final_counts_bridge"],"final_validate_counts_unique_calls":len(final_count_checks),
                "final_validate_episode_existing_record_calls":episode_total,
                "final_count_checks":final_count_checks,"pinned_model_call_order_verified":True,
                "max_preLN_not_falsely_relabelled_as_episode_only":True,
                "all_four_causal_controls_retained_without_NI_or_promotion":True,
                "new_model_forward_calls":0,"new_activation_calculations":0,"new_worlds":0,"new_fit_calls":0,
                "final1024_accessed":False,"final1024_unlocked":False,
                "limitations":["Episode rewards/actions are not regenerated.","Seven bridge field equality gates are source-reviewed; a second raw copy of those fields is not exported, so only bridge actions and operations are independently recomputed.","Historical binary/environment receipt scope is retained; no new native profile qualification is performed.","Implementation qualification is separate from model quality or final held-out confirmation."],
                "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
                "timing_scope":"Before stdlib/NumPy imports except time; final report serialization excluded."}
        assert len(final_count_checks)==11
        dump(out/"EPISODE_ONLY_COUNTERS.private.json",episode_ledgers)
        pins=dump(out/"INPUT_HASHES.private.json",INPUTS)
        report["all_read_file_hashes"]=pins
        report_pin=dump(out/"RESULT.json",report)
        assert sum(f.stat().st_size for f in out.iterdir()) <= p["resources"]["max_report_bytes"]
        print(json.dumps({"status":report["status"],"report":report_pin,"CPU_seconds":report["CPU_seconds"],"wall_seconds":report["wall_seconds"],"labels":15,"unique":11,"episodes":episode_total,"probes":probe_total}))
    except BaseException:
        dump(out/"FAILURE.json",{"phase":phase,"error":traceback.format_exc(),"new_model_forward_calls":0,"new_worlds":0,"new_activations":0,"CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0})
        raise

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve(),sys.argv[2])
