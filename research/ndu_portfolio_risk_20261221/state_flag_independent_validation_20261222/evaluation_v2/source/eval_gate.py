"""Source, old STEP600, new-data and completed-export gates, before array decoding."""
import importlib.util
import json
from pathlib import Path
import sys
from eval_evidence import actual_job, closed_tree, identity, inventory, need, read_pinned

LEGACY_FREEZE = "c1d593b6bcf00d420a4fe2a0e4e14d0bc7d2e8463a90a3c401016aa3276d3307"
LEGACY_PUBLICATION = "420ad63edbf9f38dcf3e43ed33e345ef42c2b278"
LEGACY_RECEIPT = "207b5d9c05f8e6705a9edfdee0f1d53240eef59ecdaf24d3f950f32d597f877d"
LEGACY_GATE = "490496cb4f1969118154dffad286f2904fd3006388d563d9a45013f96353e2b2"
ADAPTER = "d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091"


def source(root, request):
    fid = identity(root / "SOURCE_FREEZE.json")
    need(fid["sha256"] == request["source_freeze_sha256"], "new_science_freeze")
    frozen = json.loads((root / "SOURCE_FREEZE.json").read_bytes())
    need(frozen["schema"] == "hepta.stateflag.mnist-source-freeze.v1", "new_freeze_schema")
    actual = inventory(root)
    need(actual == frozen["files"] | {"SOURCE_FREEZE.json": fid}, "closed_new_source_tree")
    pub = read_pinned(request["source_publication"])
    need(pub["schema"] == "hepta.stateflag.mnist-publication.v1"
         and pub["publication"] == request["publication"] and pub["files"] == actual
         and pub["readback_all_equal"] is True
         and pub["actual_ls_remote"] == dict(exit_code=0, observed_commit=request["publication"]),
         "actual_new_source_publication")
    return dict(files=actual, publication=request["publication"], receipt=request["source_publication"])


def legacy(request):
    root = Path(request["legacy_root"])
    path = root / "execution/state_flag_gate.py"
    need(identity(path)["sha256"] == LEGACY_GATE, "retained_gate_before_import")
    spec = importlib.util.spec_from_file_location("_retained_state_flag_gate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    receipt = Path(request["legacy_publication_receipt"])
    return module.snapshot(root, LEGACY_FREEZE, LEGACY_PUBLICATION, receipt, LEGACY_RECEIPT)


def data(request):
    spec, root = request["data"], Path(request["data"]["root"])
    files = closed_tree(root, spec["manifest"])
    need(set(files) == {"inputs.npz", "targets.npz", "RESULT.json", "MANIFEST.json"}, "prepared_data_files")
    result = json.loads((root / "RESULT.json").read_bytes())
    need(result["schema"] == "hepta.ndu.mnist-test-adapter.v1" and result["complete"] is True
         and result["source_sha256"] == ADAPTER and result["count"] == 10000
         and result["original_test_rows"] == [0, 9999] and result["id_range"] == [2000000, 2009999]
         and result["numpy"] == "2.3.5" and result["python"] == "3.14.4"
         and result["model_forward_calls"] == result["training_updates"] == 0,
         "fixed_prepared_MNIST")
    expected = ((1648877, "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6"),
                (4542, "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6"))
    need([(x["bytes"], x["sha256"]) for x in result["sources"]] == list(expected), "official_test_gzip_pins")
    for name in ("inputs.npz", "targets.npz"):
        need({k: result["files"][name][k] for k in ("bytes", "sha256")} == files[name], "prepared_npz_binding")
    return dict(root=str(root), files=files, actual=actual_job(spec["actual"]))


def exported(request, data_snapshot, legacy_snapshot, source_snapshot):
    spec, root = request["export"], Path(request["export"]["root"])
    actual = actual_job(spec["actual"])
    files = closed_tree(root, spec["manifest"])
    result = json.loads((root / "RUN_RESULT.json").read_bytes())
    saved_request = json.loads((root / "REQUEST.json").read_bytes())
    h_request = read_pinned(spec["actual"]["request"])
    argv = h_request["args"]
    need(argv.count("--request-sha256") == 1
         and argv[argv.index("--request-sha256")+1] == result["request_sha256"]
         and saved_request["mode"] == "export" and saved_request["output"] == str(root)
         and saved_request["data"] == request["data"], "actual_export_request_binding")
    need(result["complete"] is True and result["mode"] == "export" and result["io_errors"] == []
         and result["errors"] == [] and result["before_after_equal"] is True, "export_final_complete")
    need(result["before"]["data"] == data_snapshot and result["before"]["legacy"] == legacy_snapshot
         and result["before"]["source"] == source_snapshot, "same_fixed_data_models_source")
    need(result["science"]["complete"] is True and result["science"]["target_arrays_read"] is False
         and result["science"]["count"] == 10000 and result["science"]["seeds"] == [7103, 8207, 9301],
         "export_scientific_completion")
    expected_names = {"REQUEST.json", "BEFORE.json", "AFTER.json", "EVENTS.jsonl", "RUN_RESULT.json", "MANIFEST.json"}
    for seed in (7103, 8207, 9301):
        saved = json.loads((root / str(seed) / "RESULT.json").read_bytes())
        need(saved["complete"] is True and saved["completed_batches"] == 313
             and saved["before_after_equal"] is True and saved["optimizer_updates"] == 0, "all_seed_exports_complete")
        expected_names |= {str(seed)+"/"+x for x in ("baseline_actor.npz", "edited_actor.npz", "BATCH_EVIDENCE.json", "WORK.json", "RESULT.json")}
        need(len(saved["batch_files"]) == 313, "all_batch_files_recorded")
        for row in saved["batch_files"]:
            name = str(seed)+"/"+row["path"]
            need(files[name] == {k: row[k] for k in ("bytes", "sha256")}, "batch_member_identity")
            expected_names.add(name)
    need(set(files) == expected_names, "complete_export_inventory")
    return dict(root=str(root), files=files, actual=actual)


def snapshot(root, request):
    s, l, d = source(root, request), legacy(request), data(request)
    out = dict(source=s, legacy=l, data=d)
    if request["mode"] == "score":
        out["export"] = exported(request, d, l, s)
    return out


def module_paths(root, old_root, mode):
    names = ["eval_gate", "eval_evidence"]
    names += ["export_core"] if mode == "export" else ["score_core", "score_math", "score_tables"]
    for name in names:
        need(Path(sys.modules[name].__file__).resolve() == root / (name+".py"), "new_module_path:"+name)
    legacy_names = ("model", "path_math", "state_flag_io", "state_flag_kernel", "proposal_masses", "torch_objective")
    if mode == "export":
        for name in legacy_names:
            need(Path(sys.modules[name].__file__).resolve() == old_root / "source" / (name+".py"), "legacy_module_path:"+name)
    else:
        need(not any(name in sys.modules for name in ("torch", *legacy_names)), "score_no_model_or_Torch_import")
    runtime = json.loads((old_root / "execution/RUNTIME.json").read_bytes())
    for name in (("numpy", "torch") if mode == "export" else ("numpy",)):
        pkg = runtime["packages"][name]
        path = str(Path(sys.modules[name].__file__).resolve())
        need(sys.modules[name].__version__ == pkg["version"]
             and any(x["resolved"] == path for x in pkg["files"]), "retained_package_entry:"+name)
