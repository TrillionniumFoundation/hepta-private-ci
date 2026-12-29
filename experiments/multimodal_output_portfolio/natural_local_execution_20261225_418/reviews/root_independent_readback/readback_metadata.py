"""Independently check saved metadata, never import a scientific module."""
from decimal import Context, Decimal
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORE = "experiments/multimodal_output_portfolio/natural_memory_decoder_20261225/"
LOCAL = "experiments/multimodal_output_portfolio/natural_local_execution_20261225_418/"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)+"\n").encode()
    (ROOT/name).write_bytes(raw)
    return identity(raw)


raw_files, inventory = {}, []
for name in ["FETCHED_INITIAL.json"]+[f"FETCHED_RESULTS_{i}.json" for i in range(1, 5)]:
    for row in json.loads((ROOT/name).read_text())["records"]:
        found = row["result"]["structuredContent"]
        raw, path = found["content"].encode(), row["spec"]["path"]
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == found["sha"]
        assert path not in raw_files
        raw_files[path] = raw
        target = ROOT/"source"/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        inventory.append({**row["spec"], **identity(raw), "git_blob_sha1": found["sha"], "url": found["display_url"]})
manifest = json.loads(raw_files[CORE+"SOURCE_MANIFEST.json"])
assert identity(raw_files[CORE+"SOURCE_MANIFEST.json"])["sha256"] == "23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526"
for path, raw in raw_files.items():
    if path.startswith(CORE) and not path.endswith("SOURCE_MANIFEST.json"):
        assert identity(raw) == manifest["files"][path[len(CORE):]]
save("FETCH_MANIFEST.json", {"files": inventory})


def result(phase, name):
    return json.loads(raw_files[LOCAL+"results/local_first_v1/"+phase+"/"+name])


train, evaluation, prepare = [result(p, "COMPLETE.json") for p in ("train", "eval", "prepare")]
names = ("legacy_anchor", "memory_anchor", "pooled_step_1_8", "pooled_step_1_32", "pooled_step_1_128", "conditional_step_1_8", "conditional_step_1_32", "conditional_step_1_128")
assert tuple(train["candidate_order"]) == tuple(evaluation["candidate_order"]) == tuple(prepare["candidate_order"]) == names
assert train["candidate_parameters"] == evaluation["candidate_parameters"] == prepare["candidate_parameters"]
assert train["context_order"] == list(range(8,16)) and evaluation["context_order"] == list(range(8))
assert prepare["new_gradients"] == 2 and prepare["new_proposals"] == 6 and prepare["eval_access"] == 0
for phase in (train, evaluation):
    assert phase["completed"] and phase["candidate_words_unchanged"]
    assert phase["actual_trees"] == 64 and phase["soft_trees"] == 56
    assert phase["new_gradients"] == phase["new_proposals"] == 0

panels, checks, eligible, deltas = train["actual"], [], [], {}
context = Context(prec=100)
for i, name in enumerate(names):
    a = panels[name]
    references = () if i == 0 else names[:1] if i == 1 else names[:2]
    current = []
    for baseline in references:
        b = panels[baseline]
        current.append({
            "root_ce_increased": Decimal(a["pooled_ce_decimal"]) > context.add(Decimal(b["pooled_ce_decimal"]), Decimal("0.00000001")),
            "all_modal_means_nondecreasing": all(x+1e-12 >= y for x,y in zip(a["modal_quality"],b["modal_quality"])),
            "nonempty_text_nondecreasing": a["nonempty_text_probability"]+1e-12 >= b["nonempty_text_probability"],
            "valid_four_output_nondecreasing": a["valid_four_output_probability"]+1e-12 >= b["valid_four_output_probability"],
        })
    accepted = all(all(c.values()) for c in current)
    checks.append({"index":i,"name":name,"eligible":accepted,"checks":current})
    if accepted:
        eligible.append(i)
    deltas[name] = [x-y for x,y in zip(a["modal_quality"],panels["memory_anchor"]["modal_quality"])]
chosen = min(eligible,key=lambda i:(Decimal(panels[names[i]]["pooled_ce_decimal"]).copy_negate(),panels[names[i]]["expected_fee"],i))
selection, binding = result("train","TRAIN_SELECTION.json"), result("eval","SELECTION_BINDING.json")
assert selection["decision"]["candidates"] == checks
assert selection["decision"]["selected_index"] == chosen == 1
assert selection["decision"]["selected_name"] == names[chosen] == "memory_anchor"
assert selection["decision"]["evaluation_used"] is False and selection["eval_access"] == 0
seal = identity(raw_files[LOCAL+"results/local_first_v1/train/TRAIN_SELECTION.json"])["sha256"]
assert seal == "30bc9512734537b87e898c759e877f0d614f7983847d2ee929d0737f089869e3"
assert binding["selection"] == selection and binding["selection_sha256"] == seal
assert binding["before_any_development_eval_observation"] is True
assert evaluation["selection"] == selection and evaluation["development_eval_only_report"] is True

live, sizes = {}, []
for call in json.loads((ROOT/"LIVE_METADATA_ORIGINALS.json").read_text())["calls"]:
    data = json.loads(next(c["text"] for c in call["content"] if c["type"]=="text"))
    assert data["truncated"] is False
    for item in data["files"]:
        assert identity(item["text"].encode()) == {"bytes":item["size"],"sha256":item["sha256"]}
        live[item["path"]] = (json.loads(item["text"]),item)
for phase in ("prepare","train","eval"):
    job = f"/home/qian-qi/work/ndu-risk-418b8fb2-20261225/natural_local_cpu600_v1/jobs/{phase}_v1/"
    archive, index = live[job+"originals.index.json"]
    resources, resource_id = live[job+"LOCAL_CHILD_RESOURCES.json"]
    assert resources["observed"]["rlimits"]["FSIZE"] == [4<<20,4<<20]
    assert resources["invocation"] == identity(raw_files[LOCAL+phase+"_v1.invocation.json"])
    assert len(archive["parts"]) == 20 and all(0<=p["bytes"]<=4<<20 for p in archive["parts"])
    assert sum(p["bytes"] for p in archive["parts"]) == archive["archive_bytes"] <= 80<<20
    assert archive["raw_bytes"] <= (40 if phase=="prepare" else 72)<<20
    assert archive["members"] <= 6000 and not archive["failure_prefix"]
    if phase == "prepare":
        raw = raw_files[LOCAL+"results/local_first_v1/prepare/FILE_MANIFEST.json"]
        m = json.loads(raw)
        assert archive["source_file_manifest"] == identity(raw)
        assert max(r["bytes"] for r in m["files"].values()) == 3309076 < 4<<20
        assert archive["raw_bytes"] == m["raw_bytes_before_manifest"]+len(raw)
    else:
        m = result(phase,"MANIFEST_FILE_IDENTITY.json")
        assert archive["source_file_manifest"] == {"bytes":m["size"],"sha256":m["sha256"]}
    execution = result(phase,"LOCAL_EXECUTION.json")
    assert execution["success"] and execution["exit_code"]==0 and not execution["wall_timeout"]
    assert execution["source_input_after_error"] is None and execution["automatic_retry"] is False
    sizes.append({"phase":phase,"archive_bytes":archive["archive_bytes"],"raw_bytes":archive["raw_bytes"],"members":archive["members"],"nonempty_parts":sum(p["bytes"]>0 for p in archive["parts"]),"maximum_part_bytes":max(p["bytes"] for p in archive["parts"]),"index_sha256":index["sha256"],"source_file_manifest":archive["source_file_manifest"],"resources_sha256":resource_id["sha256"],"execution":execution})

rows = []
for name in names+("input_copy_only",):
    a = train["copy_only"] if name=="input_copy_only" else train["actual"][name]
    b = evaluation["copy_only"] if name=="input_copy_only" else evaluation["actual"][name]
    rows.append({"name":name,"train_pooled_ce":a["pooled_ce"],"eval_pooled_ce":b["pooled_ce"],
                 "train_expected_fee":a["expected_fee"],"eval_expected_fee":b["expected_fee"],"selected":name==names[chosen]})
receipt = {"schema":"hepta.natural-local.saved-metadata-readback.v1","status":"passed",
    "result_commit":"54959a5d61c4f460e338b8e4d9b8fe9af2f740ed",
    "core_commit":"a20f39b0358bfd516f9cd217b08cdde7f583448b",
    "selected":names[chosen],"stored_selection_reconstructed_exactly":True,
    "training_to_evaluation_seal_matches":True,"candidate_parameter_identity_maps_match":True,
    "full_candidate_rows":rows,"train_modal_deltas_against_memory_anchor":deltas,
    "journal_and_limit_metadata":sizes,"file_limit_conflict":False,
    "declaration_bound_archive_bytes":(72<<20)+6000*(512+511)+1024,
    "journal_part_contents_independently_rehashed":False,"private_archives_read":0,
    "scientific_payloads_decoded":0,"model_or_scientific_module_imports":0,"new_scientific_calls":0,
    "source_or_originals_modified":False,
    "scope":"Public saved summaries and six small live retained index/resource JSON files. No new score/model/gradient computation; numeric quality not recalculated from media."}
print(json.dumps({"receipt":save("RESULT_READBACK.json",receipt),"selected":names[chosen],
    "file_limit_conflict":False,"public_files_bound":len(inventory),"science_calls":0},sort_keys=True))
