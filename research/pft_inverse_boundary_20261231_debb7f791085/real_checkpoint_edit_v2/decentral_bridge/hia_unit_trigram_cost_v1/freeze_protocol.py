"""Freeze only: source syntax, byte identities, prior terminal and exact input metadata."""
import ast,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
CANDIDATE=ROOT/"candidate"
PRIOR=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231")
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)
    return identity(raw)
def main():
    if (CANDIDATE/"run").exists():
        raise ValueError("new independent run already exists")
    if any(k.startswith("HEPTA_HIA_") or k in ("LD_PRELOAD","LD_AUDIT") for k in os.environ):
        raise ValueError("foreign runtime selector")
    sources=("trigram_unit_bridge.py","fixed_cases.py","run_compare.py","observe_compare.py","freeze_protocol.py")
    source_pins=[]
    for name in sources:
        raw=(CANDIDATE/name).read_bytes();compile(raw,str(CANDIDATE/name),"exec")
        source_pins.append({"path":"candidate/"+name,**identity(raw)})
    original=(PRIOR/"full_gram_candidate/run_full_gram.py").read_text()
    proposed=(CANDIDATE/"run_compare.py").read_text()
    a={n.name:ast.get_source_segment(original,n) for n in ast.parse(original).body if isinstance(n,ast.FunctionDef)}
    b={n.name:ast.get_source_segment(proposed,n) for n in ast.parse(proposed).body if isinstance(n,ast.FunctionDef)}
    names=("read","digest","write_new","parent_death_guard","constrain","leader_identity","assert_owned_unreaped","terminal_without_reap","group_members","signal_owned_group","finish_owned")
    if any(a[k]!=b[k] for k in names):
        raise ValueError("approved lifecycle function changed")
    prior_raw=(PRIOR/"full_gram_candidate/protocol.private.json").read_bytes()
    if identity(prior_raw)!={"bytes":11834,"sha256":"39dd7e2a4fa600b0c35ebf89369bedba5b235d29bc611795b2dc16653b69caf0"}:
        raise ValueError("original qualification protocol identity")
    prior=json.loads(prior_raw)
    for item in prior["inputs"]:
        if identity((PRIOR/item["path"]).read_bytes())!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("old source identity")
    manifest=json.loads((PRIOR/"compiler_manifest.private.json").read_bytes())
    for item in manifest["files"]:
        if identity((PRIOR/"compiler/Hepta"/item["path"]).read_bytes())!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("original55 source identity")
    host=json.loads((PRIOR/"host_audit.rog.private.json").read_bytes())
    for item in [host["python"],host["ld"],*host["link_dependencies"]]:
        if identity(Path(item["path"]).read_bytes())!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("same ROG host identity")
    actual_raw=(PRIOR/"full_gram_candidate/run/actual/result.private.json").read_bytes()
    if identity(actual_raw)!={"bytes":9901,"sha256":"d4e2134c8a6d565f1e625a0c8648068038a0c3eee7d2db5c7a01f74abd7ce967"}:
        raise ValueError("old actual result identity")
    terminal=json.loads((PRIOR/"full_gram_candidate/run/actual/terminal.private.json").read_bytes())
    if not terminal["terminal_confirmed"] or terminal["exit_code"]!=0 or terminal.get("cleanup_error") or terminal.get("supervisor_error") or terminal.get("timed_out"):
        raise ValueError("old actual terminal unavailable")
    if terminal["result_identity"]!=identity(actual_raw):
        raise ValueError("old result terminal binding")
    image=(PRIOR/"full_gram_candidate/run/build/full_gram6.so").read_bytes()
    if identity(image)!={"bytes":38376,"sha256":"9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61"}:
        raise ValueError("qualified cached image changed")

    expected_records=(
      ("configured_parent.B_first32x32.private.json",40145,"6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8"),
      ("latest_retained.B_first32x32.private.json",40151,"acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c"))
    records=[]
    for name,size,sha in expected_records:
        raw=(ROOT/"inputs"/name).read_bytes()
        if identity(raw)!={"bytes":size,"sha256":sha}:
            raise ValueError("original B input bytes differ")
        data=json.loads(raw)
        if data["schema"]!="pft.original-B-trigram-lift-record.v1" or data["integer_weights"]!=["1"]*32:
            raise ValueError("only original unit-weight B records")
        records.append({"path":"inputs/"+name,**identity(raw),
          "header":{k:v for k,v in data.items() if k not in ("signed_rows","integer_weights")}})
    inputs=source_pins+[{"path":r["path"],"bytes":r["bytes"],"sha256":r["sha256"]} for r in records]
    for name in ("THEORY_ZH.md","PROTOCOL_ZH.md"):
        inputs.append({"path":"candidate/"+name,**identity((CANDIDATE/name).read_bytes())})
    order=(("native_bridge","python_rowwise","python_columnsum"),
      ("python_columnsum","python_rowwise","native_bridge"),
      ("native_bridge","python_columnsum","python_rowwise"),
      ("python_rowwise","python_columnsum","native_bridge"))
    protocol={
      "schema":"pft.hia-unit-trigram-cost.rog.v1","root":str(ROOT),
      "candidate_id":"pft-hia-unit-trigram-cost-v1-20261231",
      "state_at_freeze":"SOURCE_ONLY_NO_NEW_GRAM_OR_NATIVE",
      "prior_scope":str(PRIOR),"prior_protocol_sha256":identity(prior_raw)["sha256"],
      "prior_native_image":identity(image),"prior_actual_result":identity(actual_raw),
      "inputs":inputs,"records":records,"native_call_cap":48,"synthetic_cases":6,
      "pure_refusal_cases":18,"warmups_per_parent":1,"measured_repetitions":4,
      "unit_weights":True,"source_exponent":124,"denominator_exponent":248,
      "m_max":32,"k_max":33,"original_signed_source_range":"abs(Z)<2^124",
      "split_signed_source_range":"abs(L),abs(H),abs(D)<2^62",
      "component_absolute_bound":"m*(2^62-1)^2",
      "signed_composition_intermediate_strict_bound":"2^254",
      "final_absolute_bound":"m*(2^124-1)^2",
      "output_schema":"pft.host-wide-unit-Gram-den248.v1","magnitude_limb_capacity":9,
      "warmup_order":["native_bridge","python_rowwise","python_columnsum"],"measured_order":order,
      "prior_48_plus_4_rerun":False,"recompile_original_SO":False,

      "phases":{"run":{"CPU":[10,12],"AS":[536870912,536870912],"FSIZE":[4194304,4194304],
          "NOFILE":[128,128],"CORE":[0,0],"wall_seconds":30,"affinity_count":1,"nice":15}},
      "artifact_total_limit_bytes":16777216,
      "execution_admission":{"required_interface":"h.process_start","configured_host":"rog",
          "external_receipt_required":True,"Colab_or_Kaggle":False},
      "scope":{"source_Gram_Typed_admission_replaced":False,"physical_prior_complete":False,
          "new_model_loads":0,"new_model_forwards":0,"new_training_steps":0,
          "arbitrary_52bit_weights_supported":False,"statistical_significance_claimed":False},
      "cost":{"cache":"Admitted original SO reused. No new compilation; prior build separately quoted.",
          "native_path":"split+encode+guarded FFI+canonical decode+wide compose and bounds",
          "serialized_path":"same canonical host-wide decimal representation included for every algorithm",
          "journal_and_artifact_IO":"Outside per-path timer; included in full worker/observer costs",
          "baseline":"Two predeclared Python-native bigint algorithms; publish both and the faster median",
          "balanced_orders":"Each baseline occurs twice before and twice after native across four repetitions"},
      "failure_policy":"Single new attempt; retain prefix and original failure. No parameter, budget or input mutation or automatic replay.",
      "review_gate":"Root reviews full source/protocol and pins before the one new run.",
      "lifecycle_functions_exact":{name:identity(a[name].encode()) for name in names}}
    pin=write(CANDIDATE/"protocol.private.json",protocol)
    receipt={"schema":"pft.hia-unit-trigram-cost-freeze.v1","protocol":pin,
      "new_sources":source_pins,"source_records":[{"path":r["path"],"bytes":r["bytes"],"sha256":r["sha256"]} for r in records],
      "old_image":identity(image),"old_protocol":identity(prior_raw),"old_completed_actual":identity(actual_raw),
      "approved_lifecycle_functions_unchanged":11,"host_python":host["python"],"source_syntax_only":True,
      "new_Gram_evaluations":0,"new_native_invocations":0,"new_HIA_compile_calls":0}
    write(CANDIDATE/"FREEZE_RECEIPT.private.json",receipt)
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":
    main()
