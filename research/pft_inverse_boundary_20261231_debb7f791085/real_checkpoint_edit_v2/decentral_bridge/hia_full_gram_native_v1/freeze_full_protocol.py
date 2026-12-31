"""Read-only source/receipt pinning and syntax checks; no scientific computation."""
import ast,hashlib,json,os,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"full_gram_candidate"
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def emit(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(raw)
def main():
    if any(k.startswith("HEPTA_HIA_") or k in {"LD_PRELOAD","LD_AUDIT"} for k in os.environ):
        raise ValueError("selected compiler or loader owner at freeze")
    if (HERE/"run").exists():
        raise ValueError("full Gram run root already exists: never overwrite history")
    source_names=("make_full_fixtures.py","run_full_gram.py","observe_full_phase.py","freeze_full_protocol.py")
    source_syntax={}
    for name in source_names:
        raw=(HERE/name).read_bytes()
        compile(raw,str(HERE/name),"exec")
        source_syntax[name]=identity(raw)
    original=(ROOT/"candidate/run_candidate.py").read_text()
    proposed=(HERE/"run_full_gram.py").read_text()
    old_tree=ast.parse(original);new_tree=ast.parse(proposed)
    old={n.name:ast.get_source_segment(original,n) for n in old_tree.body if isinstance(n,ast.FunctionDef)}
    new={n.name:ast.get_source_segment(proposed,n) for n in new_tree.body if isinstance(n,ast.FunctionDef)}
    lifecycle=("read","digest","write_new","parent_death_guard","constrain","leader_identity",
       "assert_owned_unreaped","terminal_without_reap","group_members","signal_owned_group","finish_owned")
    lifecycle_pins={}
    for name in lifecycle:
        if old[name]!=new[name]:
            raise ValueError("approved lifecycle function changed: "+name)
        lifecycle_pins[name]=identity(old[name].encode())
    fixed={
      "full_gram_candidate/gram6.core.json":{"bytes":70224,"sha256":"586c302a215169e6d7b895be4a557361c5fbcd83a25686a170287f58cd926fd0"},
      "full_gram_candidate/reference_payload.private.json":{"bytes":111267,"sha256":"7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b"},
      "compiler_manifest.private.json":{"bytes":16100,"sha256":"dbeec747ad32590b41b41a631aad0efdb1600601b50feabd862eccf5ccd537b2"},
      "host_audit.private.json":{"bytes":1487,"sha256":"6224be95181a7c8c7c8362528cf7e515fe942904c74be4577fbcc68fc56b5809"},
      "candidate/run_candidate.py":{"bytes":19834,"sha256":"9cd4cd9f373425cd18c014c2d479bea979d21683ffeaddcf3825278049302a6b"},
      "candidate/observe_phase.py":{"bytes":4109,"sha256":"90360f17cad6d19042d7c337ef62c796cac601bdbfe31a23b1856b59ee27283a"}}
    for name,pin in fixed.items():
        if identity((ROOT/name).read_bytes())!=pin:
            raise ValueError("fixed reviewed identity differs: "+name)
    paths=list(fixed)+[
       "candidate/protocol.private.json","candidate/make_limb_primitives.py",
       "candidate/limb31_primitives.core.json","run/qualify/result.private.json",
       "run/qualify/terminal.private.json","full_gram_candidate/make_gram6.py",
       "full_gram_candidate/REFERENCE_INPUT_RECEIPT.private.json",
       "full_gram_candidate/DESIGN_ZH.md",
       "full_gram_candidate/FULL_GRAM6_INDEPENDENT_PEER_ZH.md",
       "full_gram_candidate/FULL_GRAM6_INDEPENDENT_PEER.json",
       "full_gram_candidate/FULL_GRAM_QUALIFICATION_PROTOCOL_ZH.md","host_audit.rog.private.json",
       "full_gram_candidate/ROG_HOST_BINDING_DELTA_ZH.md"]
    paths += ["full_gram_candidate/"+name for name in source_names]
    pins=[]
    for path in sorted(set(paths)):
        raw=(ROOT/path).read_bytes()
        if not 0<len(raw)<=4<<20:
            raise ValueError("unbounded input")
        pins.append({"path":path,**identity(raw)})
    manifest=json.loads((ROOT/"compiler_manifest.private.json").read_bytes())
    if manifest["file_count"]!=55 or len(manifest["files"])!=55 or manifest["total_bytes"]!=748849:
        raise ValueError("original compiler closure identity differs")
    for item in manifest["files"]:
        if identity((ROOT/"compiler/Hepta"/item["path"]).read_bytes())!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("compiler closure source mismatch")
    host=json.loads((ROOT/"host_audit.rog.private.json").read_bytes())
    expected_host={"python":"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41","ld":"0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad"}
    if host["python"]["sha256"]!=expected_host["python"] or host["ld"]["sha256"]!=expected_host["ld"]:
        raise ValueError("fresh ROG host pin differs")
    for item in [host["python"],host["ld"],*host["link_dependencies"]]:
        if identity(Path(item["path"]).read_bytes())!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("original host dependency mismatch")
    baseline=json.loads((ROOT/"run/qualify/result.private.json").read_bytes())
    terminal=json.loads((ROOT/"run/qualify/terminal.private.json").read_bytes())
    if (baseline["status"]!="HIA_LIMB_PRIMITIVES_FINITE_NATIVE_QUALIFICATION_PASSED"
        or baseline["native_primitive_invocations"]!=144 or len(baseline["cases"])!=144
        or not all(c["pass"] is True for c in baseline["cases"])
        or terminal["terminal_confirmed"] is not True or terminal["exit_code"]!=0
        or terminal.get("cleanup_error") or terminal.get("supervisor_error")):
        raise ValueError("existing component qualification prerequisite missing")
    def limits(soft,hard,wall,mib):
        return {"CPU":[soft,hard],"AS":[mib<<20,mib<<20],"FSIZE":[8<<20,8<<20],
                "NOFILE":[128,128],"CORE":[0,0],"wall_seconds":wall,"affinity_count":1,"nice":15}
    protocol={
      "schema":"pft.hia-full-gram-rog-qualification.v1",
      "candidate_id":"pft-hia-full-gram6-v1-rog-20261231",
      "state_at_freeze":"SOURCE_FROZEN_NOT_PREPARED_NOT_COMPILED_NOT_EXECUTED",
      "execution_admission":{"required_interface":"h.process_start","configured_host":"rog","external_receipt_required":True,"Colab_or_Kaggle":False},
      "root":str(ROOT),"compiler_commit":manifest["commit"],"compiler_source_count":55,
      "compiler_source_bytes":748849,"producer":"hosted-python","backend":"native",
      "linker":host["ld"]["path"],"external_exports":[["pft_gram6",33680]],
      "foreign_import_allowlist":["abort"],"max_artifact_bytes":4<<20,"host_read_limit_bytes":16<<20,
      "inputs":pins,"unchanged_lifecycle_functions":lifecycle_pins,
      "baseline_primitive_protocol_sha256":"89246fa230647be864d23c263ca2640787ee3c06e4be1eebe1802c40d17abc54",
      "reference_payload":fixed["full_gram_candidate/reference_payload.private.json"],
      "reference_kernel_sha256":"ad7b65e04100f8b755357b64e29219a6b5b53b2ae9445b17853ec6bf93e866e8",
      "reference_archive_sha256":"047fa395ac69202254510bdddd85be29940483bd9de7db8a5042fe0621b47632",
      "phase_order":["prepare","build","qualify","actual"],
      "phases":{"prepare":limits(3,4,10,256),"build":limits(30,35,45,512),
                "qualify":limits(10,12,20,512),"actual":limits(5,7,15,512)},
      "resource_scope":{
         "CPU":"Per-process RLIMIT_CPU. Leaders' hard limits sum to58 seconds; this is not an aggregate descendant/cgroup CPU guarantee.",
         "wall":"Each owned phase group has alarm and supervisor deadline; startup/bookends/observer are reported separately.",
         "artifact_scope":"4MiB individual reader cap;8MiB FSIZE; expected retained full phase artifacts below16MiB. Actual files counted in archive.",
         "cost":"Observer recursively reaped user+system CPU; native-call wall nanoseconds separate, no end-to-end speed claim."},
      "numeric_scope":{"max_rows":32,"max_columns":33,"weight_strict_upper":1<<52,
         "signed_source_strict_magnitude_upper":1<<62,"limb_base":1<<31,"limbs":6,
         "upper_triangle_slots":561,"canonical_output_words":3927,"scratch_words":283,
         "workspace_bytes":33680,"maximum_input_bytes":8720,
         "partial_magnitude_strict_upper_power_two":181,"capacity_power_two":186,
         "static_actual_digit_multiplications":554400,"static_actual_row_end_carries":277200},
      "qualification":{"synthetic_native_calls":48,"valid":20,"external_refusals":28,
         "uncovered_ABI_cases":["address addition wrap","partial overlap distinct from exact alias"],
         "actual_native_calls":4,"distinct_existing_lifted_records":2,"new_independent_records":0,
         "actual_case_order":[{"parent":p,"rows":m,"zero_padding_rows":m-28}
                             for p in ("configured_parent","latest_retained") for m in (28,32)],
         "actual_comparison":"Every561 canonical six-limb entry compared against original frozen lifted payload; no host actual Gram recomputation.",
         "synthetic_oracle":"Frozen recipe executes once in separate prepare phase after root review; its exact output bytes bind subsequent qualification.",
         "packed_u64":"High32 ABI status; low32 Core status; both compared independently.",
         "allocations":"Two disjoint live33728-byte allocations,16-byte guards and33696-byte body; valid unaligned offsets explicitly covered.",
         "canonical":"Only first3927words carry Gram output; unused canonical slots zero;283scratch words excluded from oracle equality.",
         "external_refusal":"Both complete allocations unchanged; internal partial failures never pass.",
         "owner":"Frozen fresh unselected hosted wrapper; source pins, context/environment rejection and actual dispatch/reference call observations."},
      "execution_gate":"Root review of code/protocol before prepare/build; existing144 prerequisite read only; completed matching receipts and OS terminal required at each dependent gate.",
      "explicit_nonclaims":{"selfhost_compiler_used":False,"backend_refinement_proved":False,
         "physical_distributed_execution":False,"native_Typed_source_admission":False,
         "Colab_or_Kaggle_admission":False,"HeptaRuntime_process_receipt_required_per_phase":True,"new_model_loads":0,"new_model_forwards":0,
         "new_training":0,"old_unknown_request_modified":False,"local_q224_recovery_started":False}
    }
    protocol_pin=emit(HERE/"protocol.private.json",protocol)
    summary={"schema":"pft.hia-full-gram-source-freeze-receipt.v1","protocol":protocol_pin,
       "source_syntax_only":source_syntax,"unchanged_lifecycle_functions":lifecycle_pins,
       "compiler_files_verified":55,"compiler_bytes_verified":748849,
       "fixed_reviewed_inputs":fixed,"HIA_verifier_calls":0,"HIA_compile_calls":0,
       "synthetic_oracles_generated":0,"native_invocations":0,"model_loads":0,"model_forwards":0,
       "root_review_required_before_phase_execution":True}
    emit(HERE/"FREEZE_RECEIPT.private.json",summary)
    print(json.dumps(summary,sort_keys=True))
if __name__=="__main__":
    main()
