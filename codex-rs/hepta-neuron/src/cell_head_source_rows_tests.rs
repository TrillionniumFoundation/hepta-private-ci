//! Actual private rows plus hostile data-only transport; no fitted-model score.

use super::*;
use crate::cell_head_source_set_observations::SourceSpec;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;

const MAX_PAYLOAD: usize = 1_048_576;
const MAX_DOCUMENT: usize = 65_536;

// Independent test descriptions preserve the wire field order when a hostile
// producer changes a field and recomputes every transport digest. They never
// construct a private learner, SourceSet, feature batch or permission.
#[derive(Serialize, Deserialize)]
struct TestPayload {
    profile: String,
    target: [[u8; 32]; 4],
    generations: [u64; 2],
    contexts: Vec<([u8; 32], SourceSpec)>,
    rows: Vec<CellHeadSourceRowObservationV1>,
}

#[derive(Serialize, Deserialize)]
struct TestShard {
    profile: String,
    payload_digest: [u8; 32],
    payload_bytes: usize,
    part_index: usize,
    part_count: usize,
    fragment: String,
}

fn small_view() -> TestResult<CellHeadSourceRowsViewV1> {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    Ok(sources.learner(&n)?.source_rows_view(&n.binding)?)
}

fn large_view() -> TestResult<CellHeadSourceRowsViewV1> {
    let n = super::support::large_numerical_for_shape(
        /*input_width*/ 64, /*action_width*/ 15,
    )?;
    let sources = Sources::new(&n, /*count*/ 16, /*sharded*/ false)?;
    Ok(sources.learner(&n)?.source_rows_view(&n.binding)?)
}

fn decode(documents: &[String], maximum: usize) -> Result<DecodedCellHeadSourceRowsV1, E> {
    DecodedCellHeadSourceRowsV1::from_memory_shards(
        &documents.iter().map(String::as_str).collect::<Vec<_>>(),
        maximum,
    )
}

fn one_shard(payload: &TestPayload) -> TestResult<Vec<String>> {
    let body = serde_json::to_string(payload)?;
    Ok(vec![serde_json::to_string(&TestShard {
        profile: "hepta.cell.action-only.source-rows.memory-shard.v1".into(),
        payload_digest: Digest32::of_bytes(body.as_bytes()).into_array(),
        payload_bytes: body.len(),
        part_index: 0,
        part_count: 1,
        fragment: body,
    })?])
}

struct ObserveUse {
    original: Authority,
    expected: CellHeadSourceRowsViewV1,
    source_checks: usize,
    model_checks: usize,
}

impl CellHeadSourceSetTrainingAuthorizationOwnerV1 for ObserveUse {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        let view = usage.source_rows_view()?;
        if view != self.expected {
            return Err(E::ContextMismatch);
        }
        let subset = view.select(&grant.rows)?;
        decode(&subset.to_memory_shards(MAX_PAYLOAD)?, MAX_PAYLOAD)?
            .require_actual_rows(&view, &grant.rows)?;
        self.source_checks += 1;
        self.original.read_source_use(usage, grant)
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if usage.source_rows_view()? != self.expected {
            return Err(E::ContextMismatch);
        }
        self.model_checks += 1;
        self.original.read_model_update(usage)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.original.with_model_update(usage, consume)
    }
}

#[test]
fn actual_strict_live_preview_and_use_rows_match_without_fitting() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let mut learner = sources.learner(&n)?;
    let actual = learner.source_rows_view(&n.binding)?;
    assert_eq!(
        actual.rows().len(),
        n.data.training.len() + n.data.retention.len()
    );
    for row in actual.rows() {
        let original = match row.kind().ok_or("missing observed role")? {
            CellHeadSourceGrantRowKindV1::Training => n
                .data
                .training
                .iter()
                .find(|r| r.row_id == row.row_id())
                .map(|r| r.source_digest),
            CellHeadSourceGrantRowKindV1::Retention => n
                .data
                .retention
                .iter()
                .find(|r| r.row_id == row.row_id())
                .map(|r| r.source_digest),
        };
        assert_eq!(original, Some(row.source_digest()));
    }
    let request = n.request(&learner)?;
    let mut journal = open(&temp, sources.owners(&n)?)?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    assert_eq!(preview.source_rows_view()?, actual);
    let mut authority = ObserveUse {
        original: Authority::install(&temp, &preview)?,
        expected: actual,
        source_checks: 0,
        model_checks: 0,
    };
    let permit = journal.admit(&mut learner, &request, &n.binding, &mut authority)?;
    drop(permit);
    assert_eq!((authority.source_checks, authority.model_checks), (3, 1));
    assert_eq!(authority.original.reads, [1, 1, 1, 1]);
    assert_eq!(authority.original.consumer_entries, 0);
    assert!(learner.attempt_receipt().is_none());
    // This is a real dropped admission, not an invented successful completion.
    assert!(matches!(
        journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
    ));
    Ok(())
}

#[test]
fn independent_payload_ignores_outer_grants_frontiers_and_moment_partitioning() -> TestResult {
    let temp = Temp::new()?;
    let (mut n, sources) = setup(&temp, "candidate")?;
    let (before, original_use) = {
        let learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open(&temp, sources.owners(&n)?)?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        (learner.source_rows_view(&n.binding)?, preview.digest())
    };
    n.data.source_frontier = d("different-original-permission-frontier");
    n.data.source_receipt_digest = d("different-outer-memory-revision-and-citations");
    n.data.credit_profile_digest = d("different-outer-credit-not-a-row");
    n.plan.ridge.ridge = 6.0;
    let normalized = Sources::new(&n, /*count*/ 2, /*sharded*/ true)?;
    let learner = normalized.learner(&n)?;
    let after = learner.source_rows_view(&n.binding)?;
    assert_eq!(after, before);
    assert_eq!(
        after.to_memory_shards(MAX_PAYLOAD)?,
        before.to_memory_shards(MAX_PAYLOAD)?
    );
    let mut owners = normalized.owners(&n)?;
    owners.budget.maximum_material_bytes -= 1;
    for grant in &mut owners.sources {
        grant.authorization_id = id(&format!("new-{}", grant.authorization_id.as_str()));
        grant.frozen_frontier = d("new-outer-frozen-frontier");
    }
    let other = Temp::new()?;
    let mut journal = open(&other, owners)?;
    let preview = journal.preview(&learner, &n.request(&learner)?, &n.binding)?;
    assert_ne!(preview.digest(), original_use);
    assert_eq!(preview.source_rows_view()?, before);
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn exact_selected_rows_bind_context_role_and_complete_subset() -> TestResult {
    let actual = small_view()?;
    let all = actual.row_bindings();
    let mut reversed = all.clone();
    reversed.reverse();
    assert_eq!(actual.select(&reversed)?, actual);
    let subset = actual.select(&all[..1])?;
    let observed = decode(&subset.to_memory_shards(MAX_PAYLOAD)?, MAX_PAYLOAD)?;
    observed.require_actual_rows(&actual, &all[..1])?;
    assert_eq!(
        observed.require_actual_rows(&actual, &all),
        Err(E::ContextMismatch)
    );
    assert_eq!(actual.select(&[]), Err(E::CapacityExceeded));
    assert_eq!(
        actual.select(&[all[0].clone(), all[0].clone()]),
        Err(E::ContextMismatch)
    );
    for field in 0..3 {
        let mut changed = all[0].clone();
        match field {
            0 => changed.context_digest = d("unassigned-context"),
            1 => changed.row_id = d("absent-row"),
            _ => {
                changed.kind = match changed.kind {
                    CellHeadSourceGrantRowKindV1::Training => {
                        CellHeadSourceGrantRowKindV1::Retention
                    }
                    CellHeadSourceGrantRowKindV1::Retention => {
                        CellHeadSourceGrantRowKindV1::Training
                    }
                }
            }
        }
        assert_eq!(actual.select(&[changed]), Err(E::ContextMismatch));
    }
    Ok(())
}

#[test]
fn maximal_actual_private_shape_roundtrips_bounded_complete_documents() -> TestResult {
    let actual = large_view()?;
    assert_eq!(actual.rows().len(), 512);
    let body = actual.to_payload_bytes(MAX_PAYLOAD)?;
    let mut documents = actual.to_memory_shards(body.len())?;
    assert!((2..=16).contains(&documents.len()));
    assert!(
        documents
            .iter()
            .all(|d| !d.is_empty() && d.len() <= MAX_DOCUMENT)
    );
    // Header and JSON string escaping are part of each measured document.
    assert!(documents.iter().map(String::len).sum::<usize>() > body.len());
    documents.reverse();
    let restored = decode(&documents, body.len())?;
    assert_eq!(restored.payload_digest(), Digest32::of_bytes(&body));
    assert_eq!(restored.rows(), actual.rows());
    restored.require_actual_rows(&actual, &actual.row_bindings())?;
    assert!(decode(&documents, body.len() - 1).is_err());
    assert_eq!(
        actual.to_payload_bytes(body.len() - 1),
        Err(E::CapacityExceeded)
    );
    Ok(())
}

#[test]
fn missing_duplicate_extra_and_mixed_payload_fragments_are_rejected() -> TestResult {
    let actual = large_view()?;
    let documents = actual.to_memory_shards(MAX_PAYLOAD)?;
    assert!(documents.len() > 1);
    assert!(decode(&documents[..documents.len() - 1], MAX_PAYLOAD).is_err());
    let mut duplicate = documents.clone();
    duplicate[1] = duplicate[0].clone();
    assert!(decode(&duplicate, MAX_PAYLOAD).is_err());
    let mut extra = documents.clone();
    extra.push(documents[0].clone());
    assert!(decode(&extra, MAX_PAYLOAD).is_err());
    for field in 0..5 {
        let mut changed = documents.clone();
        let mut part: TestShard = serde_json::from_str(&changed[1])?;
        match field {
            0 => part.payload_digest = d("another-complete-dataset").into_array(),
            1 => part.payload_bytes += 1,
            2 => part.part_count -= 1,
            3 => part.part_index = part.part_count,
            _ => {
                part.fragment.pop();
            }
        }
        changed[1] = serde_json::to_string(&part)?;
        assert!(
            decode(&changed, MAX_PAYLOAD).is_err(),
            "accepted header mutation {field}"
        );
    }
    Ok(())
}

#[test]
fn well_framed_untrusted_edits_still_require_actual_full_row_comparison() -> TestResult {
    let actual = small_view()?;
    let original = actual.to_payload_bytes(MAX_PAYLOAD)?;
    for field in 0..8 {
        let mut payload: TestPayload = serde_json::from_slice(&original)?;
        match field {
            0 => payload.target[0] = d("different-parent-artifact").into_array(),
            1 => payload.contexts[0].1.1 = d("different-declared-principal").into_array(),
            2 => payload.rows[0].source = d("different-original-capture").into_array(),
            3 => payload.rows[0].input = d("different-input").into_array(),
            4 => payload.rows[0].features = d("different-feature-commitment").into_array(),
            5 => payload.rows[0].values_q24[0] += 1,
            6 => payload.rows[0].targets_q24[0] += 1,
            _ => payload.rows[0].encoder = d("different-encoder").into_array(),
        }
        let documents = one_shard(&payload)?;
        // Valid framing/canonical bytes only; this is never a numerical permit.
        let observed = decode(&documents, MAX_PAYLOAD)?;
        assert_eq!(
            observed.require_actual_rows(&actual, &actual.row_bindings()),
            Err(E::ContextMismatch)
        );
    }
    Ok(())
}

#[test]
fn transport_limits_and_canonical_profile_are_enforced_before_use() -> TestResult {
    let actual = small_view()?;
    let documents = actual.to_memory_shards(MAX_PAYLOAD)?;
    for maximum in [0, MAX_PAYLOAD + 1] {
        assert_eq!(actual.to_memory_shards(maximum), Err(E::CapacityExceeded));
        assert!(matches!(
            decode(&documents, maximum),
            Err(E::CapacityExceeded)
        ));
    }
    assert!(matches!(decode(&[], MAX_PAYLOAD), Err(E::CapacityExceeded)));
    assert!(matches!(
        decode(&vec![documents[0].clone(); 17], MAX_PAYLOAD),
        Err(E::CapacityExceeded)
    ));
    assert!(matches!(
        decode(&["x".repeat(MAX_DOCUMENT + 1)], MAX_PAYLOAD),
        Err(E::CapacityExceeded)
    ));
    let mut whitespace = documents.clone();
    whitespace[0].push(' ');
    assert!(decode(&whitespace, MAX_PAYLOAD).is_err());
    let mut part: TestShard = serde_json::from_str(&documents[0])?;
    part.profile = "hepta.cell-head-training.raw.admission.v1".into();
    assert!(decode(&[serde_json::to_string(&part)?], MAX_PAYLOAD).is_err());
    let mut payload: TestPayload = serde_json::from_slice(&actual.to_payload_bytes(MAX_PAYLOAD)?)?;
    payload.profile = "unrecognized-rows-profile".into();
    assert!(decode(&one_shard(&payload)?, MAX_PAYLOAD).is_err());
    Ok(())
}

#[test]
fn raw_and_aggregate_only_learners_cannot_export_strict_source_rows() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    assert_eq!(
        n.learner()?.source_rows_view(&n.binding),
        Err(E::InvalidInput)
    );
    let aggregate = CellHeadUpdateLearnerV1::new_for_action_only_source_set(
        &n.binding,
        &n.parent,
        &n.data,
        &n.plan,
        &sources.set,
    )?;
    assert_eq!(aggregate.source_rows_view(&n.binding), Err(E::InvalidInput));
    Ok(())
}
