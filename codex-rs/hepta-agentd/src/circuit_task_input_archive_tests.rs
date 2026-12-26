//! Typed data-storage coverage. Constructing a dispatch here grants no original
//! computation admission and this test never invokes an inference backend.

use std::fs::OpenOptions;

use pretty_assertions::assert_eq;

use super::*;
use crate::circuit_cell::tests::configuration;
use crate::circuit_cell::tests::support::checked;
use crate::circuit_cell::tests::support::d;
use crate::circuit_cell::tests::support::input;
use crate::circuit_cell_output_schema_v1;

#[test]
fn typed_input_archive_preserves_complete_clocks_and_binds_exact_dispatch() {
    let root = tempfile::tempdir().expect("private directory");
    let path = root.path().join("inputs");
    let witness = root.path().join("witness");
    let open = |path| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)
            .expect("owned file")
    };
    let (definition, bindings) = configuration();
    let cell = &bindings[0].cell;
    let mut input = input("run-1");
    let dispatch = CircuitDispatchV2 {
        run_id: "run-1".into(),
        activation_id: 1,
        program_id: "root".into(),
        node_id: "decide".into(),
        round: 0,
        input_digest: Sha256Digest::for_bytes(&input.observation),
        input_schema: Sha256Digest::for_bytes(b"raw"),
        output_schema: circuit_cell_output_schema_v1(),
        scope_digest: checked(circuit_cell_scope_digest_v1(&input.scope)),
        parameter_bundle_digest: definition.parameter_bundle_digest,
        route_policy_digest: definition.route_policy_digest,
        max_work: 2_000,
        candidate_edges: vec!["done".into(), "slow".into()],
        invocation_digest: Sha256Digest::for_bytes(b"data-only-dispatch"),
    };
    input.operation_id = checked(circuit_cell_operation_id_v1(&dispatch));
    let mut archive = checked(CircuitTaskInputArchiveV1::open(
        open(&path),
        open(&witness),
        d("profile"),
        checked(Generation::new(1)),
    ));
    assert_eq!(checked(archive.read(cell, &dispatch)), None);
    checked(archive.retain(cell, &dispatch, &input));
    let bytes = std::fs::read(&path).expect("retained bytes");
    checked(archive.retain(cell, &dispatch, &input));
    let mut changed_input = input.clone();
    changed_input.monotonic_micros += 1;
    assert!(archive.retain(cell, &dispatch, &changed_input).is_err());
    let mut changed_dispatch = dispatch.clone();
    changed_dispatch.input_schema = Sha256Digest::for_bytes(b"different-schema");
    assert!(archive.read(cell, &changed_dispatch).is_err());
    assert_eq!(std::fs::read(&path).expect("no conflicting rewrite"), bytes);
    drop(archive);
    let archive = checked(CircuitTaskInputArchiveV1::open(
        open(&path),
        open(&witness),
        d("profile"),
        checked(Generation::new(1)),
    ));
    assert_eq!(checked(archive.read(cell, &dispatch)), Some(input));
    assert_eq!(std::fs::read(&path).expect("cold original bytes"), bytes);
}
