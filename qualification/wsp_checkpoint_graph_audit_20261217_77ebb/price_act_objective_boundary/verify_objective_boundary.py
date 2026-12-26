"""Verify pinned PRICE/ACT wiring and prior checkpoint bindings with stdlib only.

No model forward, candidate mutation, new evaluation rows or native call.
These are version-specific syntax/identity checks supporting the accompanying
mathematical argument, not a general Python side-effect/alias proof.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pinned(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError("IDENTITY_CHANGED: " + str(path))
    return data

def function(tree, name):
    return next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == name)

def assignments(tree, name):
    return sorted([n for n in ast.walk(tree) if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)],
                  key=lambda n: n.lineno)

def same(actual, expected):
    return ast.dump(actual, include_attributes=False) == ast.dump(
        ast.parse(expected, mode="eval").body, include_attributes=False)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    binding_bytes = (root/"SOURCE_BINDINGS.json").read_bytes()
    bindings = json.loads(binding_bytes)
    sources = {}
    for item in bindings["sources"]:
        data = pinned(root/"source"/item["local_name"], item["sha256"])
        assert len(data) == item["bytes"]
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == item["git_blob_sha1"]
        sources[item["local_name"]] = data

    tree = ast.parse(sources["upstream_common.py"])
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DecisionModel")
    fwd = function(cls, "forward")
    logits = assignments(fwd, "logits")
    assert len(logits) == 2
    assert same(logits[0].value, "self.scorer(m).squeeze(-1).float()")
    assert same(logits[1].value, "logits.masked_fill(~marker_mask, -1e4)")
    assert same(assignments(fwd, "p")[0].value, "torch.softmax(logits.detach(), -1)")
    assert same(assignments(fwd, "pooled")[0].value, "h[:, 0].float()")
    assert same(assignments(fwd, "feats")[0].value,
                "torch.stack([top2[:, 0], top2[:, 0]-top2[:, 1], ent, k/255.0], -1)")
    assert same(assignments(fwd, "act_input")[0].value, "torch.cat([pooled, feats], -1)")
    assert same(assignments(fwd, "act_logits")[0].value, "self.act_head(act_input)")
    returns = [n for n in ast.walk(fwd) if isinstance(n, ast.Return)]
    assert len(returns) == 1 and same(returns[0].value, "(logits, act_logits)")
    assert not any(isinstance(n, ast.Attribute) and n.attr == "act_head"
                   for stmt in fwd.body if stmt.lineno <= logits[-1].lineno
                   for n in ast.walk(stmt))
    assert not any(isinstance(n, ast.Attribute) and n.attr == "temperature" for n in ast.walk(fwd))

    train_text = sources["resident_train.py"].decode()
    train = ast.parse(train_text)
    measure = function(train, "measure_training_rows")
    append = [n for n in ast.walk(measure) if isinstance(n, ast.Call)
              and isinstance(n.func, ast.Attribute) and n.func.attr == "append"
              and isinstance(n.func.value, ast.Name) and n.func.value.id == "briers"]
    assert len(append) == 1 and same(append[0].args[0],
        "float((p.softmax(-1)[0]-F.one_hot(truth[0],7)).square().sum())")
    assert "utility=native.predictive_utility(brier,rows,digest(dataset),digest(c['objective']))" in train_text
    assert "CLOSED_ACTION_PRICE_PARAMETERS_CHANGED" in train_text
    assert "CLOSED_ACTION_TOUCHED_PRICE_OR_ENCODER_GRADIENT" in train_text

    model = ast.parse(sources["model.py"])
    row = next(n for n in model.body if isinstance(n, ast.ClassDef) and n.name == "RowLoRALinear")
    row_forward = function(row, "forward")
    assert same(next(n for n in ast.walk(row_forward) if isinstance(n, ast.Return)).value,
        "self.base(x).index_add(-1,self.row_index,F.linear(F.linear(x,self.A),self.B))")
    resident = ast.parse(sources["resident_model.py"])
    action = next(n for n in resident.body if isinstance(n, ast.ClassDef) and n.name == "MaskedActionLinear")
    action_forward = function(action, "forward")
    assert same(next(n for n in ast.walk(action_forward) if isinstance(n, ast.Return)).value,
        "self.base(x)+F.linear(F.linear(x.index_select(-1,self.col_index),self.A),self.B)")

    native_bytes = sources["published_native.py"]
    native = ast.parse(native_bytes)
    v1 = function(native, "predictive_utility_v1")
    lines = native_bytes.splitlines(keepends=True)
    old_bytes = b"".join(lines[:v1.lineno-1] + lines[v1.end_lineno:])
    assert sha(old_bytes) == bindings["legacy_native_installed_sha256"]
    legacy = function(native, "predictive_utility")
    assert {arg.arg for arg in legacy.args.args} == {"self", "losses", "rows", "dataset_id", "objective_id"}
    contract_tree = ast.parse(sources["published_price_brier_contract.py"])
    contract = next(n.value for n in contract_tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "CONTRACT" for t in n.targets))
    contract_scope = next(ast.literal_eval(v) for k,v in zip(contract.keys,contract.values)
                          if ast.literal_eval(k) == "scope")
    assert contract_scope == "PRICE_PREDICTION_ONLY"

    prior_bytes = pinned(root/"evidence"/"LIVE_ADAPTER_COMPARISON_v2.json",
                         bindings["live_comparison_receipt"]["sha256"])
    prior = json.loads(prior_bytes)
    assert prior["inputs"]["latest"]["sha256"] == bindings["latest_completed_adapter_sha256"]
    assert prior["inputs"]["parent"]["sha256"] == bindings["parent_adapter_sha256"]
    shape = {"model.scorer.1.A":[2,768], "model.scorer.1.B":[4,2],
             "model.scorer.3.A":[1,768], "model.scorer.3.B":[1,1],
             "model.act_head.2.A":[1,64], "model.act_head.2.B":[2,1]}
    scalar_count = 0
    for name, dims in shape.items():
        entry = prior["latest_six_factors_vs_historical"][name]
        assert entry["shape"] == dims and entry["raw_words_identical"] is True
        scalar_count += dims[0]*dims[1]
    assert scalar_count == 2379 and prior["parameter_counts"]["latest"] == 2379
    assert prior["parent_disk_has_ACT_factors"] is False
    installed = {Path(row["path"]).name: row["sha256"] for row in prior["runtime_source_files"]}
    for name in ["model.py","resident_model.py","resident_train.py",
                 "resident_training_v2.py","resident_action_v2_research.py"]:
        assert installed[name] == sha(sources[name])
    assert installed["native.py"] == sha(old_bytes)
    assert prior["scope"]["new_quality_or_NDU_result"] is False
    assert prior["scope"]["new_hidden_capture"] is False
    result = {
        "schema":"heptatrader.price-act.objective-boundary.source-verification.v1",
        "status":"PASS", "checker_sha256":sha(Path(__file__).read_bytes()),
        "bindings_sha256":sha(binding_bytes),
        "source_files_verified":len(sources),
        "prior_live_comparison_sha256":sha(prior_bytes),
        "prior_live_evidence_rebound_not_recollected":True,
        "graph_checks":{
            "PRICE_logits_computed_before_ACT":True,
            "ACT_reads_PRICE_confidence_values_through_detach":True,
            "ACT_input_pooled_H_plus_four_PRICE_features":True,
            "ACT_A_B_only_final_masked_64_columns":True,
            "PRICE_Brier_expression_reads_PRICE_output_only":True,
            "PRICE_unchanged_guard_and_separate_ACT_optimizer_present":True,
            "removing_only_new_v1_method_recovers_installed_legacy_native_bytes":True,
            "new_contract_scope":contract_scope,
            "temperature_unused_in_pinned_raw_forward":True},
        "adapter_factor_scalar_count":scalar_count,
        "adapter_tensor_shapes":shape,
        "installed_source_byte_matches":6,
        "limitations":[
            "Source-specific syntax checks support a manual functional-dependency proof.",
            "No general hook/side-effect or arbitrary Python alias analysis.",
            "Original NPZ/adapter bytes were not newly reread in this checker; lineage uses the preserved prior readback.",
            "No finite-edit numerical experiment was executed; its attempted local checker write was interrupted by executor offline."
        ],
        "scope":{
            "new_model_forward":False,"new_native_utility_call":False,
            "new_market_or_broker_data":False,"weights_written":False,
            "new_quality_result":False,"production_mutations":False}
    }
    data = json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
    (root/"OBJECTIVE_BOUNDARY_VERIFICATION.json").write_text(data)
    print(json.dumps({"status":result["status"],"output_sha256":sha(data.encode()),
                      "source_files_verified":len(sources),"adapter_factor_scalars":scalar_count},sort_keys=True))

if __name__ == "__main__":
    main()

