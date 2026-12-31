"""Freeze source identities and metadata only; no official HIA or Gram execution."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT=Path(__file__).resolve().parent.parent
CANDIDATE=ROOT/"candidate"
EXPECTED_ROOT="/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-raw-f64-bank4-v1-debb7f791085-20261231"
PRIOR=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231")
COMPILER_COMMIT="4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05"
CORE={"bytes":106090,"sha256":"760c724db25024870c14f8724f858dd98fd29c8cee8408361fc123063b44214d"}
BANK_CORE={"bytes":92992,"sha256":"9f5d3aee4ccb3d6da879cb1c997b4c338f9664fde723b3c45bd82325c98a60aa"}
BASELINE={"bytes":7378,"sha256":"662358537b995adbb0ccb96984d29765c39be632e09ad859bae2614ef91ca063"}
LIFECYCLE=("read","digest","write_new","parent_death_guard","constrain","leader_identity",
 "assert_owned_unreaped","terminal_without_reap","group_members","signal_owned_group","finish_owned")

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def bounded_read(path,maximum=16<<20):
    state=path.lstat()
    if not stat.S_ISREG(state.st_mode) or not 0<state.st_size<=maximum:
        raise ValueError("bounded regular input required")
    raw=path.read_bytes();after=path.lstat()
    if len(raw)!=state.st_size or any(getattr(state,k)!=getattr(after,k)
        for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
        raise ValueError("source changed during freeze read")
    return raw

def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as output:
        output.write(raw);output.flush();os.fsync(output.fileno())
    descriptor=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)
    return identity(raw)

def main():
    if str(ROOT)!=EXPECTED_ROOT or (CANDIDATE/"run").exists():
        raise ValueError("fixed new source root required; scientific run must not exist")
    if sys.flags.optimize or any(k.startswith("HEPTA_HIA_") or k in ("LD_PRELOAD","LD_AUDIT") for k in os.environ):
        raise ValueError("foreign selected runtime or optimized assertions")
    sources=("core_author_reference.py","make_unit53_bank4.py","make_raw_f64_bank4.py",
             "check_raw_source_structure.py","bigint_reference.py","bridge_f64_unit_gram9.py",
             "raw_f64_host.py","fixed_unit9_cases.original.py","fixed_raw_f64_cases.py",
             "run_raw_f64_bank4.py","observe_raw_f64_bank4.py","freeze_raw_f64_protocol.py",
             "prepare_raw_source.py")
    pins=[]
    for name in sources:
        raw=bounded_read(CANDIDATE/name)
        compile(raw,str(CANDIDATE/name),"exec")
        pins.append({"path":"candidate/"+name,**identity(raw)})
    if identity(bounded_read(CANDIDATE/"raw_f64_bank4.core.json"))!=CORE:
        raise ValueError("reviewed generated Core identity")
    if identity(bounded_read(CANDIDATE/"bigint_reference.py"))!=BASELINE:
        raise ValueError("original strong bigint baseline bytes")
    for name in ("raw_f64_bank4.core.json","reference.bank4.core.json","SOURCE_GENERATION_CHECK.json","THEORY_ZH.md","PROTOCOL_ZH.md"):
        pins.append({"path":"candidate/"+name,**identity(bounded_read(CANDIDATE/name))})

    bank_raw=bounded_read(CANDIDATE/"reference.bank4.core.json")
    if identity(bank_raw)!=BANK_CORE:raise ValueError("frozen bank Core")
    original_bank=json.loads(bank_raw);combined=json.loads(bounded_read(CANDIDATE/"raw_f64_bank4.core.json"))
    for name in ("unit53_add_bank4","unit9_finalize_bank4"):
        before=next(f for f in original_bank["functions"] if f["name"]==name)
        after=next(f for f in combined["functions"] if f["name"]==name)
        if before!=after:raise ValueError("private frozen bank helper changed")
    if identity(bounded_read(CANDIDATE/"prepare_raw_source.py"))!={"bytes":10635,"sha256":"31a5f8fbe40afcf68d059e263ddca275bf115bdbeb2d241d5b130274e37dfc6d"}:
        raise ValueError("original raw-byte preparation method pin")

    original=bounded_read(PRIOR/"full_gram_candidate/run_full_gram.py")
    proposed=bounded_read(CANDIDATE/"run_raw_f64_bank4.py")
    original_text=original.decode();proposed_text=proposed.decode()
    a={n.name:ast.get_source_segment(original_text,n) for n in ast.parse(original_text).body if isinstance(n,ast.FunctionDef)}
    b={n.name:ast.get_source_segment(proposed_text,n) for n in ast.parse(proposed_text).body if isinstance(n,ast.FunctionDef)}
    if any(a[name]!=b[name] for name in LIFECYCLE):
        raise ValueError("approved eleven lifecycle bodies changed")
    prior_raw=bounded_read(PRIOR/"full_gram_candidate/protocol.private.json")
    if identity(prior_raw)!={"bytes":11834,"sha256":"39dd7e2a4fa600b0c35ebf89369bedba5b235d29bc611795b2dc16653b69caf0"}:
        raise ValueError("original full-Gram source protocol identity")
    prior=json.loads(prior_raw)
    for item in prior["inputs"]:
        if identity(bounded_read(PRIOR/item["path"]))!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("old source binding changed")
    manifest_raw=bounded_read(PRIOR/"compiler_manifest.private.json")
    if identity(manifest_raw)!={"bytes":16100,"sha256":"dbeec747ad32590b41b41a631aad0efdb1600601b50feabd862eccf5ccd537b2"}:
        raise ValueError("original compiler manifest")
    manifest=json.loads(manifest_raw)
    if manifest["commit"]!=COMPILER_COMMIT or manifest["file_count"]!=55 or manifest["total_bytes"]!=748849:
        raise ValueError("fixed 55-source compiler closure")
    for item in manifest["files"]:
        if identity(bounded_read(PRIOR/"compiler/Hepta"/item["path"]))!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("compiler closure member changed")
    host=json.loads(bounded_read(PRIOR/"host_audit.rog.private.json"))
    for item in [host["python"],host["ld"],*host["link_dependencies"]]:
        if identity(bounded_read(Path(item["path"])))!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("fixed same-ROG host dependency")
    if Path(sys.executable).resolve()!=Path(host["python"]["path"]):
        raise ValueError("same admitted ROG Python required")

    old_result=bounded_read(PRIOR/"full_gram_candidate/run/actual/result.private.json")
    if identity(old_result)!={"bytes":9901,"sha256":"d4e2134c8a6d565f1e625a0c8648068038a0c3eee7d2db5c7a01f74abd7ce967"}:
        raise ValueError("original complete result")
    old_terminal=json.loads(bounded_read(PRIOR/"full_gram_candidate/run/actual/terminal.private.json"))
    if (old_terminal["terminal_confirmed"] is not True or old_terminal["exit_code"]!=0
        or old_terminal["result_identity"]!=identity(old_result)
        or old_terminal.get("cleanup_error") or old_terminal.get("supervisor_error") or old_terminal.get("timed_out")):
        raise ValueError("original terminal identity")
    old_image=bounded_read(PRIOR/"full_gram_candidate/run/build/full_gram6.so")
    if identity(old_image)!={"bytes":38376,"sha256":"9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61"}:
        raise ValueError("historical image changed; it will not be loaded or rerun")

    prep_raw=bounded_read(ROOT/"inputs/RAW_SOURCE_PREPARATION.private.json")
    prep_identity={"bytes":5397,"sha256":"b6bd3b81ceef61976b5d49665958c4b09c6cb2a87148eac874fe354e78294d27"}
    if identity(prep_raw)!=prep_identity:raise ValueError("retained completed original-byte preparation")
    prep=json.loads(prep_raw)
    if (prep["schema"]!="pft.original-F64-prefix-preparation.v1"
        or prep["status"]!="COMPLETED_ORIGINAL_F64_BYTE_BINDING"
        or any(prep[k]!=0 for k in ("native_calls","Gram_evaluations","matrix_operations","model_loads","model_forwards","training_steps"))):
        raise ValueError("preparation scope")
    expected_records=(
      ("configured_parent",8208,"db8a846f49cddef99a7b3db29d3cd439e8bd39cb8fbfa2cb053a2b74bade3c94",40145,"6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8",40652,"87d51412ee453c002cef5ff4bfdd64ad0d28a0e725226813239c1649d9f717c9"),
      ("latest_retained",8208,"729fe4f859eec995514bf7f4c827576e29738bdd5c4de2b669d420e58dfd7332",40151,"acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c",40653,"02e29570ab6317d250f1723b2ded822a4cf97b9776b41d586f2577be7e52aa31"))
    records=[]
    for index,(parent,size,sha,old_size,old_sha,wide_size,wide_sha) in enumerate(expected_records):
        name=parent+".original_f64_first32x32.bin"
        raw=bounded_read(ROOT/"inputs"/name)
        if identity(raw)!={"bytes":size,"sha256":sha} or raw[:16]!=(32).to_bytes(8,"little")*2:
            raise ValueError("original F64 raw source bytes")
        binding=prep["parents"][index]
        if (binding["parent"]!=parent or binding["input"]!={"filename":name,"bytes":size,"sha256":sha,
                "schema":"pft.original-binary64-le-unit-Gram-source124.v1"}
            or binding["all_original_B_values_checked_finite"]!=172032
            or binding["selected_integer_equalities"]!=1024):
            raise ValueError("raw source prior admission binding")
        old_name=parent+".B_first32x32.private.json"
        lifted=bounded_read(ROOT/"inputs"/old_name)
        if identity(lifted)!={"bytes":old_size,"sha256":old_sha}:raise ValueError("prior lift byte identity")
        data=json.loads(lifted)
        if (data["schema"]!="pft.original-B-trigram-lift-record.v1" or data["integer_weights"]!=["1"]*32
            or data["source_identity"]!=binding["source_identity"]
            or data["basis_array_identity"]!=binding["basis_array_identity"]):
            raise ValueError("original B and raw input common source")
        records.append({"parent":parent,"path":"inputs/"+name,**identity(raw),
            "source_binding":binding,"expected_output_identity":{"bytes":wide_size,"sha256":wide_sha},
            "old_lift":{"path":"inputs/"+old_name,**identity(lifted),
                "header":{k:v for k,v in data.items() if k not in ("signed_rows","integer_weights")}}})
        pins+=[{"path":"inputs/"+name,**identity(raw)},{"path":"inputs/"+old_name,**identity(lifted)}]
    source_preparation={"path":"inputs/RAW_SOURCE_PREPARATION.private.json",**identity(prep_raw)}
    pins.append(source_preparation)
    def phase(cpu,hard,wall,memory):
        return {"CPU":[cpu,hard],"AS":[memory,memory],"FSIZE":[4194304,4194304],
                "NOFILE":[128,128],"CORE":[0,0],"wall_seconds":wall,"affinity_count":1,"nice":15}
    protocol={
      "schema":"pft.hia-raw-f64-bank4.rog.v1","root":str(ROOT),
      "candidate_id":"pft-hia-raw-f64-bank4-v1-20261231",
      "state_at_freeze":"SOURCE_ONLY_NO_OFFICIAL_HIA_OR_NATIVE",
      "prior_scope":str(PRIOR),"prior_protocol_sha256":identity(prior_raw)["sha256"],
      "compiler_commit":COMPILER_COMMIT,"compiler_manifest":identity(manifest_raw),
      "compiler_root":str(PRIOR/"compiler/Hepta"),"linker":prior["linker"],
      "source_owner":"unselected hosted Python reference wrapper from the fixed55 closure",
      "external_exports":[["pft_unit_f64_bytes_gram9",46656]],
      "internal_helpers_exported":False,"internal_helpers_require_main_producer_preconditions":True,
      "inputs":pins,"records":records,"source_preparation":source_preparation,
      "source_preparation_archive":{"bytes":96083,"sha256":"770064fba3a62e8a0233d8d1c36ab3760832def75595568aa4113fcdbeaa2bf0"},"native_call_cap":82,"qualification_calls":72,
      "valid_cases":26,"external_refusals":46,"host_refusals":20,"actual_native_calls":10,
      "warmups_per_parent":1,"measured_repetitions":4,
      "warmup_order":["native_raw_f64_bank4","python_rowwise","python_columnsum"],
      "measured_order":[["native_raw_f64_bank4","python_rowwise","python_columnsum"],
                       ["python_columnsum","python_rowwise","native_raw_f64_bank4"],
                       ["native_raw_f64_bank4","python_columnsum","python_rowwise"],
                       ["python_rowwise","python_columnsum","native_raw_f64_bank4"]],
      "unit_weights":True,"source_exponent":124,"denominator_exponent":248,"m_max":32,"k_max":33,
      "domain":"finite original IEEE754 binary64, abs(x)<1 and 2^124*x integer; both signed zeros accepted",
      "input_schema":"pft.original-binary64-le-unit-Gram-source124.v1",
      "general124_domain":False,"old_packed_ABI_reused":False,
      "signed_zero_input_words":["0000000000000000","8000000000000000"],
      "nonzero_exponent_bits_inclusive":[899,1022],"all_numeric_validation_before_workspace_writes":True,
      "workspace_bytes":46656,"canonical_words":5610,"scratch_words":222,
      "source_input_max_bytes":8464,"output_radix_bits":31,"output_limbs":9,"top_digit_strict_bound":32,
      "per_product_absolute_strict_bound":"2^248","any_32row_signed_prefix_absolute_strict_bound":"2^253",
      "arbitrary_weights_supported":False,
      "phases":{"prepare":phase(5,6,20,536870912),"build":phase(30,31,60,1073741824),
                "qualify":phase(20,21,45,536870912),"actual":phase(10,11,30,536870912)},
      "artifact_total_limit_bytes":16777216,"max_artifact_bytes":1048576,
      "artifact_counting":"All candidate/run and candidate/observers prefix files plus final1MiB reserve, post-write checked.",
      "required_free_bytes_before_first_phase":17825792,
      "execution_admission":{"required_interface":"h.process_start","configured_host":"rog",
          "external_receipt_required":True,"Colab_or_Kaggle":False,
          "external_timeout_seconds_by_phase":{"prepare":40,"build":80,"qualify":65,"actual":50},
          "external_memory_max_bytes":1610612736,"external_cpu_quota_percent":100,"external_nice":15},
      "cost_scope":{"prepare_exact_bigint_Grams":26,"qualify_new_bigint_Grams":0,
          "actual_exact_bigint_Grams":20,"new_bigint_Gram_total_upper_bound":46,
          "new_compile_total_upper_bound":1,"new_native_total_upper_bound":82,
          "timing":"four measured same-source paths per algorithm; one warmup each is separately counted",
          "baseline":"Both start same original F64 bytes; unpack/ldexp/int admission then two frozen original bigint algorithms and unchanged globals",
          "caching":"No per-algorithm decoded/packed/intermediate cache; same immutable raw bytes held for all paths; no packed bank4 intermediate run",
          "shared_serialization":"same host-wide decimal JSON for all paths",
          "outer_cost":"recursive owned process costs; later packaging measured separately",
          "CPU_limits_note":"Per-process rlimits; linker inherits. Sum65/69 is not a claimed aggregate process-tree CPU quota.",
          "new_compile_cost_included_in_end_to_end_or_amortized_claim":False},
      "explicit_nonclaims":["no new self-hosted compiler qualification","no full 768x224 physical prior",
          "no Typed source admission replacement","no distributed training speedup","no Colab admission",
          "no old R2/full48+4/Unit9/CSE rerun","no automatic performance conclusion from one-call design",
          "no model loads, forwards or training","no general124-bit support"],
      "historical_image_identity_only":identity(old_image),"historical_actual_result":identity(old_result),
      "lifecycle_functions_exact":{name:identity(a[name].encode()) for name in LIFECYCLE},
      "failure_policy":"One source-frozen attempt per phase; persist failure/prefix. Never overwrite or auto-replay.",
      "review_gate":"Root reviews complete new source and actual frozen protocol before prepare/build/qualify/actual."
    }
    pin=write(CANDIDATE/"protocol.private.json",protocol)
    receipt={"schema":"pft.hia-raw-f64-bank4-freeze.v1","protocol":pin,
        "source_pins":pins,"core":CORE,"unchanged_bank_helpers_from":BANK_CORE,"unchanged_bigint_reference":BASELINE,
        "compiler_manifest":identity(manifest_raw),"host_python":host["python"],
        "approved_lifecycle_functions_unchanged":11,
        "source_syntax_only":True,"official_HIA_verifier_calls":0,"HIA_compile_calls":0,
        "native_calls":0,"Gram_evaluations":0}
    write(CANDIDATE/"FREEZE_RECEIPT.private.json",receipt)
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
