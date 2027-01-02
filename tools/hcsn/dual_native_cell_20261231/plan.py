"""Prespecified seven supplied events, one expression edit and one exact division."""
SCHEMA = "hepta.dual-native-cell-qualification.v1"
EVENTS = [
    dict(id="e0-P", phase="main", cell="P", tick=0, value=1),
    dict(id="e1-P", phase="main", cell="P", tick=1, value=-1),
    dict(id="e1-A", phase="main", cell="A", tick=1, value=1),
    dict(id="e1-B", phase="main", cell="B", tick=1, value=-1),
    dict(id="e2-A", phase="cold", cell="A", tick=2, value=1),
    dict(id="e2-B", phase="cold", cell="B", tick=2, value=1),
    dict(id="e2-P", phase="cold", cell="P", tick=2, value=-1),
]
OPERATIONS = [
    dict(kind="observe", id="e0-P"),
    dict(kind="division", id="divide-P-A-B", parent="P", children=["A", "B"]),
    dict(kind="observe", id="e1-P"),
    dict(kind="observe", id="e1-A"),
    dict(kind="differentiate", id="d1-B", cell="B", from_head="HEAD-1-64.json", to_head="HEAD-1-37.json"),
    dict(kind="observe", id="e1-B"),
    dict(kind="cold_boundary"),
    dict(kind="observe", id="e2-A"),
    dict(kind="observe", id="e2-B"),
    dict(kind="observe", id="e2-P"),
]


def schedule(phase):
    keys = {"main": ["e0-P", "e1-P", "e1-A", "d1-B", "e1-B"],
            "cold": ["e2-A", "e2-B", "e2-P"]}[phase]
    result = []
    for key in keys:
        if key != "d1-B":
            result.append(dict(role="memory", key=key+"/memory"))
        result.append(dict(role="stopping", key=key+"/stopping"))
    return result


def declaration():
    return dict(schema=SCHEMA, events=EVENTS, operations=OPERATIONS,
        event_source="seven declared deterministic signed fixture records; no natural samples or external outcomes",
        state_core="two-slot one-channel exact FIFO plus threshold-three binary stopping index",
        initial_state=dict(cursor=0, empty_memory=True, stopping_index=3),
        differentiation=dict(from_cost=[1,64], to_cost=[1,37],
            common_state="complete numerical bytes preserved", new_expression=True,
            objective_lineage=True, same_objective_improvement_claim=False),
        schedules={p:schedule(p) for p in ("main","cold")},
        budget=dict(owned_native_calls=15, memory=7, stopping=8, main=9, cold=6,
            new_build_native_calls=0, new_core_vm_calls=0, old_calls_replayed=0,
            production_adoptions=0, gpu_training_calls=0, natural_samples=0,
            original_Memory_ingest_calls=0, original_stopping_reference_calls=0),
        final_indices=dict(P=2,A=6,B=4),
        failure_rule="one main and one cold process only; any unknown/failure stops; retain original pending keys",
        scope="research host bridge with owned HIA numerical calls; not a production Cell ledger or device controller")
