//! Real composed model bytes/control/CURRENT/journal execution. Signing custody,
//! training and evaluation are explicit fixtures, not production qualification.

use std::fs;
use std::fs::File;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::CellQ24GenerationWorkerV1;
use crate::CellQ24ModelFilesV1;
use crate::LoadedCellQ24ModelV1;

#[path = "cell_composed_q24_test_data.rs"]
mod data;
use data::config;
use data::dataset_cut_data;
use data::observed as learning_test_receipt;

const Q: i64 = 1 << 24;

fn d(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn matrix(rows: u16, cols: u16, values: &[i64]) -> Vec<u8> {
    let mut bytes = b"HQ24M001".to_vec();
    bytes.extend_from_slice(&rows.to_le_bytes());
    bytes.extend_from_slice(&cols.to_le_bytes());
    for value in values {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

fn adapter(down: &[i64], up: &[i64]) -> Vec<u8> {
    let down = matrix(/*rows*/ 1, /*cols*/ 2, down);
    let mut bytes = b"HQ24A001".to_vec();
    bytes.extend_from_slice(&(down.len() as u16).to_le_bytes());
    bytes.extend_from_slice(&[0, 0]);
    bytes.extend(down);
    bytes.extend(matrix(/*rows*/ 2, /*cols*/ 1, up));
    bytes
}

fn load(root: &Path, factor: i64) -> anyhow::Result<LoadedCellQ24ModelV1> {
    let file = |name, bytes| -> anyhow::Result<File> {
        let path = root.join(name);
        fs::write(&path, bytes)?;
        Ok(File::open(path)?)
    };
    Ok(LoadedCellQ24ModelV1::open_files(CellQ24ModelFilesV1 {
        base: file("base", matrix(/*rows*/ 2, /*cols*/ 2, &[Q, 0, 0, 2 * Q]))?,
        encoder: file("encoder", matrix(/*rows*/ 2, /*cols*/ 2, &[Q, 0, 0, Q]))?,
        heads: file(
            "heads",
            matrix(
                /*rows*/ 4,
                /*cols*/ 2,
                &[Q, 0, 0, Q, -Q, 0, 0, -Q],
            ),
        )?,
        organ_adapter: Some(file("organ", adapter(&[Q, 0], &[Q, 0]))?),
        cell_adapter: Some(file("cell", adapter(&[0, Q], &[0, factor * Q]))?),
    })?)
}

fn bundle(
    model: &LoadedCellQ24ModelV1,
    prior: Option<&CellCompatibilityBundleV1>,
) -> anyhow::Result<CellCompatibilityBundleV1> {
    Ok(CellCompatibilityBundleV1 {
        artifact_id: StableId::new(if prior.is_some() {
            "q24-candidate"
        } else {
            "q24-baseline"
        })?,
        generation: prior.map_or_else(
            || Generation::new(/*value*/ 1),
            |bundle| bundle.generation.next(),
        )?,
        components: model.components().clone(),
        rollback_predecessor: prior.map(CellCompatibilityBundleV1::digest).transpose()?,
        training_lineage: prior
            .map(|bundle| {
                Ok::<_, anyhow::Error>(CellTrainingLineageV1 {
                    source_bundle: bundle.digest()?,
                    dataset: d("dataset"),
                    update_rule: d("update"),
                    evaluation_profile: d("evaluation"),
                })
            })
            .transpose()?,
    })
}

fn configured(
    model: &LoadedCellQ24ModelV1,
    bundle: &CellCompatibilityBundleV1,
) -> anyhow::Result<CellGenerationConfigV2> {
    let mut config = config()?;
    let m = &mut config.manifest;
    m.profile = CellQ24GenerationWorkerV1::PROFILE.into();
    m.bundle_digest = bundle.digest()?.into_array();
    m.encoder = Some(bundle.components.encoder.into_array());
    m.head = Some(bundle.components.heads.into_array());
    m.input_schema = CellQ24GenerationWorkerV1::input_schema_digest();
    m.state_schema = bundle.components.state_schema.into_array();
    m.output_schema = bundle.components.output_schema.into_array();
    m.learning = CellLearningBindingV2::Frozen {
        weights: model.effective_weights_digest().into_array(),
    };
    m.max_input_bytes = (10 + 8 * model.input_width()) as u32;
    m.max_state_bytes = 1;
    m.max_delta_bytes = (10 + 16 * model.output_width()) as u32;
    m.max_prefix_bytes = m.max_delta_bytes;
    config.initial.manifest_digest = m.digest()?;
    config.initial.state.clear();
    Ok(config)
}

fn input() -> Vec<u8> {
    let mut bytes = b"HQ24I001".to_vec();
    bytes.extend_from_slice(&2_u16.to_le_bytes());
    bytes.extend_from_slice(&(Q / 2).to_le_bytes());
    bytes.extend_from_slice(&(Q / 2).to_le_bytes());
    bytes
}

fn output(second: i64) -> Vec<u8> {
    let mut bytes = b"HQ24O001".to_vec();
    bytes.extend_from_slice(&2_u16.to_le_bytes());
    for value in [Q, second, -Q, -second] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

#[test]
fn q24_loaded_bytes_survive_path_replacement_and_changed_bytes_need_new_bundle()
-> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let model = load(root.path(), /*factor*/ 1)?;
    let baseline = bundle(&model, /*prior*/ None)?;
    let config = configured(&model, &baseline)?;
    let worker = model.into_worker(&baseline, config.manifest.clone(), Arc::new(|| 11))?;
    let changed = load(root.path(), /*factor*/ 2)?;
    assert!(
        changed
            .into_worker(&baseline, config.manifest.clone(), Arc::new(|| 11))
            .is_err()
    );
    let request = CellGenerationRequestV2 {
        operation_id: "loaded-original".into(),
        task_digest: config.task_digest,
        source_frontier: config.source_frontier,
        predecessor: config.initial,
        input: input(),
        admitted_at_micros: 10,
        deadline_micros: 100,
    };
    let result = worker.execute(&config.manifest, &request, &AtomicBool::new(/*v*/ false))?;
    assert_eq!(
        (
            result.disposition,
            result.output_delta,
            result.successor_state
        ),
        (
            CellGenerationDispositionV2::Stopped,
            output(3 * Q / 2),
            Vec::new()
        )
    );
    Ok(())
}

#[test]
fn q24_rejects_unmapped_bundle_semantics_and_mismatched_effective_weights() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let model = load(root.path(), /*factor*/ 1)?;
    let baseline = bundle(&model, /*prior*/ None)?;
    let config = configured(&model, &baseline)?;
    for mutate in [
        (|c: &mut CellBundleComponentsV1| c.numeric_profile = d("other"))
            as fn(&mut CellBundleComponentsV1),
        |c| c.composition = d("other"),
        |c| c.state_semantics = d("preserve"),
        |c| c.cell_adapter = None,
        |c| c.encoder = d("other"),
        |c| c.heads = d("other"),
        |c| c.base = d("other"),
    ] {
        let mut changed = baseline.clone();
        mutate(&mut changed.components);
        let mut manifest = config.manifest.clone();
        manifest.bundle_digest = changed.digest()?.into_array();
        assert!(super::validate_manifest(&changed, &manifest).is_err());
    }
    let mut manifest = config.manifest;
    manifest.learning = CellLearningBindingV2::Frozen { weights: [99; 32] };
    assert!(
        model
            .into_worker(&baseline, manifest, Arc::new(|| 11))
            .is_err()
    );
    Ok(())
}

#[test]
fn q24_rejects_trailing_bytes_oversize_shapes_and_out_of_domain_values() -> anyhow::Result<()> {
    let mut trailing = matrix(/*rows*/ 2, /*cols*/ 2, &[Q, 0, 0, Q]);
    trailing.push(/*value*/ 0);
    for bytes in [
        trailing,
        matrix(/*rows*/ 65, /*cols*/ 1, &[0]),
        matrix(/*rows*/ 2, /*cols*/ 2, &[i64::MAX, 0, 0, Q]),
    ] {
        let root = tempfile::tempdir()?;
        drop(load(root.path(), /*factor*/ 1)?);
        fs::write(root.path().join("base"), bytes)?;
        let file = |name| File::open(root.path().join(name));
        assert!(
            LoadedCellQ24ModelV1::open_files(CellQ24ModelFilesV1 {
                base: file("base")?,
                encoder: file("encoder")?,
                heads: file("heads")?,
                organ_adapter: Some(file("organ")?),
                cell_adapter: Some(file("cell")?),
            })
            .is_err()
        );
    }
    let root = tempfile::tempdir()?;
    let model = load(root.path(), /*factor*/ 1)?;
    let bundle = bundle(&model, /*prior*/ None)?;
    let config = configured(&model, &bundle)?;
    let worker = model.into_worker(&bundle, config.manifest.clone(), Arc::new(|| 11))?;
    let mut request = CellGenerationRequestV2 {
        operation_id: "malformed-input".into(),
        task_digest: config.task_digest,
        source_frontier: config.source_frontier,
        predecessor: config.initial,
        input: input(),
        admitted_at_micros: 10,
        deadline_micros: 100,
    };
    request.input.push(/*value*/ 0);
    let result = worker.execute(&config.manifest, &request, &AtomicBool::new(/*v*/ false))?;
    assert_eq!(
        (result.disposition, result.output_delta),
        (CellGenerationDispositionV2::Rejected, Vec::new())
    );
    request.input = input();
    request.operation_id = "after-terminal-rejection".into();
    request.predecessor.revision = 1;
    assert_eq!(
        worker
            .execute(&config.manifest, &request, &AtomicBool::new(/*v*/ false))?
            .output_delta,
        output(3 * Q / 2)
    );
    Ok(())
}

#[test]
fn q24_cancel_and_expired_completion_commit_no_output_and_keep_measured_cost() -> anyhow::Result<()>
{
    for cancelled in [false, true] {
        let root = tempfile::tempdir()?;
        let model = load(root.path(), /*factor*/ 1)?;
        let bundle = bundle(&model, /*prior*/ None)?;
        let config = configured(&model, &bundle)?;
        let clock = Arc::new(AtomicU64::new(/*v*/ 11));
        let source = Arc::clone(&clock);
        let worker = model.into_worker(
            &bundle,
            config.manifest.clone(),
            Arc::new(move || source.fetch_add(/*val*/ 100, Ordering::SeqCst)),
        )?;
        let request = CellGenerationRequestV2 {
            operation_id: "terminal-cut".into(),
            task_digest: config.task_digest,
            source_frontier: config.source_frontier,
            predecessor: config.initial,
            input: input(),
            admitted_at_micros: 10,
            deadline_micros: 100,
        };
        let result = worker.execute(&config.manifest, &request, &AtomicBool::new(cancelled))?;
        let expected = if cancelled {
            CellGenerationDispositionV2::Cancelled
        } else {
            CellGenerationDispositionV2::DeadlineExceeded
        };
        assert_eq!(
            (
                result.disposition,
                result.output_delta,
                result.successor_state
            ),
            (expected, Vec::new(), Vec::new())
        );
        assert!(
            serde_json::to_value(&result.cost)?["entries"][0]["metrics"]["wall_micros"].is_number()
        );
    }
    Ok(())
}

#[path = "cell_composed_q24_candidate_tests.rs"]
mod private_head;

#[path = "cell_composed_q24_training_plan_tests.rs"]
mod training_plan;

#[path = "cell_composed_q24_training_tests.rs"]
mod training;

#[cfg(target_os = "linux")]
#[path = "cell_composed_q24_benchmark_tests.rs"]
mod original_b_benchmark;
