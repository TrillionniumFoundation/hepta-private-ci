use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;

#[path = "generation_memory_adapter_fixture.rs"]
mod fixture;

use fixture::Host;
use fixture::Materials;
use fixture::adapter;
use fixture::digest;
use fixture::parameters;

#[test]
fn unprepared_generation_template_cannot_count_or_verify_content() {
    let directory = tempfile::tempdir().expect("private paths");
    let materials = Materials::new();
    let template = adapter(directory.path(), Arc::clone(&materials));
    assert_eq!(template.tokenizer_digest(), Digest32::ZERO);
    assert!(template.identity().is_err());
    assert!(template.count_tokens(b"actual bytes").is_err());
    assert!(
        template
            .count_final_request_tokens(b"{\"input\":[]}")
            .is_err()
    );
    assert!(template.close_prepared().is_err());
    let id = |value: &str| StableId::new(value).expect("fixture ID");
    let record = ContextAdmissionRecordV2::new(
        id("denied-admission"),
        ContextAdmissionBindingV2 {
            item_id: id("denied-item"),
            role: ContextRoleV2::UntrustedEvidence,
            content_digest: digest("denied content"),
            source_digest: digest("source"),
            generation_vector_digest: digest("generation"),
            scope_digest: digest("scope"),
            authority_domain_digest: digest("domain"),
            contains_secret: true,
        },
        100,
        200,
    )
    .expect("shape only, no permission");
    let snapshot = ContextAdmissionSnapshotV2::new(
        id("denied-snapshot"),
        digest("scope"),
        digest("domain"),
        100,
        1,
        Vec::new(),
        true,
        None,
    )
    .expect("shape only, no authenticated snapshot");
    assert!(!template.verify_record(&record));
    assert!(!template.verify_snapshot(&snapshot));
    assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
    assert_eq!(materials.selection_calls.load(Ordering::SeqCst), 0);
}

#[test]
fn generation_template_requires_exact_selection_and_explicit_text_profile() {
    let directory = tempfile::tempdir().expect("private paths");
    for boundary in 0..7 {
        let (runtime, mut selection, mut profile) = parameters(directory.path());
        match boundary {
            0 => selection.provider_id = "another-provider".to_owned(),
            1 => selection.model = "another-model".to_owned(),
            2 => selection.manifest_sha256 = Digest32::ZERO,
            3 => selection.counting_profile_sha256 = Digest32::ZERO,
            4 => selection.revision = "mutable-model-tag".to_owned(),
            5 => profile.serializer_digest = digest("binary-serializer"),
            6 => profile.template_digest = digest("binary-template"),
            _ => unreachable!(),
        }
        assert!(
            AgentdGenerationMemoryAdaptersV1::new(runtime, selection, profile, Materials::new())
                .is_err()
        );
    }
    assert_eq!(
        std::fs::read_dir(directory.path())
            .expect("private paths")
            .count(),
        0
    );
}

#[test]
fn generation_request_requires_actual_scope_and_current_configuration() {
    let directory = tempfile::tempdir().expect("private paths");
    let template = adapter(directory.path(), Materials::new());
    let mut host = Host::new();
    assert!(preparation::observe_request(&template, &host.input("actual-attempt")).is_ok());
    for boundary in 0..5 {
        let mut input = host.input("actual-attempt");
        match boundary {
            0 => input.schema_version = 0,
            1 => input.turn_id = "another-turn",
            2 => input.thread_id = "another-thread",
            3 => input.provider_id = "another-provider",
            4 => input.generate = false,
            _ => unreachable!(),
        }
        assert!(preparation::observe_request(&template, &input).is_err());
    }
    drop(host.owner.take());
    assert!(preparation::observe_request(&template, &host.input("actual-attempt")).is_err());
}

#[tokio::test]
async fn generation_preparation_preserves_cancellation_and_original_deadline() {
    let directory = tempfile::tempdir().expect("private paths");
    let materials = Materials::new();
    let template = adapter(directory.path(), Arc::clone(&materials));
    let host = Host::new();
    let input = host.input("actual-attempt");
    assert!(
        Arc::clone(&template)
            .prepare_for_physical_attempt(
                &input,
                Instant::now() + Duration::from_secs(5),
                Arc::new(AtomicBool::new(true)),
            )
            .await
            .is_err()
    );
    assert!(
        template
            .prepare_for_physical_attempt(&input, Instant::now(), Arc::new(AtomicBool::new(false)),)
            .await
            .is_err()
    );
    assert_eq!(materials.selection_calls.load(Ordering::SeqCst), 0);
    assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        std::fs::read_dir(directory.path())
            .expect("private paths")
            .count(),
        0
    );
}

#[tokio::test]
async fn generation_preparation_does_not_replace_a_missing_real_asset() {
    let directory = tempfile::tempdir().expect("private paths");
    let materials = Materials::new();
    let template = adapter(directory.path(), Arc::clone(&materials));
    let host = Host::new();
    assert!(
        template
            .prepare_for_physical_attempt(
                &host.input("actual-attempt"),
                Instant::now() + Duration::from_secs(5),
                Arc::new(AtomicBool::new(false)),
            )
            .await
            .is_err()
    );
    assert!(materials.selection_calls.load(Ordering::SeqCst) >= 1);
    assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        std::fs::read_dir(directory.path())
            .expect("private paths")
            .count(),
        0
    );
}

#[tokio::test]
async fn generation_preparation_requires_current_independent_selection_and_verifier() {
    let directory = tempfile::tempdir().expect("private paths");
    let host = Host::new();
    for change_verifier in [false, true] {
        let materials = Materials::new();
        let template = adapter(directory.path(), Arc::clone(&materials));
        if change_verifier {
            materials.changed_verifier.store(true, Ordering::SeqCst);
        } else {
            materials.refuse_selection.store(true, Ordering::SeqCst);
        }
        assert!(
            template
                .prepare_for_physical_attempt(
                    &host.input("actual-attempt"),
                    Instant::now() + Duration::from_secs(5),
                    Arc::new(AtomicBool::new(false)),
                )
                .await
                .is_err()
        );
        assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
        assert_eq!(
            materials.selection_calls.load(Ordering::SeqCst),
            usize::from(!change_verifier)
        );
    }
}

#[tokio::test]
async fn generation_preparation_rechecks_real_configuration_after_material_owner() {
    let directory = tempfile::tempdir().expect("private paths");
    let materials = Materials::new();
    let template = adapter(directory.path(), Arc::clone(&materials));
    let host = Host::new();
    let owner = host.owner.as_ref().expect("actual owner").clone();
    let mut changed = host.selected.clone();
    changed.request_settings_sha256 = codex_extension_api::ModelProviderSha256Digest::parse(
        digest("changed actual request settings").to_string(),
    )
    .expect("actual configuration digest");
    *materials.after_selection.lock().expect("fixture callback") = Some(Box::new(move || {
        owner.observe(changed).expect("actual configuration change");
    }));
    assert!(
        template
            .prepare_for_physical_attempt(
                &host.input("actual-attempt"),
                Instant::now() + Duration::from_secs(5),
                Arc::new(AtomicBool::new(false)),
            )
            .await
            .is_err()
    );
    assert_eq!(materials.selection_calls.load(Ordering::SeqCst), 1);
    assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        std::fs::read_dir(directory.path())
            .expect("private paths")
            .count(),
        0
    );
}

#[tokio::test]
async fn generation_preparation_requires_actual_attempt_material_factory_before_worker() {
    let directory = tempfile::tempdir().expect("private paths");
    let materials = Materials::new();
    materials.refuse_attempt.store(true, Ordering::SeqCst);
    let template = adapter(directory.path(), Arc::clone(&materials));
    let host = Host::new();
    let error = template
        .prepare_for_physical_attempt(
            &host.input("actual-attempt"),
            Instant::now() + Duration::from_secs(5),
            Arc::new(AtomicBool::new(false)),
        )
        .await
        .err()
        .expect("the material factory refused before the absent worker was touched");
    assert!(
        error
            .detail()
            .contains("qualification attempt factory refused")
    );
    assert_eq!(materials.attempt_calls.load(Ordering::SeqCst), 1);
    assert_eq!(materials.content_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        std::fs::read_dir(directory.path())
            .expect("private paths")
            .count(),
        0
    );
}
