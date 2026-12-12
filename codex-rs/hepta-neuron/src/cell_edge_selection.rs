//! Conditional ridge fitting over exactly two declared structures: direct, or
//! one immutable upstream ReLU edge. This is not autonomous topology discovery.

use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;

use crate::CellEdgeAttemptV1;
use crate::CellEdgeEncoderV1;
use crate::CellEdgeFitOutcomeV1;
use crate::CellEdgeSelectionError;
use crate::CellEdgeSelectionPlanV1;
use crate::CellEdgeSelectionRunV1;
use crate::CellEdgeSourceV1;
use crate::CellEdgeTopologyV1;
use crate::CellEdgeTrainingRowV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::fit_cell_head_ridge;
use crate::shared_encoder::validate_input_features;

/// Uses original FP64 ridge and actual Q24 inference on the training rows.
/// This is a conditional training objective, not held-out performance. Each
/// factory call constructs an actual base owner; no cached batch is relabeled.
/// CPU/RSS and external owner setup must be measured by the surrounding runner.
pub fn select_cell_edge<D: SharedEncoderDriver>(
    parent: &CellHeadV1,
    upstream_artifact: &[u8],
    plan: &CellEdgeSelectionPlanV1,
    rows: &[CellEdgeTrainingRowV1],
    mut base_factory: impl FnMut() -> Result<SharedEncoderOwnerV1<D>, SharedEncoderError>,
) -> CellEdgeSelectionRunV1 {
    let started = Instant::now();
    let attempts = [
        attempt(
            parent,
            upstream_artifact,
            plan,
            rows,
            &mut base_factory,
            CellEdgeTopologyV1::Direct,
        ),
        attempt(
            parent,
            upstream_artifact,
            plan,
            rows,
            &mut base_factory,
            CellEdgeTopologyV1::Relu,
        ),
    ];
    let selected = match (&attempts[0].outcome, &attempts[1].outcome) {
        (Ok(direct), Ok(edge)) => Some(if edge.score.objective_q72 < direct.score.objective_q72 {
            CellEdgeTopologyV1::Relu
        } else {
            CellEdgeTopologyV1::Direct
        }),
        (Err(_), _) | (_, Err(_)) => None,
    };
    CellEdgeSelectionRunV1 {
        original_parent_head_digest: parent.head_digest(),
        plan: plan.clone(),
        training_rows: rows.len(),
        attempts,
        selected,
        elapsed_nanos: started.elapsed().as_nanos(),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn attempt<D: SharedEncoderDriver>(
    parent: &CellHeadV1,
    upstream_artifact: &[u8],
    plan: &CellEdgeSelectionPlanV1,
    rows: &[CellEdgeTrainingRowV1],
    base_factory: &mut impl FnMut() -> Result<SharedEncoderOwnerV1<D>, SharedEncoderError>,
    topology: CellEdgeTopologyV1,
) -> CellEdgeAttemptV1 {
    let started = Instant::now();
    let mut record = CellEdgeAttemptV1 {
        topology,
        binding: None,
        expanded_parent_head_digest: None,
        trainable_scalars: 0,
        downstream_scalars: 0,
        upstream_scalars: 0,
        fit_attempts: 0,
        downstream_evaluation_attempts: 0,
        downstream_affine_products_bound: 0,
        fit_elapsed_nanos: 0,
        encoder_cost: None,
        elapsed_nanos: 0,
        outcome: Err(CellEdgeSelectionError::Plan),
    };
    record.outcome = (|| {
        if plan.fit.ridge
            != plan
                .objective
                .ridge_f64()
                .map_err(CellEdgeSelectionError::Objective)?
        {
            return Err(CellEdgeSelectionError::Plan);
        }
        if rows.is_empty() || rows.len() > 256 {
            return Err(CellEdgeSelectionError::Rows);
        }
        // Reject the complete borrowed payload before a factory, a physical
        // forward, hashing or copying. A malformed late row must not consume
        // earlier rows' model work, and caller-sized vectors stay borrowed.
        for (index, row) in rows.iter().enumerate() {
            if row.row_id.is_zero()
                || row.source_digest.is_zero()
                || row.targets_q24.len() != parent.action_width() + 1
                || row
                    .targets_q24
                    .iter()
                    .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
                || rows[..index].iter().any(|prior| prior.row_id == row.row_id)
            {
                return Err(CellEdgeSelectionError::Rows);
            }
            validate_input_features(&row.input_q24).map_err(CellEdgeSelectionError::Encoder)?;
        }
        if topology == CellEdgeTopologyV1::Relu
            && upstream_artifact.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1
        {
            return Err(CellEdgeSelectionError::Source(
                crate::CellEdgeError::Artifact,
            ));
        }
        let base = base_factory().map_err(CellEdgeSelectionError::Encoder)?;
        let source = match topology {
            CellEdgeTopologyV1::Direct => CellEdgeSourceV1::Direct {
                input_width: parent.input_width(),
            },
            CellEdgeTopologyV1::Relu => CellEdgeSourceV1::Relu {
                artifact_bytes: upstream_artifact.to_vec(),
            },
        };
        let mut driver =
            CellEdgeEncoderV1::new(base, source).map_err(CellEdgeSelectionError::Source)?;
        record.encoder_cost = Some(driver.cost().clone());
        let binding = driver.binding().clone();
        record.binding = Some(binding.clone());
        if parent.encoder_digest() != binding.base_encoder_digest
            || parent.input_width() != binding.input_width
        {
            return Err(CellEdgeSelectionError::Binding);
        }
        let width = binding.output_width;
        let extra = width - parent.input_width();
        record.trainable_scalars = (parent.action_width() + 1) * (width + 1);
        record.downstream_scalars = (parent.action_width() + 2) * (width + 1);
        let extra_units = match topology {
            CellEdgeTopologyV1::Direct => 0,
            CellEdgeTopologyV1::Relu => {
                record.upstream_scalars = (parent.input_width() + 1) * (extra + 2);
                // Upstream affine terms + ReLU comparisons + added downstream terms.
                parent.input_width() * (extra + 2) + extra + extra * (parent.action_width() + 2)
            }
        };
        let mut weights = Vec::with_capacity(width * (parent.action_width() + 2));
        for row in parent.weights_q24().chunks(parent.input_width()) {
            weights.extend_from_slice(row);
            weights.resize(weights.len() + extra, 0);
        }
        let bias = parent.bias_q24().to_vec();
        let digest = canonical_cell_head_digest_v1(
            parent.cell_id(),
            parent.generation(),
            binding.encoder_digest,
            width,
            parent.action_width(),
            &weights,
            &bias,
            parent.abstain_threshold_q24(),
        );
        let prior = CellHeadV1::new(
            parent.cell_id().clone(),
            parent.generation(),
            binding.encoder_digest,
            digest,
            width,
            parent.action_width(),
            weights,
            bias,
            parent.abstain_threshold_q24(),
        )
        .map_err(CellEdgeSelectionError::Head)?;
        record.expanded_parent_head_digest = Some(prior.head_digest());
        let mut owner = driver
            .into_owner(prior.generation())
            .map_err(CellEdgeSelectionError::Encoder)?;
        let fitted = (|| {
            let samples = encode_rows(&mut owner, &prior, rows)?;
            record.fit_attempts += 1;
            let fit_started = Instant::now();
            let result = fit_cell_head_ridge(&prior, &plan.fit, &samples);
            record.fit_elapsed_nanos = fit_started.elapsed().as_nanos();
            result.map_err(CellEdgeSelectionError::Fit)
        })();
        driver = owner.into_driver();
        record.encoder_cost = Some(driver.cost().clone());
        let fitted = fitted?;
        let raw = fitted
            .artifact()
            .to_bytes()
            .map_err(|_| CellEdgeSelectionError::Artifact)?;
        let artifact =
            CellHeadArtifactV1::from_bytes(&raw).map_err(|_| CellEdgeSelectionError::Artifact)?;
        let head = artifact.head();
        owner = driver
            .into_owner(head.generation())
            .map_err(CellEdgeSelectionError::Encoder)?;
        let evaluated = (|| {
            let samples = encode_rows(&mut owner, head, rows)?;
            // Original Head/target bounds are +/-8 Q24, <=256 rows and <=17
            // trained outputs. Loss and <=1170 parameter squares fit in u128.
            let mut loss = 0_u128;
            for sample in samples {
                record.downstream_evaluation_attempts += 1;
                record.downstream_affine_products_bound +=
                    (head.input_width() * (head.action_width() + 2)) as u64;
                let output = head
                    .evaluate(&sample.features)
                    .map_err(CellEdgeSelectionError::Head)?;
                if output.abstain {
                    return Err(CellEdgeSelectionError::Abstain);
                }
                for (predicted, target) in output
                    .action_logits_q24
                    .iter()
                    .chain(std::iter::once(&output.value_q24))
                    .zip(sample.targets_q24)
                {
                    let error = (i128::from(*predicted) - i128::from(target)).unsigned_abs();
                    loss += error * error;
                }
            }
            let drift = head
                .weights_q24()
                .iter()
                .chain(head.bias_q24())
                .zip(prior.weights_q24().iter().chain(prior.bias_q24()))
                .map(|(new, old)| {
                    let d = (i128::from(*new) - i128::from(*old)).unsigned_abs();
                    d * d
                })
                .sum();
            plan.objective
                .score(loss, drift, rows.len(), extra_units as u64)
                .map_err(CellEdgeSelectionError::Objective)
        })();
        driver = owner.into_driver();
        record.encoder_cost = Some(driver.cost().clone());
        Ok(CellEdgeFitOutcomeV1 {
            artifact,
            fit_receipt: fitted.receipt().clone(),
            score: evaluated?,
        })
    })();
    record.elapsed_nanos = started.elapsed().as_nanos();
    record
}

fn encode_rows<D: SharedEncoderDriver>(
    owner: &mut SharedEncoderOwnerV1<D>,
    head: &CellHeadV1,
    rows: &[CellEdgeTrainingRowV1],
) -> Result<Vec<CellHeadFitSampleV1>, CellEdgeSelectionError> {
    rows.iter()
        .enumerate()
        .map(|(index, row)| {
            let features = owner
                .encode_for_cells(
                    &SharedEncoderRequestV1 {
                        request_id: StableId::new(format!("edge-row-{index}"))
                            .map_err(|_| CellEdgeSelectionError::Rows)?,
                        generation: head.generation(),
                        encoder_digest: head.encoder_digest(),
                        input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
                        input_features_q24: row.input_q24.clone(),
                    },
                    std::slice::from_ref(head.cell_id()),
                )
                .map_err(CellEdgeSelectionError::Encoder)?;
            Ok(CellHeadFitSampleV1 {
                row_id: row.row_id,
                source_digest: row.source_digest,
                features,
                targets_q24: row.targets_q24.clone(),
            })
        })
        .collect()
}
