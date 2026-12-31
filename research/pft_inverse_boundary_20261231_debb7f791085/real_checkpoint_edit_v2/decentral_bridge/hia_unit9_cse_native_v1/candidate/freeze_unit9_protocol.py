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
EXPECTED_ROOT="/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-unit9-cse-native-v1-debb7f791085-20261231"
PRIOR=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231")
COMPILER_COMMIT="4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05"
CORE={"bytes":408018,"sha256":"2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089"}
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
    sources=("core_author_reference.py","make_f64_unit_gram9.py","bigint_reference.py",
             "bridge_f64_unit_gram9.py","fixed_unit9_cases.py","run_unit9.py",
             "observe_unit9.py","freeze_unit9_protocol.py","transform_local_cse.py","check_cse_candidate.py")
    pins=[]
    for name in sources:
        raw=bounded_read(CANDIDATE/name)
        compile(raw,str(CANDIDATE/name),"exec")
        pins.append({"path":"candidate/"+name,**identity(raw)})
    if identity(bounded_read(CANDIDATE/"unit_f64_gram9.core.json"))!=CORE:
        raise ValueError("reviewed generated Core identity")
    if identity(bounded_read(CANDIDATE/"bigint_reference.py"))!=BASELINE:
        raise ValueError("original strong bigint baseline bytes")
    for name in ("unit_f64_gram9.core.json","THEORY_ZH.md","PROTOCOL_ZH.md",
                 "CHECKED_MUL_FAILURE_SEMANTICS_ZH.md","CHECKED_MUL_FAILURE_COVERAGE.json",
                 "SEMANTICS_ZH.md","FULL_PATH_COST_PLAN_ZH.md"):
        pins.append({"path":"candidate/"+name,**identity(bounded_read(CANDIDATE/name))})

    origin_pins={
        "original.unit_f64_gram9.core.json":{"bytes":165750,"sha256":"293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f"},
        "NODE_MAP.json":{"bytes":323672,"sha256":"8bdca1d338cca719b40817227e175e821f0613db3745be8e7478dd10ea2c1832"},
        "STRUCTURAL_CHECK.json":{"bytes":10582,"sha256":"120a7b3c3ab8704f4469c4f15cf5faac2899f6f76d9c6aeb949872c958a68af2"},
        "SOURCE_REFUSALS.json":{"bytes":909,"sha256":"8ac68e7eee45300f96b59913d6ad75db268af1567e5df2c3bde6159645082c25"}}
    for name,expected in origin_pins.items():
        if identity(bounded_read(CANDIDATE/name))!=expected:
            raise ValueError("reviewed CSE source-only origin differs")
        pins.append({"path":"candidate/"+name,**expected})
    source_check=json.loads(bounded_read(CANDIDATE/"STRUCTURAL_CHECK.json"))
    if (source_check["candidate_sha256"]!=CORE["sha256"] or source_check["original_nodes"]!=1227
        or source_check["retained_nodes"]!=985 or source_check["removed_by_opcode"]!={"const":220,"int.mul.checked":22}):
        raise ValueError("CSE origin counts/binding")
    failure_proof=json.loads(bounded_read(CANDIDATE/"CHECKED_MUL_FAILURE_COVERAGE.json"))
    if (failure_proof["candidate_sha256"]!=CORE["sha256"] or failure_proof["additional_native_calls"]!=0
        or failure_proof["reuse_counts"]!={"product_low":4,"accumulator_add":9,"accumulator_subtract":9}
        or failure_proof["product"]["max_byte_offset"]!=46288
        or failure_proof["accumulator"]["max_byte_offset"]!=44872):
        raise ValueError("fixed source-level failure coverage")

    original=bounded_read(PRIOR/"full_gram_candidate/run_full_gram.py")
    proposed=bounded_read(CANDIDATE/"run_unit9.py")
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

    old_unit9=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-unit-f64-gram9-v1-debb7f791085-20261231")
    unit9_history_pins={
      "candidate/protocol.private.json":{"bytes":15851,"sha256":"6c508369bce379e29cb500d67df665c0c8e79ec7e532d2e988b67a94f7412279"},
      "candidate/run/actual/result.private.json":{"bytes":27940,"sha256":"24c42eb139c85b808a9b4de5a7538c4b5c9e012f63447356a832ec71148ce1c9"},
      "candidate/run/actual/terminal.private.json":{"bytes":908,"sha256":"60c5b45fc9ec786f1138b794ab8077920778bb5c96080c94df06ff641a1256ba"},
      "candidate/run/build/unit_f64_gram9.so":{"bytes":71152,"sha256":"93a33778547d0d1b8af9bfe3660e2c0bc4ef0755ebddede83d840f75a645fd55"}}
    for path,expected in unit9_history_pins.items():
        if identity(bounded_read(old_unit9/path))!=expected:
            raise ValueError("original Unit9 completed evidence identity")
    unit9_terminal=json.loads(bounded_read(old_unit9/"candidate/run/actual/terminal.private.json"))
    if (unit9_terminal["terminal_confirmed"] is not True or unit9_terminal["exit_code"]!=0
        or unit9_terminal["result_identity"]!=unit9_history_pins["candidate/run/actual/result.private.json"]):
        raise ValueError("original Unit9 terminal")

    expected_records=(
      ("configured_parent.B_first32x32.private.json",40145,"6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8"),
      ("latest_retained.B_first32x32.private.json",40151,"acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c"))
    records=[]
    for name,size,sha in expected_records:
        raw=bounded_read(ROOT/"inputs"/name)
        if identity(raw)!={"bytes":size,"sha256":sha}:
            raise ValueError("original B record bytes")
        data=json.loads(raw)
        if data["schema"]!="pft.original-B-trigram-lift-record.v1" or data["integer_weights"]!=["1"]*32:
            raise ValueError("original unit source schema")
        records.append({"path":"inputs/"+name,**identity(raw),
            "header":{k:v for k,v in data.items() if k not in ("signed_rows","integer_weights")}})
    pins+=[{k:r[k] for k in ("path","bytes","sha256")} for r in records]
    def phase(cpu,hard,wall,memory):
        return {"CPU":[cpu,hard],"AS":[memory,memory],"FSIZE":[4194304,4194304],
                "NOFILE":[128,128],"CORE":[0,0],"wall_seconds":wall,"affinity_count":1,"nice":15}
    protocol={
      "schema":"pft.hia-unit-f64-gram9.rog.v1","root":str(ROOT),
      "candidate_id":"pft-hia-unit9-cse-native-v1-20261231",
       "implementation_change":"same-block const and typed checked-mul CSE only",
       "cse_origin":origin_pins,
       "cse_original_Core":origin_pins["original.unit_f64_gram9.core.json"],
       "cse_candidate_Core":CORE,
       "checked_mul_failure_coverage":failure_proof,
       "historical_unit9_identity_only":unit9_history_pins,
      "state_at_freeze":"SOURCE_ONLY_NO_OFFICIAL_HIA_OR_NATIVE",
      "prior_scope":str(PRIOR),"prior_protocol_sha256":identity(prior_raw)["sha256"],
      "compiler_commit":COMPILER_COMMIT,"compiler_manifest":identity(manifest_raw),
      "compiler_root":str(PRIOR/"compiler/Hepta"),"linker":prior["linker"],
      "source_owner":"unselected hosted Python reference wrapper from the fixed55 closure",
      "external_exports":[["pft_unit_f64_gram9",46656]],
      "internal_helpers_exported":False,"internal_helpers_require_main_producer_preconditions":True,
      "inputs":pins,"records":records,"native_call_cap":76,"qualification_calls":66,
      "valid_cases":24,"external_refusals":42,"host_refusals":20,"actual_native_calls":10,
      "warmups_per_parent":1,"measured_repetitions":4,
      "warmup_order":["native_unit9","python_rowwise","python_columnsum"],
      "measured_order":[["native_unit9","python_rowwise","python_columnsum"],
                       ["python_columnsum","python_rowwise","native_unit9"],
                       ["native_unit9","python_columnsum","python_rowwise"],
                       ["python_rowwise","python_columnsum","native_unit9"]],
      "unit_weights":True,"source_exponent":124,"denominator_exponent":248,"m_max":32,"k_max":33,
      "domain":"zero or signed odd<=2^53-1, shift0..123, bitlen(odd)+shift<=124",
      "general124_domain":False,"packed_reserved_high_bits":3,"canonical_zero_word":0,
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
      "cost_scope":{"prepare_exact_bigint_Grams":24,"qualify_new_bigint_Grams":0,
          "actual_exact_bigint_Grams":20,"new_native_total_upper_bound":76,
          "timing":"four measured same-source paths per algorithm; one warmup each is separately counted",
          "baseline":"Two byte-identical frozen original bigint algorithms and their unchanged globals",
          "shared_serialization":"same host-wide decimal JSON for all paths",
           "input_cache_policy":"No new cache; original exact admission/pack remains inside each native timed call",
           "allocation_policy":"Original new guarded allocations and complete snapshots inside each timed call",
           "baseline_cache_permissions":"Both Python paths retain original source and globals; neither receives additional caching",
           "full_inprocess_uncached_input_path_preserved":True,
          "outer_cost":"recursive owned process costs; later packaging measured separately",
          "CPU_limits_note":"Per-process rlimits; linker inherits. Sum65/69 is not a claimed aggregate process-tree CPU quota.",
          "new_compile_cost_included_in_end_to_end_or_amortized_claim":False},
      "explicit_nonclaims":["no new self-hosted compiler qualification","no full 768x224 physical prior",
          "no Typed source admission replacement","no distributed training speedup","no Colab admission",
          "no old R2 or full48+4 rerun","no automatic performance conclusion from one-call design",
          "no model loads, forwards or training","no general124-bit support",
           "no old Unit9 qualification or actual native replay","no amortized or cached timing claim",
           "no extra trap witness compilation or native invocation"],
      "historical_image_identity_only":identity(old_image),"historical_actual_result":identity(old_result),
      "lifecycle_functions_exact":{name:identity(a[name].encode()) for name in LIFECYCLE},
      "failure_policy":"One source-frozen attempt per phase; persist failure/prefix. Never overwrite or auto-replay.",
      "review_gate":"Root reviews complete new source and actual frozen protocol before prepare/build/qualify/actual."
    }
    pin=write(CANDIDATE/"protocol.private.json",protocol)
    receipt={"schema":"pft.hia-unit9-cse-freeze.v1","protocol":pin,
        "source_pins":pins,"core":CORE,"unchanged_bigint_reference":BASELINE,
        "compiler_manifest":identity(manifest_raw),"host_python":host["python"],
        "approved_lifecycle_functions_unchanged":11,
        "source_syntax_only":True,"official_HIA_verifier_calls":0,"HIA_compile_calls":0,
        "native_calls":0,"Gram_evaluations":0}
    write(CANDIDATE/"FREEZE_RECEIPT.private.json",receipt)
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
