//! Controlled receipt/profile compatibility; no trained-model qualification.

use super::tests::FixtureModel as LegacyFixtureModel;
use super::tests::files;
use super::tests::profile;
use super::*;
use crate::NativeMemoryContextAuthorityV1;
use crate::native_memory_current_test_support;
use crate::native_memory_shadow_namespace as typed;
use crate::native_memory_shadow_namespace::tests::FixtureModel as TypedFixtureModel;
use crate::native_memory_test_support::fixture;
use crate::native_memory_types::query_features;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use std::assert_eq;
use std::assert_ne;

#[tokio::test]
async fn native_and_typed_profiles_reject_each_others_files_without_rewriting_v1_or_v2()
-> anyhow::Result<()> {
    let mut f = fixture().await;
    f.config.output_width = 5;
    let current = native_memory_current_test_support::fixture().await?;
    let mut query = current.query("cross-profile-recovery")?;
    query.key = f.admission.query().key.clone();
    let prepared = current.host.prepare_read("run.current", query)?;
    let signed = current.sign(prepared.binding().clone(), "cross-profile-recovery")?;
    let mut authority = prepared.authorize(&signed)?;
    let observed = authority.current()?;
    let binding = authority.binding().cloned();
    assert!(binding.is_some());
    let owner = f.writer.owner_agent_id().as_str();
    for legacy in [true, false] {
        for bound in [false, true] {
            let directory = tempfile::tempdir()?;
            let context = NativeMemoryJournalContext {
                subject: &observed.subject_id,
                objective: observed.objective_digest,
                binding: if bound { binding.as_ref() } else { None },
            };
            let features = query_features(&f.admission.query().key.question()?).map_err(reject)?;
            let input = NeuronTickInputV1 {
                tick_id: f.admission.query().request_id.clone(),
                subject_id: observed.subject_id.clone(),
                logical_sequence: 1,
                monotonic_time_micros: observed.monotonic_time_micros,
                checkpoint_digest: Digest32::ZERO,
                input_feature_digest: canonical_feature_vector_digest_v1(&features),
                feature_vector_q24: features,
                objective_digest: observed.objective_digest,
                ndu_snapshot_digest: observed.ndu_snapshot_digest,
                body_generation: observed.body_generation,
                modulator_digest: observed.modulator_digest,
            };
            let (namespace, anchor, profile_digest, receipt) = if legacy {
                let (mut runtime, namespace) = open_runtime(
                    files(directory.path(), NativeMemoryShadowStartV1::Bootstrap),
                    profile(&f.config),
                    &f.config,
                    f.admission.binding(),
                    owner,
                    context,
                )?;
                let receipt = runtime
                    .tick_shadow(&mut LegacyFixtureModel(f.config.clone()), input.clone())?;
                (
                    namespace,
                    runtime.current_anchor()?,
                    runtime.shadow_profile()?.semantic_digest()?,
                    receipt,
                )
            } else {
                let (mut runtime, namespace) = typed::open_runtime(
                    files(directory.path(), NativeMemoryShadowStartV1::Bootstrap),
                    profile(&f.config),
                    &f.config,
                    f.admission.binding(),
                    owner,
                    context,
                )?;
                let receipt = runtime.tick_shadow_with_inference_control(
                    &mut InferenceControlModelPort::new(&mut TypedFixtureModel(f.config.clone())),
                    input.clone(),
                )?;
                (
                    namespace,
                    runtime.current_anchor()?,
                    runtime.shadow_profile().semantic_digest()?,
                    receipt,
                )
            };
            let anchor = anchor.expect("actual first commit must have an anchor");
            assert!(receipt.abstain);
            assert!(!receipt.authority.grants_any());
            if legacy {
                assert_eq!(
                    receipt.model_runtime.quantization_id.as_str(),
                    "controlled:fixture"
                );
                assert_eq!(
                    receipt.model_runtime.backend_id.as_str(),
                    "controlled:fixture"
                );
            } else {
                assert_eq!(
                    receipt.model_runtime.quantization_id.as_str(),
                    format!("quantization:{}", receipt.model_runtime.quantization_digest)
                );
                assert_eq!(
                    receipt.model_runtime.backend_id.as_str(),
                    format!("runtime:{}", receipt.model_runtime.runtime_digest)
                );
            }
            let namespace_for_other = if legacy {
                typed::source_namespace
            } else {
                source_namespace
            };
            let other_namespace = namespace_for_other(
                f.admission.binding(),
                owner,
                &observed.subject_id,
                &profile(&f.config).cell_id,
                &f.config,
                profile_digest,
                context.binding,
            )?;
            assert_ne!(namespace, other_namespace);
            let journal_before = std::fs::read(directory.path().join("shadow-journal"))?;
            let witness_before = std::fs::read(directory.path().join("shadow-witness"))?;
            for start in [
                NativeMemoryShadowStartV1::Recover,
                NativeMemoryShadowStartV1::Bootstrap,
            ] {
                let rejected = if legacy {
                    typed::open_runtime(
                        files(directory.path(), start),
                        profile(&f.config),
                        &f.config,
                        f.admission.binding(),
                        owner,
                        context,
                    )
                    .is_err()
                } else {
                    open_runtime(
                        files(directory.path(), start),
                        profile(&f.config),
                        &f.config,
                        f.admission.binding(),
                        owner,
                        context,
                    )
                    .is_err()
                };
                assert!(
                    rejected,
                    "a different receipt profile must not relabel a retained witness"
                );
                assert_eq!(
                    std::fs::read(directory.path().join("shadow-journal"))?,
                    journal_before
                );
                assert_eq!(
                    std::fs::read(directory.path().join("shadow-witness"))?,
                    witness_before
                );
            }
            let mut next_input = input;
            next_input.logical_sequence = 2;
            next_input.monotonic_time_micros += 1;
            next_input.checkpoint_digest = anchor.checkpoint_digest;
            let (restored_namespace, restored_anchor, second) = if legacy {
                let (mut runtime, namespace) = open_runtime(
                    files(directory.path(), NativeMemoryShadowStartV1::Recover),
                    profile(&f.config),
                    &f.config,
                    f.admission.binding(),
                    owner,
                    context,
                )?;
                let restored = runtime.current_anchor()?;
                let receipt =
                    runtime.tick_shadow(&mut LegacyFixtureModel(f.config.clone()), next_input)?;
                (namespace, restored, receipt)
            } else {
                let (mut runtime, namespace) = typed::open_runtime(
                    files(directory.path(), NativeMemoryShadowStartV1::Recover),
                    profile(&f.config),
                    &f.config,
                    f.admission.binding(),
                    owner,
                    context,
                )?;
                let restored = runtime.current_anchor()?;
                let receipt = runtime.tick_shadow_with_inference_control(
                    &mut InferenceControlModelPort::new(&mut TypedFixtureModel(f.config.clone())),
                    next_input,
                )?;
                (namespace, restored, receipt)
            };
            assert_eq!(restored_namespace, namespace);
            assert_eq!(restored_anchor, Some(anchor));
            assert_eq!(second.checkpoint_before, receipt.checkpoint_after);
            assert_eq!(
                second.model_runtime.quantization_id,
                receipt.model_runtime.quantization_id
            );
            assert_eq!(
                second.model_runtime.backend_id,
                receipt.model_runtime.backend_id
            );
        }
    }
    Ok(())
}
