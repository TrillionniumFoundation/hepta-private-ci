"""Prepare two label-free native head mapping inputs from frozen artifacts."""
from hashlib import sha256
import json
from pathlib import Path

from verify_typed_rollouts import projection

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "hepta-decentralized-research/qualification/decentralized_cell_learning_20261207/typed_port_study"
FOLLOWON = HERE.parent / "research_weight_editing/typed_contract_followon/metadata_corrected_v2"
Q = 1 << 24


def read(path):
    return json.loads(path.read_text())


def pin(path, expected):
    assert sha256(path.read_bytes()).hexdigest() == expected


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    out = HERE / "native_readback"
    out.mkdir(exist_ok=False)
    pin(STUDY / "results_run1/MODELS.json", "a4958add26692f448c61fcf28ac752826b3e38a7a89d325623b1ba62f2585aba")
    pin(STUDY / "reference/PUBLIC_TRAJECTORY.json", "af2798355fc2e2181d02d2b830fbca0d1249db10abafbd07cc69e06540435cde")
    pin(FOLLOWON / "CANDIDATE.json", "b0a044d93e98f7c082a7e9d6790292d1631d11ae5a1378baac374a9d04317bdf")
    pin(FOLLOWON / "RESULT.json", "81f0a5203f7b08414c9ac120d66d03f9704172615591b180c9789317bdd8223f")
    models = {"parent": read(STUDY / "results_run1/MODELS.json")["typed_global"],
              "programmed": read(FOLLOWON / "CANDIDATE.json")}
    old = read(STUDY / "reference/PUBLIC_TRAJECTORY.json")["actions"]
    extended = read(FOLLOWON / "RESULT.json")["cases"]
    groups = {
        "train": [{"id": row["record_sha256"], "features_q24": [Q*x for x in projection(row["before"]["observation"], False)[1:]]} for row in old],
        "validation": [{"id": row["case_id"], "features_q24": [Q*x for x in projection(row["observation"], False)[1:]]} for row in extended],
    }
    expected = {}
    for name, model in models.items():
        matrix = model["weights_q24"]
        native = dict(profile="native-feature-map-only-v1", encoder_context="typed-port-v1:pending,granted,denied;start,snapshot_ready,validated,committed;none,false,true:Q24:10:bias_separate",
                      source_context="hepta-typed-port-native-readback-7846:sealed-30-event-trace-and-30-specification-cases:no-new-samples",
                      input_width=10, action_width=6,
                      parent_action_weights_q24=[matrix[i][a] for a in range(6) for i in range(1,11)],
                      parent_action_bias_q24=matrix[0], ridge=1,
                      maximum_solver_payload_bytes=0, maximum_solver_multiply_adds=0, **groups)
        write(out / f"{name.upper()}_INPUT.json", native)
        expected[name] = {group: [[matrix[0][a] + sum(matrix[i+1][a] * (x//Q) for i,x in enumerate(row["features_q24"])) for a in range(6)]
                                   for row in rows] for group, rows in groups.items()}
    write(out / "EXPECTED.json", expected)
    protocol = dict(schema="typed-port-native-cellhead-readback-v1", original_source_commit="daf660223a83882c55fc9c446ba1fda895b869e1",
                    native_source="codex-rs/hepta-neuron/examples/native_dual_head.rs", mode="native-feature-map-only-v1",
                    reused_source_unmodified=True, isolated_rebuild_required="historical release examples directory no longer present",
                    parent_and_programmed_instances=2, features_per_instance=60, old_rows=30, specification_rows=30,
                    labels_supplied=False, new_fit_calls=0, new_seed_draws=0,
                    additional_channels="Existing runner appends value=0, uncertainty=Q/2, abstention_threshold=Q to both heads; no claim these are learned channels",
                    generation_scope="Both independent standalone heads generation 1, same encoder context; no successor/currentness/ModelUpdate lineage claim",
                    expected_changed_native_weights_indices=[30,52],
                    note="input fields named train/validation by existing binary; these are old protected rows and already disclosed specification cases, not a disjoint holdout",
                    scope="Actual pinned Rust CellHeadV1 construction and evaluate readback, not full native environment/circuit integration",
                    prepared_inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()},
                    preparer_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    write(out / "PROTOCOL.json", protocol)
    print(json.dumps(protocol))


if __name__ == "__main__":
    main()
