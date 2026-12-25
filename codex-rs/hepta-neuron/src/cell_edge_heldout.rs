//! Actual cold-artifact comparison on a bounded, declared held-out split.
//! This runner does not authenticate the split, source users, labels or backend.

use std::collections::BTreeSet;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CELL_EDGE_HELDOUT_PROFILE_V1;
use crate::CellEdgeEncoderV1;
use crate::CellEdgeHeldoutAttemptV1;
use crate::CellEdgeHeldoutCandidatesV1;
use crate::CellEdgeHeldoutErrorV1 as Error;
use crate::CellEdgeHeldoutExcludedRowV1;
use crate::CellEdgeHeldoutMetricsV1;
use crate::CellEdgeHeldoutObservationV1;
use crate::CellEdgeHeldoutPathV1 as Path;
use crate::CellEdgeHeldoutPlanV1;
use crate::CellEdgeHeldoutRowV1;
use crate::CellEdgeHeldoutRunV1;
use crate::CellEdgeSourceV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::shared_encoder::validate_input_features;

const MAX_ROWS: usize = 256;
const MAX_EXCLUSIONS: usize = 512;
const MAX_EDGE_WIDTH: usize = 64;

/// Executes NoChange, Direct and ReLU with three separately created base owners.
/// Every candidate is attempted, regardless of earlier failures. No cached batch
/// is relabeled. The host must enforce its own driver deadline and measure CPU,
/// RSS, external setup and acquisition costs; reported intervals are nested.
/// Exclusions must include all training and optimization-retention rows.
pub fn evaluate_cell_edge_holdout<D: SharedEncoderDriver>(
    candidates: &CellEdgeHeldoutCandidatesV1<'_>,
    plan: &CellEdgeHeldoutPlanV1,
    rows: &[CellEdgeHeldoutRowV1],
    exclusions: &[CellEdgeHeldoutExcludedRowV1],
    mut base_factory: impl FnMut() -> Result<SharedEncoderOwnerV1<D>, SharedEncoderError>,
) -> Result<CellEdgeHeldoutRunV1, Error> {
    let started = Instant::now();
    let (heads, binding) = preflight(candidates, plan, rows, exclusions)?;
    let context = Execution {
        parent: &heads[0],
        rows,
        binding,
        upstream: candidates.upstream_bytes,
    };
    let attempts = [
        attempt(
            &context,
            &heads[0],
            candidates.no_change.bytes,
            Path::NoChange,
            &mut base_factory,
        ),
        attempt(
            &context,
            &heads[1],
            candidates.direct.bytes,
            Path::Direct,
            &mut base_factory,
        ),
        attempt(
            &context,
            &heads[2],
            candidates.relu.bytes,
            Path::Relu,
            &mut base_factory,
        ),
    ];
    let comparison_error = if attempts.iter().any(|item| item.complete_metrics.is_none()) {
        Some(Error::Incomplete)
    } else if (0..rows.len()).any(|index| {
        let original = attempts[0].observations[index].base_feature_digest;
        original.is_none()
            || attempts[1..]
                .iter()
                .any(|item| item.observations[index].base_feature_digest != original)
    }) {
        Some(Error::Binding)
    } else {
        None
    };
    Ok(CellEdgeHeldoutRunV1 {
        input_binding_digest: binding,
        attempts,
        comparison_error,
        elapsed_nanos: started.elapsed().as_nanos(),
    })
}

fn preflight(
    candidates: &CellEdgeHeldoutCandidatesV1<'_>,
    plan: &CellEdgeHeldoutPlanV1,
    rows: &[CellEdgeHeldoutRowV1],
    exclusions: &[CellEdgeHeldoutExcludedRowV1],
) -> Result<([CellHeadV1; 3], Digest32), Error> {
    let artifacts = [candidates.no_change, candidates.direct, candidates.relu];
    if plan.evaluation_scope_digest.is_zero()
        || plan.action_semantics_digest.is_zero()
        || artifacts
            .iter()
            .any(|item| item.action_semantics_digest != plan.action_semantics_digest)
    {
        return Err(Error::Plan);
    }
    let raw = [
        artifacts[0].bytes,
        artifacts[1].bytes,
        artifacts[2].bytes,
        candidates.upstream_bytes,
    ];
    if raw
        .iter()
        .any(|bytes| bytes.is_empty() || bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1)
    {
        return Err(Error::Artifact);
    }
    if rows.is_empty()
        || rows.len() > MAX_ROWS
        || exclusions.is_empty()
        || exclusions.len() > MAX_EXCLUSIONS
    {
        return Err(Error::Rows);
    }
    let mut seen = BTreeSet::new();
    for row in rows {
        if row.row_id.is_zero()
            || row.source_digest.is_zero()
            || !seen.insert(row.row_id.into_array())
            || !(1..=17).contains(&row.targets_q24.len())
            || row
                .targets_q24
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || validate_input_features(&row.input_q24).is_err()
        {
            return Err(Error::Rows);
        }
    }
    if exclusions
        .iter()
        .any(|item| item.row_id.is_zero() || item.input_digest.is_zero())
    {
        return Err(Error::Rows);
    }
    let decode = |bytes| {
        CellHeadArtifactV1::from_bytes(bytes)
            .map(CellHeadArtifactV1::into_head)
            .map_err(|_| Error::Artifact)
    };
    let heads = [decode(raw[0])?, decode(raw[1])?, decode(raw[2])?];
    let upstream = decode(raw[3])?;
    let parent = &heads[0];
    let next = parent.generation().next().map_err(|_| Error::Binding)?;
    let base_width = parent.input_width();
    if base_width > MAX_EDGE_WIDTH
        || upstream.encoder_digest() != parent.encoder_digest()
        || upstream.generation() != parent.generation()
        || upstream.input_width() != base_width
        || base_width + upstream.action_width() > MAX_EDGE_WIDTH
    {
        return Err(Error::Binding);
    }
    for (head, width) in [
        (&heads[1], base_width),
        (&heads[2], base_width + upstream.action_width()),
    ] {
        let uncertainty = head.action_width() + 1;
        if head.cell_id() != parent.cell_id()
            || head.action_width() != parent.action_width()
            || head.generation() != next
            || head.input_width() != width
            || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
            || head.bias_q24()[uncertainty] != parent.bias_q24()[uncertainty]
            || head.weights_q24()[uncertainty * width..uncertainty * width + base_width]
                != parent.weights_q24()[uncertainty * base_width..]
            || head.weights_q24()[uncertainty * width + base_width..]
                .iter()
                .any(|v| *v != 0)
        {
            return Err(Error::Binding);
        }
    }
    let mut bytes = CELL_EDGE_HELDOUT_PROFILE_V1.as_bytes().to_vec();
    bytes.extend_from_slice(plan.evaluation_scope_digest.as_array());
    bytes.extend_from_slice(plan.action_semantics_digest.as_array());
    for artifact in raw {
        bytes.extend_from_slice(Digest32::of_bytes(artifact).as_array());
    }
    bytes.extend_from_slice(&(exclusions.len() as u64).to_be_bytes());
    for excluded in exclusions {
        bytes.extend_from_slice(excluded.row_id.as_array());
        bytes.extend_from_slice(excluded.input_digest.as_array());
    }
    bytes.extend_from_slice(&(rows.len() as u64).to_be_bytes());
    for row in rows {
        if row.targets_q24.len() != parent.action_width() + 1 {
            return Err(Error::Rows);
        }
        let input = canonical_shared_encoder_input_digest_v1(&row.input_q24);
        if exclusions
            .iter()
            .any(|item| item.row_id == row.row_id || item.input_digest == input)
        {
            return Err(Error::SplitOverlap);
        }
        for digest in [row.row_id, row.source_digest, input] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&(row.targets_q24.len() as u64).to_be_bytes());
        for target in &row.targets_q24 {
            bytes.extend_from_slice(&target.to_be_bytes());
        }
    }
    Ok((heads, Digest32::of_bytes(&bytes)))
}

struct Execution<'a> {
    parent: &'a CellHeadV1,
    rows: &'a [CellEdgeHeldoutRowV1],
    binding: Digest32,
    upstream: &'a [u8],
}

fn attempt<D: SharedEncoderDriver>(
    context: &Execution<'_>,
    head: &CellHeadV1,
    artifact: &[u8],
    path: Path,
    factory: &mut impl FnMut() -> Result<SharedEncoderOwnerV1<D>, SharedEncoderError>,
) -> CellEdgeHeldoutAttemptV1 {
    let started = Instant::now();
    let mut record = CellEdgeHeldoutAttemptV1 {
        path,
        artifact_digest: Digest32::of_bytes(artifact),
        head_digest: head.head_digest(),
        encoder_digest: head.encoder_digest(),
        edge_binding: None,
        setup_error: None,
        observations: context
            .rows
            .iter()
            .map(|row| CellEdgeHeldoutObservationV1 {
                row_id: row.row_id,
                input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
                request_id: None,
                feature_digest: None,
                base_feature_digest: None,
                output: Err(Error::NotRun),
            })
            .collect(),
        base_owner_attempts: 0,
        downstream_head_attempts: 0,
        downstream_affine_products_bound: 0,
        encoder_cost: None,
        complete_metrics: None,
        elapsed_nanos: 0,
    };
    let setup = (|| {
        let mut base = factory().map_err(|_| Error::Factory)?;
        if base.encoder_digest() != context.parent.encoder_digest()
            || base.generation() != context.parent.generation()
        {
            return Err(Error::Binding);
        }
        let source = match path {
            Path::NoChange => {
                run_rows(context, head, &mut base, &mut record);
                return Ok(());
            }
            Path::Direct => CellEdgeSourceV1::Direct {
                input_width: context.parent.input_width(),
            },
            Path::Relu => CellEdgeSourceV1::Relu {
                artifact_bytes: context.upstream.to_vec(),
            },
        };
        let edge = CellEdgeEncoderV1::new(base, source).map_err(|_| Error::Binding)?;
        record.edge_binding = Some(edge.binding().clone());
        record.encoder_cost = Some(edge.cost().clone());
        if edge.binding().encoder_digest != head.encoder_digest()
            || edge.binding().output_width != head.input_width()
        {
            return Err(Error::Binding);
        }
        let mut owner = edge
            .into_owner(head.generation())
            .map_err(|_| Error::Binding)?;
        run_rows(context, head, &mut owner, &mut record);
        let driver = owner.into_driver();
        record.base_owner_attempts = driver.cost().base_owner_attempts;
        record.encoder_cost = Some(driver.cost().clone());
        Ok(())
    })();
    record.setup_error = setup.err();
    record.complete_metrics = metrics(context.rows, &record.observations);
    record.elapsed_nanos = started.elapsed().as_nanos();
    record
}

fn run_rows<D: SharedEncoderDriver>(
    context: &Execution<'_>,
    head: &CellHeadV1,
    owner: &mut SharedEncoderOwnerV1<D>,
    record: &mut CellEdgeHeldoutAttemptV1,
) {
    let path = match record.path {
        Path::NoChange => "original",
        Path::Direct => "direct",
        Path::Relu => "relu",
    };
    let binding = context.binding;
    for (index, row) in context.rows.iter().enumerate() {
        let observed = &mut record.observations[index];
        let request_id = match StableId::new(format!("edge-heldout-{binding}-{path}-{index}")) {
            Ok(id) => id,
            Err(_) => {
                observed.output = Err(Error::Binding);
                continue;
            }
        };
        observed.request_id = Some(request_id.clone());
        let request = SharedEncoderRequestV1 {
            request_id,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: observed.input_digest,
            input_features_q24: row.input_q24.clone(),
        };
        record.base_owner_attempts += 1;
        let batch = match owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id())) {
            Ok(batch) => batch,
            Err(_) => {
                observed.output = Err(Error::Encoder);
                continue;
            }
        };
        observed.feature_digest = Some(batch.feature_digest());
        let Some(prefix) = batch
            .feature_vector_q24()
            .get(..context.parent.input_width())
        else {
            observed.output = Err(Error::Encoder);
            continue;
        };
        observed.base_feature_digest = Some(canonical_shared_encoder_feature_digest_v1(prefix));
        record.downstream_head_attempts += 1;
        record.downstream_affine_products_bound +=
            (head.input_width() * (head.action_width() + 2)) as u64;
        observed.output = head.evaluate(&batch).map_err(|_| Error::Head);
    }
}

fn metrics(
    rows: &[CellEdgeHeldoutRowV1],
    observations: &[CellEdgeHeldoutObservationV1],
) -> Option<CellEdgeHeldoutMetricsV1> {
    let mut metrics = CellEdgeHeldoutMetricsV1 {
        rows: rows.len(),
        action_matches: 0,
        action_squared_error_q48: 0,
        value_squared_error_q48: 0,
    };
    for (row, observed) in rows.iter().zip(observations) {
        let output = observed.output.as_ref().ok()?;
        if output.abstain {
            return None;
        }
        let actions = output.action_logits_q24.len();
        let targets = &row.targets_q24[..actions];
        metrics.action_matches +=
            usize::from(best_action(&output.action_logits_q24) == best_action(targets));
        for (actual, target) in output.action_logits_q24.iter().zip(targets) {
            metrics.action_squared_error_q48 += (i128::from(*actual) - i128::from(*target))
                .unsigned_abs()
                .pow(2);
        }
        metrics.value_squared_error_q48 += (i128::from(output.value_q24)
            - i128::from(row.targets_q24[actions]))
        .unsigned_abs()
        .pow(2);
    }
    Some(metrics)
}

fn best_action(values: &[i64]) -> usize {
    (1..values.len()).fold(0, |best, index| {
        if values[index] > values[best] {
            index
        } else {
            best
        }
    })
}

#[cfg(test)]
#[path = "cell_edge_heldout_tests.rs"]
mod tests;
