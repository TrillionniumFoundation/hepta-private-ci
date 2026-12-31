"""Assemble reviewed source and fixed prior capsule bytes; never import scientific modules."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import stat
import time
import zipfile

SOURCE_PINS = {
 "science/compressed_projection.py":"6137dcc3acf47f1b6b0f61216df9d514983375ac435178671b04a132d0c8c67b",
 "science/greedy_loader_compat.py":"0dbf91e380cfb0aa36fb8f657c302d8ff4da6b956b50503c54e924c4a4ef374b",
 "science/greedy_io.py":"4ff8ea05f59a7e08cea6f30ee0717671acc144513d900afbe2cddddd605eed2e",
 "science/kl_io.py":"9ae8514dd2ccdbc0a9995d9bab302b7a26267689b66df9d0ace1c73955818db2",
 "science/kl_candidate.py":"da8e8d2d4f78acdda7f469412db8f52159c44e72c2d6f519b0b0b8a414712bcd",
 "science/kl_metadata.py":"deeb900e9a85cbcede3003ee471190906ae1f2feb939d331cceb2c9d3007a913",
 "science/kl_metrics.py":"8c0042d649f7b30ac35aa09ece2ff56f2738f268b0a89a4d717e3ed5b10de7c3",
 "science/kl_native.py":"0383478906db08ab9ad05c249c8a4cd08397880cf9b28b7d575d132466b1da86",
 "science/run_kl_comparison.py":"4a2cf750e27d5e936a5546cb90099619afcdb437be4f5f5a549292641794e46d",
 "phase_bootstrap.py":"5c232d22849a8c4b47d01963b569ae3be9c24ae1d76959290456737cce1ec7bd",
 "pre_fetch_environment.py":"c8289f36252acd44517a0a3a64b4fba4d6ba8da293850abd8f8e0d856d950272",
 "public_asset_fetch.py":"b7e94a546b1c71397782acafe79344e9c3ec700812e70f78b9771903e3ef27f1",
 "wire_process_cleanup_v2.py":"68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"}
DATA_PINS = {
 "config.json":(698,"f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17"),
 "data/RETENTION_TEXTS_V1.json":(3079,"ee27508a9bf432dfa451ad00ed9348456c8eacb59778e203fb19903ef5b37af4"),
 "data/SOFTWARE_LOCK.json":(1399,"834f679c544e2917d9ead0e729446678a81ede6f3f351493e9b9ceab35ef8836"),
 "data/ORIGINAL_ASSETS_MANIFEST.json":(984,"cdc53a4dba8a2b1ed7deaca4a02e471bc524d5e36e1b8c7f2e24028399c562e3"),
 "data/CAPSULE.json":(92818,"6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923"),
 "data/CAPSULE_DATA.bin":(26296,"de23f8c17c26b7106183dba4110c37f463654532dacfbc55ded68e7cfb8ccdce")}
TEMPLATE_SHA = "2499ada027a57522770cbc067c9e281b491a3f623a874148763db0bdf9858bc4"


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = (json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)
    return identity(raw)


def literal(path, name):
    tree = ast.parse(path.read_bytes())
    nodes = [x.value for x in tree.body if isinstance(x,ast.Assign)
             and len(x.targets) == 1 and isinstance(x.targets[0],ast.Name) and x.targets[0].id == name]
    assert len(nodes) == 1
    return ast.literal_eval(nodes[0])


def main():
    started,cpu = time.monotonic(),time.process_time()
    root = Path(__file__).resolve().parent
    source,built = root/"source",root/"built"
    built.mkdir(exist_ok=False)
    initial = {}
    assert {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()} == set(SOURCE_PINS)|set(DATA_PINS)
    for name,expected in SOURCE_PINS.items():
        raw = (source/name).read_bytes()
        assert identity(raw)["sha256"] == expected,(name,identity(raw))
        ast.parse(raw,filename=name)
        initial[name] = identity(raw)
    for name,(size,sha) in DATA_PINS.items():
        initial[name] = identity((source/name).read_bytes())
        assert initial[name] == {"bytes":size,"sha256":sha},name
    template = (root/"public_kl_bundle.py.in").read_text()
    assert identity(template.encode())["sha256"] == TEMPLATE_SHA
    policy = literal(source/"science/kl_metadata.py","POLICY")
    loader = literal(source/"science/greedy_loader_compat.py","POLICY")
    inputs = {name:initial[name] for name in DATA_PINS if name.startswith("data/")}
    scientific = {"schema":"pft.pythia-kl-comparison-protocol.v1","policy":policy,
        "inputs":inputs,"loader_compatibility":loader,
        "capsule_preparation":{
            "unique_completed_readonly_preparation":True,"source_freeze_sha256":"6fd816ad3f8b90b038a0e835ff57d11138193f55b475e07d09a727dd6c1e9b05",
            "actual_archive_bytes":91023,"actual_archive_sha256":"c7ecd51626bc53bac9cd48a8639d4edbb05956967e87d3637fb3613ef42053bc",
            "original_npz_reads_in_that_prior_preparation":4,"original_npz_reads_in_this_science":0,
            "prior_preparation_cpu_seconds":1.907662,"prior_preparation_wall_seconds":2.067109,
            "prior_preparation_is_not_repeated":True},
        "scope":{
            "fixed_surrogate":"lambda=0, four F64-derived masses represented as exact rationals",
            "f64_approximations":["exp/fsum in prior capsule","alpha","log","two SVDs","F32 storage"],
            "native_f32_global_KL_optimum_claimed":False,
            "native_acceptance":["teacher margin at least 1","32 fitted protections at most 1/5000 with same argmax","four exact greedy sequences including EOS"],
            "new32":"fixed synthetic comparison only; no method/threshold/lambda refit; not an iid or general-knowledge sample",
            "old_v3_patch":"fixed stored patch, never reconstructed",
            "pre_numeric_metadata":"full stdlib source/protocol/capsule contract before first NumPy import",
            "tokenizer":"one exact local tokenizer after official class/version resolution, before model init/decode",
            "new_candidate_freeze":"actual patch bytes read back before first parent_new32 forward",
            "cached_hidden_mismatch":"stop; no extra parent forward",
            "one_completed_negative_result":"valid completed experiment, not a successful candidate"}}
    scientific_pin = write(source/"SCIENTIFIC_PROTOCOL.json",scientific)
    old = json.loads((root.parent/"kl_science_source_recovery_v3/original_v3/EXECUTION_PROTOCOL.json").read_bytes())
    assets = literal(root/"public_kl_bundle.py.in","ASSETS")
    execution = {
        "schema":"pft.pythia-kl-public-execution.v1","status":"FROZEN_SOURCE_NOT_EXECUTED",
        "request_id_proposed":"pft971240-pythia-kl-compare-v1",
        "normal_route":{k:old["normal_route"][k] for k in
            ("profile","contract_sha256","provider","accelerator","limits","network","package_installation",
             "private_input_manifest","source_bytes_cap","private_protocol_flags")},
        "assets":assets,"scientific_protocol":scientific_pin,
        "phase_resources":old["phase_resources"],"phase_wall_seconds":{"fetch":60,"science":480},
        "phase_shared_limits":old["phase_shared_limits"],
        "supervisor":{"phase_admission_wall_seconds":565,"source_archive_bytes":262144,
            "final_actual_py_bytes":262144,"source_unpacked_bytes":524288,"source_member_count":48,
            "metadata_single_file_bytes":1048576,"metadata_total_bytes":1572864,
            "inventory_reserved_bytes":65536,"npz_total_bytes":30671862,
            "outer_zip_overhead_bytes":7574,"result_archive_bytes":32252300,
            "operator_result_bytes":262144,"maximum_two_artifacts_total_bytes":32514444,
            "artifact_member_count":32,"member_name_bytes":80,"compression":"ZIP_STORED",
            "cleanup_each_seconds":5,"all_logs_and_events_count_toward_metadata_cap":True,
            "source_prepost":True,"final_receipt_missing_or_oversize_is_failure":True,
            "late_observed_terminal_is_failure":True,"unknown_child_cpu_rss":None,
            "parent_self_cost":"from main entry through pre-receipt finalization, excludes import/startup and receipt printing/exit",
            "whole_provider_cost":"requires normal provider receipts; not measured by internal clock"},
        "acquisition":{"remote_asset_order":["tokenizer.json","tokenizer_config.json","model.safetensors"],
            "local_config_only":True,"each_remote_attempts_cap":1,"automatic_retries":0,"resumes":0,"range_requests":0,
            "socket_timeout_seconds":15,"redirects_per_asset":4,"http_open_attempts_per_asset":5,
            "final_body_read_cap":"each exact size plus one","successful_body_bytes":30262796,
            "all_cache_data_bytes":30263494,"fixed_revision":policy["model_revision"],
            "origins":"fixed HTTPS huggingface.co/EleutherAI/pythia-14m/resolve/revision/path",
            "redirect_hosts":["huggingface.co","*.huggingface.co","hf.co","*.hf.co"],
            "explicit_auth_or_cookies":False,"normal_proxy_environment_inherited":True,
            "signed_redirect_queries_recorded":False,"physical_network_bytes":None,
            "downloaded_executable_code":False},
        "scientific_budget":{"checkpoint_loads":1,"strict_loads":1,"model_instances":1,
            "tokenizer_init":1,"tokenizer_encode":32,"tokenizer_decode":32,"optimizer_or_backprop_calls":0,
            "stages":{"parent_new32":32,"v3_new32":32,"kl_teacher":12,"kl_protect":32,"kl_free_maximum":12,"kl_new32":32},
            "maximum_forwards":152,"maximum_positions":6594,"actual_position_formula":"450+3*S",
            "candidate_projection_calls":12,"candidate_SVD_calls":2,"candidate_F32_casts":1,
            "candidate_scalar_log_calls":108,"old_parent_or_V3_teacher_protect_free_replays":0,
            "original_npz_decodes":0,"capsule_array_views":8,"new_patch_reload":1},
        "expected_artifacts":["pft971240_pythia_kl_compare_v1/OPERATOR_RESULT.json",
                              "pft971240_pythia_kl_compare_v1/RESULTS_ARCHIVE.zip"],
        "prior_work":{"V3_complete_forwards":112,"V3_complete_positions":900,
            "capsule_preparation_repeated":False,"prior_failures_costs_kept_separate":True,
            "old_unknown_fetch_replayed_or_reconciled":False,"old_unknown_cost":None},
        "qualification":{"new_finite_source_controls":"separate frozen local request, not old suite",
            "local_numpy_controls_not_an_official_Colab_environment_proof":True,
            "normal_science_version_gate_is_retained":True},
        "no_live_configuration_or_permission_changes":True}
    write(source/"EXECUTION_PROTOCOL.json",execution)
    files = {}
    for path in sorted(source.rglob("*")):
        if path.is_file():
            name = path.relative_to(source).as_posix()
            assert name != "SOURCE_FREEZE.json"
            files[name] = identity(path.read_bytes())
    freeze_pin = write(source/"SOURCE_FREEZE.json",{"schema":"pft.pythia-kl-source-freeze.v1","files":files})
    archive_path = built/"PUBLIC_KL_SOURCE_V1.zip"
    with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=False) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                name = path.relative_to(source).as_posix()
                assert name.isascii() and len(name.encode()) <= 80
                info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                info.extra,info.comment = b"",b""
                archive.writestr(info,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    raw = archive_path.read_bytes()
    assert len(raw) <= 262144
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        assert len(infos) <= 48 and sum(i.file_size for i in infos) <= 524288
        assert set(i.filename for i in infos) == set(files)|{"SOURCE_FREEZE.json"}
        assert all(stat.S_ISREG(i.external_attr >> 16) and not i.extra and not i.comment for i in infos)
        for info in infos:
            expected = freeze_pin if info.filename == "SOURCE_FREEZE.json" else files[info.filename]
            assert identity(archive.read(info)) == expected
    markers = {"__PAYLOAD_B85__":base64.b85encode(raw).decode("ascii"),
               '"__PAYLOAD_BYTES__"':str(len(raw)),"__PAYLOAD_SHA__":identity(raw)["sha256"],
               "__FREEZE_SHA__":freeze_pin["sha256"]}
    actual = template
    for before,after in markers.items():
        assert actual.count(before) == 1,before
        actual = actual.replace(before,after)
    assert len(actual.encode()) <= 262144
    ast.parse(actual,filename="PUBLIC_KL_COLAB_V1.py")
    actual_path = built/"PUBLIC_KL_COLAB_V1.py"
    with actual_path.open("x") as stream:
        stream.write(actual)
    assert type(literal(actual_path,"PAYLOAD_BYTES")) is int
    assert literal(actual_path,"PAYLOAD_BYTES") == len(raw)
    assert literal(actual_path,"PAYLOAD_SHA") == identity(raw)["sha256"]
    assert literal(actual_path,"FREEZE_SHA") == freeze_pin["sha256"]
    assert base64.b85decode(literal(actual_path,"PAYLOAD").encode("ascii")) == raw
    after = {name:identity((source/name).read_bytes()) for name in files}
    assert after == files
    manifest = {"schema":"pft.kl-scientific-source-build.v1",
        "source_zip":identity(raw),"actual_py":identity(actual.encode()),
        "source_freeze":freeze_pin,"source_files":files,
        "template":identity(template.encode()),"build_source":identity(Path(__file__).read_bytes()),
        "source_member_count":len(files)+1,"source_unpacked_bytes":sum(x["bytes"] for x in files.values())+freeze_pin["bytes"],
        "source_archive_and_actual_py_each_at_most_262144":True,
        "source_zip_regular_file_mode_explicit":True,
        "compression_used_for_source_only":"DEFLATE; scientific outputs remain ZIP_STORED",
        "source_module_imports":0,"numeric_or_model_calls":0,"qualification_execution":0,
        "original_npz_reads":0,"capsule_binary_semantic_decode":0,
        "assembly_wall_seconds":time.monotonic()-started,"assembly_cpu_seconds":time.process_time()-cpu}
    write(built/"BUILD_MANIFEST.json",manifest)
    print(json.dumps({"status":"source_assembled_not_executed","source_zip":manifest["source_zip"],
                      "actual_py":manifest["actual_py"],"source_freeze":freeze_pin,
                      "source_files":len(files),"source_unpacked_bytes":manifest["source_unpacked_bytes"]},sort_keys=True))


if __name__ == "__main__":
    main()
