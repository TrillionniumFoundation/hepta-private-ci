//! Actual Artifact/Parameter owners and the original head decoder.
//! Signing key, clock 20, calibration declarations and numerical credits are
//! fixtures. These tests perform no Sequence forward, MEM, HIA or adoption.
use std::io::Write;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::MemDirectCandidateEncoderV1;
use codex_hepta_infer_worker_host::MemDirectParameterErrorV1;
use codex_hepta_infer_worker_host::MemDirectParameterV1;
use codex_hepta_learning_artifacts::CellParameterBundleErrorV1;
use codex_hepta_learning_artifacts::CellParameterClosureErrorV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemCreditParameterSourceV1;
use codex_hepta_neuron::CellMemCreditParameterV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

// Reuse the existing real signed publication fixture byte-for-byte.
#[path = "sequence_parameters/artifacts.rs"]
mod artifacts;
#[path = "mem_direct_parameters/fixture.rs"]
mod fixture;

use artifacts::FixtureResult as _;
use fixture::Fixture;

const Q: i64 = 1 << 24;
const CELL: &str = "direct-parameter-fixture";

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn decode(bytes: &[u8]) -> anyhow::Result<LoadedSequenceHeadV1> {
    let mut file = tempfile::tempfile().fixture_result("candidate decoder input")?;
    file.write_all(bytes)
        .fixture_result("complete returned bytes")?;
    LoadedSequenceHeadV1::load(file, Digest32::of_bytes(bytes))
        .fixture_result("original numerical decoder")
}

#[test]
fn owned_source_keeps_original_append_and_replay_receipts() -> anyhow::Result<()> {
    let fixture = Fixture::new(Fixture::head(/*bias*/ 8))?;
    let original = fixture.receipt.clone();
    let replay = fixture
        .parameters
        .lock()
        .fixture_result("original owner")?
        .replay_receipt(&original)
        .fixture_result("actual owner replay")?;
    let mut encoded = Vec::new();
    let mut identities = Vec::new();
    for receipt in [original.clone(), replay] {
        let loaded = fixture
            .load_receipt(receipt.clone())?
            .fixture_result("real closure")?;
        assert_eq!(loaded.selection_receipt(), &receipt);
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        let bound = MemDirectParameterV1::bind(loaded).fixture_result("actual owned adapter")?;
        let material = bound.parameters();
        assert_eq!(material.head_bytes(), fixture.head_bytes.as_slice());
        assert_eq!(
            material.head_content_digest(),
            fixture.bundle.head.artifact.content_digest
        );
        assert_eq!(material.bundle_digest(), fixture.bundle.bundle_digest);
        assert_eq!(material.parameter_scope(), &fixture.scope);
        let wire: Value =
            serde_json::from_slice(material.source_material()).fixture_result("source wire")?;
        assert_eq!(
            wire["selection_receipt"],
            json!({
                "disposition": receipt.disposition as u8,
                "operation_id": receipt.operation_id.as_str(),
                "sequence": receipt.sequence,
                "bundle_id": receipt.bundle_id.as_str(),
                "bundle_digest": receipt.bundle_digest.to_string(),
                "predecessor_head_digest": receipt.predecessor_head_digest.to_string(),
                "head_digest": receipt.head_digest.to_string(),
                "authority": "DENY_ALL",
            })
        );
        assert_eq!(
            wire["definition_digest"],
            fixture
                .definition
                .semantic_digest()
                .fixture_result("complete definition")?
                .to_string()
        );
        assert_eq!(
            wire["compatibility_digest"],
            fixture
                .compatibility
                .digest()
                .fixture_result("complete compatibility")?
                .to_string()
        );
        encoded.push(wire);
        identities.push(material.identity());
    }
    // The original receipt disposition is retained, not invented as Appended
    // for a replay. A cold use must retain its original selection receipt.
    assert_ne!(identities[0], identities[1]);
    let mut replay_wire = encoded[1].clone();
    replay_wire["selection_receipt"]["disposition"] =
        encoded[0]["selection_receipt"]["disposition"].clone();
    assert_eq!(encoded[0], replay_wire);

    let mut altered = original;
    altered.predecessor_head_digest = digest("wrong original predecessor");
    assert!(matches!(
        fixture.load_receipt(altered)?,
        Err(AgentdCellParameterErrorV1::Closure(
            CellParameterClosureErrorV1::Bundle(CellParameterBundleErrorV1::ReceiptMismatch)
        ))
    ));
    Ok(())
}

#[test]
fn current_change_fails_closed_and_keeps_original_material() -> anyhow::Result<()> {
    let fixture = Fixture::new(Fixture::head(/*bias*/ 8))?;
    let not_yet_bound = fixture.loaded()?;
    let mut bound =
        MemDirectParameterV1::bind(fixture.loaded()?).fixture_result("original binding")?;
    let original = bound.parameters().clone();
    fixture.published.advance_current()?;
    assert!(matches!(
        MemDirectParameterV1::bind(not_yet_bound),
        Err(MemDirectParameterErrorV1::Parameter(
            AgentdCellParameterErrorV1::Closure(CellParameterClosureErrorV1::Owner(_))
        ))
    ));
    assert_eq!(
        bound.require_current(),
        Err(CellExecutionError::ModelBindingMismatch)
    );
    assert!(matches!(
        bound.currentness_error(),
        Some(AgentdCellParameterErrorV1::Closure(
            CellParameterClosureErrorV1::Owner(_)
        ))
    ));
    let first_error = format!("{:?}", bound.currentness_error());
    assert_eq!(bound.parameters(), &original);
    assert_eq!(
        bound.require_current(),
        Err(CellExecutionError::ModelBindingMismatch)
    );
    assert_eq!(format!("{:?}", bound.currentness_error()), first_error);
    assert_eq!(bound.parameters(), &original);
    Ok(())
}

#[test]
fn real_owner_head_cell_and_direct_numeric_domains_are_checked() -> anyhow::Result<()> {
    let mut other_cell = Fixture::head(/*bias*/ 8);
    other_cell["cell_id"] = json!("different-head-cell");
    let fixture = Fixture::new(other_cell)?;
    assert!(matches!(
        MemDirectParameterV1::bind(fixture.loaded()?),
        Err(MemDirectParameterErrorV1::Binding)
    ));
    for bias in [1, Q + 4] {
        // Both are accepted by the original generic head decoder; the actual
        // direct-writer boundary must reject grid/range without changing it.
        let fixture = Fixture::new(Fixture::head(bias))?;
        assert!(matches!(
            MemDirectParameterV1::bind(fixture.loaded()?),
            Err(MemDirectParameterErrorV1::InvalidNumericDomain)
        ));
    }
    Ok(())
}

#[test]
fn different_parents_keep_distinct_material_and_reject_misbound_bias() -> anyhow::Result<()> {
    let first = Fixture::new(Fixture::head(/*bias*/ 8))?;
    let second = Fixture::new(Fixture::head(/*bias*/ 12))?;
    let a = MemDirectParameterV1::bind(first.loaded()?).fixture_result("first real parent")?;
    let b = MemDirectParameterV1::bind(second.loaded()?).fixture_result("second real parent")?;
    assert_ne!(a.parameters().identity(), b.parameters().identity());
    assert_ne!(
        a.parameters().source_material(),
        b.parameters().source_material()
    );
    assert_ne!(
        a.parameters().head_content_digest(),
        b.parameters().head_content_digest()
    );

    // This deliberately inconsistent structural value is NOT an owner source.
    // The original head-byte check rejects a content pin from the other parent.
    let p = a.parameters();
    assert_eq!(
        CellMemCreditParameterV1::new(
            p.parameter_scope().clone(),
            p.definition_digest(),
            p.compatibility_digest(),
            p.bundle_digest(),
            b.parameters().head_content_digest(),
            p.source_material().to_vec(),
            p.head_bytes().to_vec(),
            p.bias_q24(),
        ),
        Err(CellExecutionError::ModelBindingMismatch)
    );
    // Even a self-consistent head content pin cannot substitute a claimed bias.
    let misbound = CellMemCreditParameterV1::new(
        p.parameter_scope().clone(),
        p.definition_digest(),
        p.compatibility_digest(),
        p.bundle_digest(),
        p.head_content_digest(),
        p.source_material().to_vec(),
        p.head_bytes().to_vec(),
        /*bias_q24*/ 12,
    )
    .fixture_result("structural constructor does not decode opaque head bytes")?;
    assert!(matches!(
        MemDirectCandidateEncoderV1.encode_checked(
            &misbound, /*cumulative_credit_q24*/ 0, /*eta_q24*/ 0
        ),
        Err(MemDirectParameterErrorV1::Binding)
    ));
    Ok(())
}

#[test]
fn checked_candidates_preserve_parent_fields_and_cumulative_two_rne() -> anyhow::Result<()> {
    let fixture = Fixture::new(Fixture::head(/*bias*/ 0))?;
    let bound = MemDirectParameterV1::bind(fixture.loaded()?).fixture_result("real parent")?;
    let original = bound.parameters().clone();
    let before_parameters = fixture
        .parameters
        .lock()
        .fixture_result("original owner")?
        .records()
        .to_vec();
    let before_registry = fixture
        .published
        .artifacts
        .lock()
        .fixture_result("artifact owner")?
        .registry()
        .snapshot();
    // Numerical fixtures only: no committed native credit is claimed here.
    // The first case separates two-stage RNE (0) from collapsed grid RNE (-4).
    for (credits, eta, expected_bias) in [
        ([5_i128, -2, 0], 3 * Q / 4, 0),
        ([-5_i128, 2, 0], 3 * Q / 4, 0),
        ([5_i128, 1, 0], Q, -8),
        (
            [i128::from(Q / 8), -i128::from(Q / 16), i128::from(Q / 32)],
            Q,
            -3 * Q / 32,
        ),
    ] {
        let cumulative = credits
            .into_iter()
            .try_fold(0_i128, i128::checked_add)
            .fixture_result("bounded fixture cumulative credit")?;
        let bytes = MemDirectCandidateEncoderV1
            .encode_checked(
                bound.parameters(),
                cumulative,
                u32::try_from(eta).fixture_result("fixture step")?,
            )
            .fixture_result("bounded candidate")?;
        let mut expected: Value =
            serde_json::from_slice(&fixture.head_bytes).fixture_result("original JSON")?;
        expected["bias_q24"] = json!(expected_bias);
        assert_eq!(
            serde_json::from_slice::<Value>(&bytes).fixture_result("actual candidate JSON")?,
            expected
        );
        let expected_bytes =
            serde_json::to_vec(&expected).fixture_result("expected complete fields")?;
        assert_eq!(decode(&bytes)?.head(), decode(&expected_bytes)?.head());
        assert_eq!(bound.parameters(), &original);
    }
    assert!(matches!(
        MemDirectCandidateEncoderV1.encode_checked(
            bound.parameters(),
            /*cumulative_credit_q24*/ 1,
            (Q + 1) as u32,
        ),
        Err(MemDirectParameterErrorV1::InvalidNumericDomain)
    ));
    assert!(matches!(
        MemDirectCandidateEncoderV1.encode_checked(bound.parameters(), i128::MAX, Q as u32,),
        Err(MemDirectParameterErrorV1::ArithmeticOverflow)
    ));
    assert_eq!(
        fixture
            .parameters
            .lock()
            .fixture_result("original owner")?
            .records(),
        before_parameters.as_slice()
    );
    assert_eq!(
        fixture
            .published
            .artifacts
            .lock()
            .fixture_result("artifact owner")?
            .registry()
            .snapshot(),
        before_registry
    );
    assert_eq!(bound.parameters(), &original);
    Ok(())
}
