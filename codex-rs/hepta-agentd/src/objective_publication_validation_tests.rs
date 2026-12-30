use super::*;
use crate::objective_publication_validation::ObjectivePublicationReceiptV1;
use crate::objective_publication_validation::ObjectivePublicationValidationV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_objective::ValidatedAdmissionProfileV1;
use pretty_assertions::assert_eq;

pub(super) fn published_fixture_record(
    value: &Fixture,
    generation: u64,
    fence_digest: Digest32,
) -> codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1 {
    use codex_hepta_intelligence::checkpointed_objective_run::ObjectiveRunBindingsV1;
    use codex_hepta_intelligence::checkpointed_objective_run::compile_and_publish_objective_run_v1;
    use codex_hepta_learning_ledger::checkpointed_run_start::DurableRunStartJournal;
    use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAuthenticationV1;

    let mut journal = DurableRunStartJournal::create(
        tempfile::tempfile().expect("RunStart file"),
        digest("canonical-publication-owner"),
        4,
    )
    .expect("RunStart journal");
    compile_and_publish_objective_run_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
        ObjectiveRunBindingsV1 {
            authentication: RunStartAuthenticationV1 {
                issuer_id: id("adapter.console"),
                key_epoch: 1,
                message_id: id("message.canonical.lifecycle"),
                sequence: 1,
                expires_at_ms: wall_clock_ms().expect("clock") + 60_000,
                scope_digest: digest("signed-objective-scope"),
                signed_body_digest: digest("signed-objective-body"),
                signature: [7; 64],
            },
            run_id: value.request.run_id.clone(),
            runtime_body_digest: digest("runtime-body"),
            preference_state_digest: digest("preference"),
            model_tuple_digest: digest("model"),
            prompt_registry_digest: digest("prompt"),
            artifact_set_digest: digest("artifact"),
            authority_epoch: value.request.snapshot.authority_epoch(),
            generation,
            fence_digest,
            expected_run_start_head: Digest32::ZERO,
        },
        &mut journal,
    )
    .expect("proof-bearing destination publication");
    journal
        .get(&value.request.run_id)
        .expect("read immutable publication")
        .expect("published record")
        .clone()
}

fn validate_fixture_publication(
    publication: &ObjectivePublicationValidationV1,
    value: &Fixture,
    input: &CanonicalPortInputV1,
) -> Result<ObjectivePublicationReceiptV1, crate::AgentdError> {
    let profile = ValidatedAdmissionProfileV1::new(value.inputs.objective_profile.clone())
        .map_err(|_| crate::authbus_trust::invalid("test objective profile"))?;
    publication.validate_admission(
        &value.inputs.objective_envelope,
        &profile,
        &value.inputs.objective_context,
        &input.run_id,
        input.objective_digest,
    )
}

#[test]
fn durable_objective_port_revalidates_admission_and_rejects_changed_identities() {
    let original = fixture();
    let record = published_fixture_record(&original, 7, digest("test-runtime-fence"));
    let port_input = CanonicalPortInputV1 {
        run_id: original.request.run_id.clone(),
        snapshot_digest: original.request.snapshot.digest(),
        objective_digest: record.snapshot.objective_digest,
        candidate_set_digest: digest("candidate-set"),
        predecessor_digest: digest("predecessor"),
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::ObjectiveValidated,
    };
    let mut current = fixture();
    // Request-local clock evidence is checked afresh and must not be mistaken
    // for the old proof's authentication-context identity.
    current.inputs.objective_context.now_unix_micros += 1_000;
    let publication = ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
        .expect("durable compiled binding");
    let receipt = validate_fixture_publication(&publication, &current, &port_input)
        .expect("current admission consumes the existing compiled identity");
    assert_eq!(receipt.output_digest, record.snapshot.objective_digest);
    assert!(!receipt.authority.grants_any());

    for mutation in ["source", "profile", "unit", "hard", "revision", "expired"] {
        let mut changed = fixture();
        match mutation {
            "source" => {
                changed
                    .inputs
                    .objective_envelope
                    .structured_intent
                    .provenance
                    .source_digest = digest("different-source");
                changed.inputs.objective_context.source_authentication =
                    ObjectiveSourceAuthenticationV1::Principal {
                        principal_scope_digest: changed
                            .inputs
                            .objective_envelope
                            .principal_scope_digest,
                        source_digest: digest("different-source"),
                    };
            }
            "profile" => {
                changed.inputs.objective_profile.profile_revision = revision(2);
            }
            "unit" => {
                changed.inputs.objective_profile.constraints[0].expected_unit =
                    "milliseconds".to_string();
                changed
                    .inputs
                    .objective_envelope
                    .structured_intent
                    .constraints[0]
                    .unit = "milliseconds".to_string();
            }
            "hard" => {
                changed
                    .inputs
                    .objective_envelope
                    .structured_intent
                    .constraints[0]
                    .bound_q32 += 1;
            }
            "expired" => {
                changed.inputs.objective_context.now_unix_micros += 600_000_000;
            }
            "revision" => {
                changed.inputs.objective_context.revision = revision(8);
            }
            _ => unreachable!("closed mutation cases"),
        }
        changed.inputs.objective_context.selected_profile_digest = changed
            .inputs
            .objective_profile
            .digest()
            .expect("changed profile remains structurally valid");
        changed.inputs.objective_envelope.intent_digest =
            canonical_objective_intent_digest_v1(&changed.inputs.objective_envelope)
                .expect("changed intent has its own canonical digest");
        let publication = ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
            .expect("unchanged destination publication");
        assert!(
            validate_fixture_publication(&publication, &changed, &port_input).is_err(),
            "mutation {mutation}"
        );
    }
    let mut tampered = record.clone();
    tampered.objective_semantic_bytes[0] ^= 1;
    assert!(ObjectivePublicationValidationV1::from_checkpointed_run_start(&tampered).is_err());
    let mut tampered_protocol = record.clone();
    tampered_protocol.objective_function_v1_bytes[0] ^= 1;
    assert!(
        ObjectivePublicationValidationV1::from_checkpointed_run_start(&tampered_protocol).is_err()
    );
    tampered_protocol.objective_function_v1_digest =
        Digest32::of_bytes(&tampered_protocol.objective_function_v1_bytes);
    assert!(
        ObjectivePublicationValidationV1::from_checkpointed_run_start(&tampered_protocol).is_err()
    );
    let mut predecessor = record.clone();
    let mut proof_bytes = predecessor
        .admission
        .objective_admission_proof
        .as_ref()
        .expect("persisted proof")
        .canonical_bytes()
        .to_vec();
    let compiler_start = b"hepta.objective.admission-proof.v1".len() + 3 * 32;
    proof_bytes[compiler_start..compiler_start + 32]
        .copy_from_slice(digest("predecessor-compiler-contract").as_array());
    predecessor.admission.objective_admission_proof = Some(
        codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionProofV1::from_canonical_bytes(
            &proof_bytes,
            Digest32::of_bytes(&proof_bytes),
        )
        .expect("self-consistent historical predecessor proof"),
    );
    let publication = ObjectivePublicationValidationV1::from_checkpointed_run_start(&predecessor)
        .expect("historical bytes remain inspectable");
    assert!(validate_fixture_publication(&publication, &fixture(), &port_input).is_err());
    let mut abstained = record;
    abstained.disposition =
        codex_hepta_learning_ledger::checkpointed_run_start::RunStartObjectiveDispositionV1::ExplicitAbstain;
    assert!(ObjectivePublicationValidationV1::from_checkpointed_run_start(&abstained).is_err());
}
