//! Actual sealed Memory and the durable authority registry. The label decisions
//! and expected values here are explicit qualification inputs, not classifiers.

use crate::AgentdMemoryClassificationBindingV1;
use crate::AgentdMemoryClassificationObservationV1;
use crate::AgentdMemoryClassificationOwnerV1;
use crate::AgentdMemoryClassificationRecordV1;
use crate::AgentdMemoryClassificationV1;
use crate::AgentdMemoryContextAdmissionV1;
use crate::issue_memory_classification_record_v1;
use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_types::FixedQ32;

use super::*;
use pretty_assertions::assert_eq;

fn registry(directory: &tempfile::TempDir) -> (Arc<AuthorityLeaseRegistry>, Arc<Frontier>) {
    let frontier = Arc::new(Frontier(Mutex::new(
        AuthorityLeaseFrontier::for_empty_epoch(1).expect("empty epoch"),
    )));
    let registry = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "classification-memory-owner".into(),
            frontier.clone(),
        )
        .expect("original durable registry and actual clock"),
    );
    (registry, frontier)
}

fn labels(
    registry: &AuthorityLeaseRegistry,
    memory: &AgentdOwnedMemoryCandidatesV1,
) -> Vec<AgentdMemoryClassificationRecordV1> {
    let scope = digest("qualification.physical-scope");
    let domain = digest("qualification.physical-domain");
    let cut = registry
        .verifier()
        .read_scope_snapshot(&AuthorityLeaseScopeV1 {
            operation_class: "memory-content-classification-v1".into(),
            destination_id: domain.to_string(),
            scope_sha256: *scope.as_array(),
        })
        .expect("actual authority time");
    memory
        .observation()
        .candidates
        .iter()
        .enumerate()
        .map(|(index, item)| {
            AgentdMemoryClassificationRecordV1::new(
                id(&format!("classification-memory-{index}")),
                AgentdMemoryClassificationBindingV1 {
                    memory_id: id(&item.memory_id),
                    memory_revision: item.revision,
                    content_digest: Digest32::of_bytes(item.content.as_bytes()),
                    principal: id(&memory.observation().input.owner_agent_id),
                    scope_digest: scope,
                    authority_domain_digest: domain,
                    policy_digest: digest("qualification.explicit-classification-policy"),
                    evidence_digest: digest(&format!(
                        "qualification.explicit-label-evidence-{index}"
                    )),
                    classification: AgentdMemoryClassificationV1::ContextEligible,
                },
                cut.observed_unix_ms,
                (cut.observed_unix_ms + 30_000).min(memory.observation().input.deadline_unix_ms),
            )
            .expect("explicit finite label for these exact Memory bytes")
        })
        .collect()
}

fn pin(
    registry: &Arc<AuthorityLeaseRegistry>,
    rows: &[AgentdMemoryClassificationRecordV1],
) -> Arc<AgentdMemoryClassificationOwnerV1> {
    let first = &rows[0].binding;
    AgentdMemoryClassificationOwnerV1::pin(
        registry,
        first.principal.clone(),
        1,
        first.scope_digest,
        first.authority_domain_digest,
        first.policy_digest,
        rows.to_vec(),
    )
    .expect("original issued labels")
}

fn admissions(
    observed: &AgentdMemoryClassificationObservationV1,
) -> Vec<AgentdMemoryContextAdmissionV1> {
    observed
        .records()
        .iter()
        .enumerate()
        .map(|(index, label)| {
            AgentdMemoryContextAdmissionV1 {
                admission: ContextAdmissionRecordV2::new(
                    id(&format!("classified-context-{index}")),
                    ContextAdmissionBindingV2 {
                        item_id: label.binding.memory_id.clone(),
                        role: ContextRoleV2::UntrustedEvidence,
                        content_digest: label.binding.content_digest,
                        source_digest: observed
                            .original_observation()
                            .candidate_receipt_digest
                            .parse()
                            .expect("original read receipt"),
                        generation_vector_digest: digest("qualification.explicit-generation"),
                        scope_digest: label.binding.scope_digest,
                        authority_domain_digest: label.binding.authority_domain_digest,
                        contains_secret: false,
                    },
                    observed.observed_unix_ms(),
                    observed.deadline_unix_ms(),
                )
                .expect("explicit Context record"),
                expected_value: FixedQ32::ONE, // Qualification value, separately admitted in production.
            }
        })
        .collect()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_memory_preserves_selected_labels_when_context_issuer_advances_global_revision()
 {
    let (test, _model, source) = physical_probe(Some("second actual lemon candidate")).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("actual Memory read");
    let memory_cut = cut_digest(&test).await;
    let directory = tempfile::tempdir().expect("authority directory");
    let (registry, _frontier) = registry(&directory);
    let rows = labels(&registry, &memory);
    for row in &rows {
        issue_memory_classification_record_v1(&registry, 1, row).expect("explicit issuer");
    }
    let owner = pin(&registry, &rows);
    let before = registry.frontier().expect("actual frontier");
    let observed = memory
        .observe_classifications(&owner)
        .expect("actual eligible labels");
    assert_eq!(observed.records(), rows);
    assert_eq!(observed.original_observation(), memory.observation());
    let admissions = admissions(&observed);
    observed
        .require_current_admissions(&admissions)
        .expect("original full plan");
    assert_eq!(registry.frontier().expect("no read write"), before);
    for row in &admissions {
        issue_context_admission_record_v1(
            &registry,
            memory.observation().input.owner_agent_id.clone(),
            1,
            &row.admission,
        )
        .expect("separate original Context issuer");
    }
    let after = registry
        .frontier()
        .expect("Context advanced the global revision");
    assert!(after.store_revision > before.store_revision);
    observed
        .require_current_admissions(&admissions)
        .expect("selected classification leases unchanged");
    assert_eq!(registry.frontier().expect("no reissue"), after);
    assert_eq!(
        cut_digest(&test).await,
        memory_cut,
        "classification reads never rewrite Memory"
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_memory_rejects_unknown_secret_missing_and_wrong_exact_rows() {
    let (test, _model, source) = physical_probe(Some("second actual lemon candidate")).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("actual Memory read");
    let memory_cut = cut_digest(&test).await;
    for fault in 0..7 {
        let directory = tempfile::tempdir().expect("separate authority");
        let (registry, _frontier) = registry(&directory);
        let mut rows = labels(&registry, &memory);
        assert!(rows.len() >= 2);
        match fault {
            0 => rows[0].binding.classification = AgentdMemoryClassificationV1::Unknown,
            1 => rows[0].binding.classification = AgentdMemoryClassificationV1::ContainsSecret,
            2 => {
                rows.pop();
            }
            3 => rows[0].binding.memory_revision += 1,
            4 => rows[0].binding.content_digest = digest("different actual bytes"),
            5 => rows[0].binding.memory_id = id("another-memory-row"),
            6 => {
                for row in &mut rows {
                    row.binding.principal = id("another-principal");
                }
            }
            _ => unreachable!(),
        }
        for row in &mut rows {
            row.record_digest = row.compute_digest();
            issue_memory_classification_record_v1(&registry, 1, row)
                .expect("explicit real label issue");
        }
        let owner = pin(&registry, &rows);
        let before = registry.frontier().expect("frontier");
        assert!(
            memory.observe_classifications(&owner).is_err(),
            "fault {fault}"
        );
        assert_eq!(registry.frontier().expect("no mutation"), before);
    }
    assert_eq!(cut_digest(&test).await, memory_cut);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_admissions_reject_secret_scope_domain_payload_receipt_and_extended_deadline()
 {
    let (test, _model, source) = physical_probe(Some("second actual lemon candidate")).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("actual Memory");
    let directory = tempfile::tempdir().expect("authority directory");
    let (registry, _frontier) = registry(&directory);
    let rows = labels(&registry, &memory);
    for row in &rows {
        issue_memory_classification_record_v1(&registry, 1, row).expect("issuer");
    }
    let owner = pin(&registry, &rows);
    let observed = memory
        .observe_classifications(&owner)
        .expect("actual labels");
    let before = registry.frontier().expect("frontier");
    for fault in 0..9 {
        let mut plan = admissions(&observed);
        match fault {
            0 => plan[0].admission.contains_secret = true,
            1 => plan[0].admission.scope_digest = digest("wrong-scope"),
            2 => plan[0].admission.authority_domain_digest = digest("wrong-domain"),
            3 => plan[0].admission.content_digest = digest("wrong-content"),
            4 => plan[0].admission.source_digest = digest("wrong-read-receipt"),
            5 => plan[0].admission.expires_unix_ms += 1,
            6 => plan[0].admission.issued_unix_ms -= 1,
            7 => plan.reverse(),
            8 => {
                plan.pop();
            }
            _ => unreachable!(),
        }
        for row in &mut plan {
            row.admission.record_digest = row.admission.compute_digest();
        }
        assert!(
            observed.require_current_admissions(&plan).is_err(),
            "fault {fault}"
        );
    }
    assert_eq!(registry.frontier().expect("no issuance"), before);
    registry
        .revoke(rows[0].classification_id.as_str(), 1, [9; 32])
        .expect("actual revoke");
    assert!(
        observed
            .require_current_admissions(&admissions(&observed))
            .is_err()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_memory_observations_never_adopt_reopened_owners_or_withdrawn_publications()
{
    let (test, _model, source) = physical_probe(None).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("actual Memory");
    let directory = tempfile::tempdir().expect("authority directory");
    let (registry, frontier) = registry(&directory);
    let rows = labels(&registry, &memory);
    for row in &rows {
        issue_memory_classification_record_v1(&registry, 1, row).expect("issuer");
    }
    let owner = pin(&registry, &rows);
    let observed = memory
        .observe_classifications(&owner)
        .expect("original observation");
    assert_eq!(Arc::strong_count(&owner), 1);
    assert_eq!(Arc::strong_count(&registry), 1);
    drop(owner);
    let fresh_owner = pin(&registry, &rows);
    assert!(
        observed.require_current().is_err(),
        "a replacement owner cannot adopt this observation"
    );
    let second = memory
        .observe_classifications(&fresh_owner)
        .expect("new explicit observation");
    drop(registry);
    assert!(second.require_current().is_err());
    let reopened = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "classification-memory-owner".into(),
            frontier,
        )
        .expect("actual cold reopen with the original protected frontier"),
    );
    let reopened_owner = pin(&reopened, &rows);
    let third = memory
        .observe_classifications(&reopened_owner)
        .expect("separate new owner observation");
    assert!(
        second.require_current().is_err(),
        "cold reopen cannot rebind the old weak registry"
    );
    test.owner
        .take(&id(&test.request.body.run_id))
        .expect("withdraw original publication")
        .expect("original published record");
    assert!(third.require_current().is_err());
    assert!(memory.observe_classifications(&reopened_owner).is_err());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_labels_follow_actual_memory_subsets_and_order_without_reissuing() {
    let (test, _model, source) = physical_probe(Some("second actual lemon candidate")).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("actual complete Memory");
    let directory = tempfile::tempdir().expect("authority directory");
    let (registry, _frontier) = registry(&directory);
    let mut rows = labels(&registry, &memory);
    assert!(rows.len() >= 2);
    for row in &rows {
        issue_memory_classification_record_v1(&registry, 1, row).expect("issuer");
    }
    rows.reverse();
    let owner = pin(&registry, &rows);
    let observed = memory
        .observe_classifications(&owner)
        .expect("Memory order selects labels");
    let ids: Vec<_> = observed
        .records()
        .iter()
        .map(|row| row.binding.memory_id.to_string())
        .collect();
    assert_eq!(
        ids,
        memory
            .observation()
            .candidates
            .iter()
            .map(|row| row.memory_id.clone())
            .collect::<Vec<_>>()
    );
    let mut wrong_order = admissions(&observed);
    wrong_order.reverse();
    assert!(observed.require_current_admissions(&wrong_order).is_err());
    let subset = source
        .read_candidates("lemon", 1)
        .await
        .expect("separate actual subset read");
    assert_eq!(subset.observation().candidates.len(), 1);
    let selected = subset
        .observe_classifications(&owner)
        .expect("actual subset of pinned labels");
    assert_eq!(selected.records().len(), 1);
    assert_eq!(
        selected.records()[0].binding.memory_id.as_str(),
        subset.observation().candidates[0].memory_id
    );
    let unselected = rows
        .iter()
        .find(|row| row.binding.memory_id != selected.records()[0].binding.memory_id)
        .expect("an actually unselected label");
    registry
        .revoke(unselected.classification_id.as_str(), 1, [8; 32])
        .expect("revoke unrelated label");
    let frontier = registry.frontier().expect("after explicit revoke");
    selected
        .require_current_admissions(&admissions(&selected))
        .expect("selected original lease unchanged");
    subset
        .observe_classifications(&owner)
        .expect("unselected revoke cannot block a new selected observation");
    assert!(
        observed.require_current().is_err(),
        "the larger observation selected the revoked label"
    );
    assert_eq!(
        registry.frontier().expect("no label replay or issuance"),
        frontier
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn classification_old_labels_cannot_cover_a_changed_actual_memory_population() {
    let (test, source, memory) = super::super::start_probe().await;
    let directory = tempfile::tempdir().expect("authority directory");
    let (registry, _frontier) = registry(&directory);
    let rows = labels(&registry, &memory);
    for row in &rows {
        issue_memory_classification_record_v1(&registry, 1, row).expect("issuer");
    }
    let owner = pin(&registry, &rows);
    memory
        .observe_classifications(&owner)
        .expect("original exact population");
    let before = registry.frontier().expect("classification frontier");
    super::super::seed_memory_value(
        &test,
        "classification-new-lemon",
        "new actual lemon Memory content",
    )
    .await;
    let changed = source
        .read_candidates("lemon", 4)
        .await
        .expect("separate actual Memory read");
    assert!(changed.observation().candidates.len() > memory.observation().candidates.len());
    assert!(
        changed.observe_classifications(&owner).is_err(),
        "no default labels for new Memory"
    );
    assert_eq!(registry.frontier().expect("no reclassification"), before);
    test.stop().await;
}
