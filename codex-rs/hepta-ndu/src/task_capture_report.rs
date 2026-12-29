//! Bounded retained output. Native results are observed; no new forward runs here.

use super::OutputPin;
use super::Run;
use super::TaskCaptureRunErrorV1;
use super::TaskCaptureRunReceiptV1;
use super::TaskCaptureRunRequestV1;
use super::io;
use crate::EpisodeRiccatiGraphV1;
use crate::TaskLossTrainingProgressV1;
use codex_hepta_neuron::TaskFeatureCaptureV1;
use codex_hepta_neuron::TaskHeadLossProgressV1;
use codex_hepta_types::Digest32;
use std::fmt::Write;

pub(super) fn quote(text: &str) -> String {
    let mut result = String::from("\"");
    for value in text.chars() {
        match value {
            '"' => result.push_str("\\\""),
            '\\' => result.push_str("\\\\"),
            '\n' => result.push_str("\\n"),
            '\r' => result.push_str("\\r"),
            '\t' => result.push_str("\\t"),
            value if value < ' ' => {
                let _ = write!(result, "\\u{:04x}", value as u32);
            }
            value => result.push(value),
        }
    }
    result.push('"');
    result
}
fn digest(value: Option<Digest32>) -> String {
    value.map_or_else(|| "null".into(), |value| quote(&value.to_string()))
}
fn error<T: std::fmt::Debug>(value: Option<T>) -> String {
    value.map_or_else(|| "null".into(), |value| quote(&format!("{value:?}")))
}
fn array(values: impl IntoIterator<Item = String>) -> String {
    format!("[{}]", values.into_iter().collect::<Vec<_>>().join(","))
}
fn interval(lower: f64, upper: f64) -> String {
    format!(
        "[\"{:016x}\",\"{:016x}\"]",
        lower.to_bits(),
        upper.to_bits()
    )
}

pub(super) fn input_summary(capture: &TaskFeatureCaptureV1) -> String {
    let identity = capture.feature_identity();
    let rows = array(capture.rows().iter().map(|row| {
        format!(
            "{{\"sample_id\":{},\"source_digest\":{},\"image_group_sha256\":{},\
\"source_record_index\":{},\"image_class\":{},\"prompt_index\":{},\"target_class\":{}}}",
            quote(row.sample_id()),
            digest(Some(row.source_digest())),
            digest(Some(row.image_group())),
            row.source_record_index(),
            row.image_class(),
            row.prompt_index(),
            row.target_class(),
        )
    }));
    format!(
        "{{\"split\":{},\"whole_json_sha256\":{},\"feature_archive_digest\":{},\
\"producer_recipe_sha256\":{},\"source_batch_sha256\":{},\"source_archive_sha256\":{},\
\"feature_identity\":{{\"encoder_sha256\":{},\"checkpoint_revision\":{},\
\"preprocess_sha256\":{},\"generation\":{},\"scope_id\":{},\"purpose\":{},\"revocation_epoch\":{}}},\
\"rows\":{rows}}}",
        quote(&format!("{:?}", capture.split())),
        digest(Some(capture.json_digest())),
        digest(Some(capture.archive_digest())),
        digest(Some(capture.recipe_digest())),
        digest(Some(capture.batch_digest())),
        digest(Some(capture.source_archive_digest())),
        quote(&identity.encoder_sha256),
        quote(&identity.checkpoint_revision),
        quote(&identity.preprocess_sha256),
        identity.generation,
        quote(&identity.scope_id),
        quote(&identity.purpose),
        identity.revocation_epoch,
    )
}

fn losses(values: &[TaskHeadLossProgressV1]) -> String {
    array(values.iter().map(|value| {
        let prediction = value.native_prediction().map_or_else(
            || "null".into(),
            |native| {
                format!(
                    "{{\"task_logits_f32_bits\":{},\"task_probabilities_f64_hex\":{},\
\"predicted_class\":{},\"accepted\":{},\"gate_f32_bits\":{},\"mode\":{},\"authority\":{}}}",
                    array(native.task_logits.iter().map(|x| x.to_bits().to_string())),
                    array(
                        native
                            .task_probabilities
                            .iter()
                            .map(|x| quote(&format!("{:016x}", x.to_bits())))
                    ),
                    native.predicted_class,
                    native.accepted,
                    native.gate.to_bits(),
                    quote(native.mode),
                    quote(native.authority),
                )
            },
        );
        format!(
            "{{\"completed\":{},\"first_error\":{},\"target_class\":{},\"gross_q32\":{},\
\"evidence_digest\":{},\"feature_words_digest\":{},\"loss_f64_hex\":{},\"native\":{prediction}}}",
            value.completed(),
            error(value.first_error()),
            value
                .target_class()
                .map_or_else(|| "null".into(), |x| x.to_string()),
            value
                .gross_q32()
                .map_or_else(|| "null".into(), |x| x.to_string()),
            digest(value.evidence_digest()),
            digest(value.feature_words_digest()),
            value
                .loss()
                .map_or_else(|| "null".into(), |x| interval(x.lower, x.upper)),
        )
    }))
}
fn graph(value: Option<&EpisodeRiccatiGraphV1>) -> String {
    value.map_or_else(
        || "null".into(),
        |value| {
            let root = value.solution().map_or_else(
                || "null".into(),
                |solution| {
                    format!(
                        "[{},{}]",
                        solution.root.value.lower.raw(),
                        solution.root.value.upper.raw()
                    )
                },
            );
            let rows =
                array(value.progress().rows().iter().map(|row| {
                    let prediction = &row.receipt.prediction;
                    let sources = array(prediction.atoms.iter().map(|atom| format!(
                "{{\"next_state_id\":{},\"outcome_q32\":{},\"count\":{},\"sources\":{}}}",
                quote(atom.next_state_id.as_str()), atom.outcome.raw(), atom.count,
                array(atom.sources.iter().map(|source| format!(
                    "{{\"sample_id\":{},\"evidence_digest\":{}}}",
                    quote(source.sample_id.as_str()), digest(Some(source.evidence_digest)),
                ))),
            )));
                    format!(
                        "{{\"node_index\":{},\"action_index\":{},\"model_digest\":{},\
\"estimate_digest\":{},\"sample_count\":{},\"synthetic\":{},\"atoms\":{sources}}}",
                        row.node_index,
                        row.action_index,
                        digest(Some(prediction.model_digest)),
                        digest(Some(prediction.estimate_digest)),
                        prediction.sample_count,
                        prediction.synthetic,
                    )
                }));
            format!(
                "{{\"completed\":{},\"first_error\":{},\"graph_digest\":{},\"root_q32\":{root},\
\"local_work_units\":{},\"rows\":{rows}}}",
                value.progress().completed(),
                error(value.progress().first_error()),
                digest(value.progress().graph_digest()),
                value.local_spent_units(),
            )
        },
    )
}
fn owner(value: &TaskLossTrainingProgressV1) -> String {
    let credit = value.credit();
    let credit_nodes = array(credit.nodes().iter().map(|node| {
        format!(
            "{{\"node_index\":{},\"terminal\":{},\"evidence_digest\":{},\
\"value_q32\":[{},{}],\"cotangent_q32\":[{},{}]}}",
            node.node_index,
            node.terminal,
            digest(Some(node.evidence_digest)),
            node.value.lower.raw(),
            node.value.upper.raw(),
            node.cotangent.lower_raw,
            node.cotangent.upper_raw,
        )
    }));
    let credit_rows = array(credit.rows().iter().map(|row| {
        format!(
            "{{\"node_index\":{},\"action_index\":{},\"exponent_numerator_q38\":{},\
\"mean_value_q32\":[{},{}],\"mean_cotangent_q32\":[{},{}],\"log_exponent_cotangent_q32\":[{},{}]}}",
            row.node_index,
            row.action_index,
            row.exponent_numerator_q38,
            row.mean_value.lower.raw(),
            row.mean_value.upper.raw(),
            row.mean.lower_raw,
            row.mean.upper_raw,
            row.log_exponent.lower_raw,
            row.log_exponent.upper_raw,
        )
    }));
    let pullbacks = array(value.pullbacks().iter().map(|row| {
        let numeric = row.numeric_progress();
        format!(
            "{{\"completed\":{},\"first_error\":{},\"graph_digest\":{},\"charged_work_units\":{},\
\"numeric_completed\":{},\"numeric_first_error\":{},\"seed_digest\":{},\"parameter_count\":{}}}",
            row.completed(),
            error(row.first_error()),
            digest(row.graph_digest()),
            row.charged_work_units(),
            numeric.completed(),
            error(numeric.first_error()),
            digest(numeric.binding().map(|binding| binding.seed_digest)),
            numeric.parameter_cotangents().len(),
        )
    }));
    let comparison = value.comparison().map_or_else(|| "null".into(), |x| format!(
        "{{\"baseline_q32\":[{},{}],\"candidate_q32\":[{},{}],\"row_count\":{},\
\"baseline_class_errors\":{},\"candidate_class_errors\":{},\"baseline_accepted\":{},\"candidate_accepted\":{}}}",
        x.baseline.lower.raw(), x.baseline.upper.raw(), x.candidate.lower.raw(), x.candidate.upper.raw(),
        x.row_count, x.baseline_class_errors, x.candidate_class_errors, x.baseline_accepted, x.candidate_accepted,
    ));
    let contract = value.contract().map_or_else(
        || "null".into(),
        |x| {
            format!(
                "{{\"base_manifest_digest\":{},\"objective_digest\":{},\
\"training_binding_digest\":{},\"heldout_binding_digest\":{}}}",
                digest(Some(x.base_manifest_digest)),
                digest(Some(x.objective_digest)),
                digest(Some(x.training_binding_digest)),
                digest(Some(x.heldout_binding_digest)),
            )
        },
    );
    let candidate = value.update().candidate().map_or_else(
        || "null".into(),
        |x| {
            format!(
                "{{\"manifest_digest\":{},\"weights_digest\":{},\"base_manifest_digest\":{},\
\"mask_digest\":{},\"changed_words\":{},\"squared_l2_delta_f64_hex\":{}}}",
                digest(Some(x.manifest_digest())),
                digest(Some(x.weights_digest())),
                digest(Some(x.base_manifest_digest())),
                digest(Some(x.mask_digest())),
                array(x.changed_words().iter().map(u32::to_string)),
                interval(x.squared_l2_delta().lower, x.squared_l2_delta().upper),
            )
        },
    );
    format!(
        "{{\"completed\":{},\"first_error\":{},\"contract\":{contract},\"local_work_units\":{},\
\"training_losses\":{},\"training_graph\":{},\
\"credit\":{{\"completed\":{},\"first_error\":{},\"graph_digest\":{},\"charged_work_units\":{},\
\"nodes\":{credit_nodes},\"rows\":{credit_rows}}},\"pullbacks\":{pullbacks},\
\"update_completed\":{},\"update_first_error\":{},\"gradient_parameters\":{},\"candidate\":{candidate},\
\"baseline_validation_losses\":{},\"candidate_validation_losses\":{},\
\"baseline_validation_graph\":{},\"candidate_validation_graph\":{},\
\"comparison\":{comparison},\"decision\":{}}}",
        value.completed(),
        error(value.first_error()),
        value.local_work_units(),
        losses(value.training_losses()),
        graph(value.training_graph()),
        credit.completed(),
        error(credit.first_error()),
        digest(credit.graph_digest()),
        credit.charged_work_units(),
        value.update().completed(),
        error(value.update().first_error()),
        value.update().gradient().len(),
        losses(value.baseline_heldout_losses()),
        losses(value.candidate_heldout_losses()),
        graph(value.baseline_heldout_graph()),
        graph(value.candidate_heldout_graph()),
        error(value.decision()),
    )
}
fn output_pin(value: &OutputPin) -> String {
    format!(
        "{{\"name\":{},\"bytes\":{},\"sha256\":{},\"written\":{},\"completed\":{}}}",
        quote(value.name),
        value.bytes,
        digest(Some(value.digest)),
        value.written,
        value.completed
    )
}
fn report(run: &Run, request: &TaskCaptureRunRequestV1) -> String {
    let account = run.account.snapshot();
    let quote = run.quote.as_ref().map_or_else(
        || "null".into(),
        |q| {
            format!(
                "{{\"sizeof\":{{{}}},\"validation_units\":{},\"prediction_units\":{},\
\"graph_clone_units\":{},\"native_bridge_upper\":{},\"whole_upper\":{}}}",
                q.sizes
                    .iter()
                    .map(|(name, size)| format!("{}:{size}", self::quote(name)))
                    .collect::<Vec<_>>()
                    .join(","),
                q.validation_units,
                q.prediction_units,
                q.graph_clone_units,
                q.native_bridge_upper,
                q.whole_upper,
            )
        },
    );
    format!(
        "{{\"schema\":\"hepta.native-task-loss.capture-report.v1\",\"completed\":{},\
\"first_error\":{},\"stage\":{},\"input_pins\":[{},{}],\"mode\":\"SHADOW_ONLY\",\"authority\":\"DENY_ALL\",\
\"objective\":\"fixed empirical quarter-Brier terminal assessment through one Riccati tick\",\
\"not_claimed\":[\"physical joint law\",\"iid final test\",\"encoder backward\",\"deployment grant\"],\
\"fixed_profile\":{{\"width\":2049,\"state_width\":1,\"rank\":1,\"classes\":2,\
\"learning_rate\":\"1/32\",\"maximum_coordinate_delta\":\"1/32\",\
\"maximum_squared_l2_delta\":\"1/16\",\"trainable\":\"TaskOutput\",\
\"graph_nodes\":9,\"graph_rows\":1,\"graph_samples\":8,\"P_q32\":[0,0],\
\"duration\":1,\"nominal_fee_q32\":0,\"account_maximum\":200000000,\"deadline_ms\":10000,\
\"per_file_cap\":512000,\"output_total_cap\":512000}},\
\"work_quote\":{quote},\"work\":{{\"spent_units\":{},\"preparation_counter_units\":{},\
\"issued_counters\":{},\"first_failure\":{},\"first_rejected_units\":{}}},\
\"input_bytes_read\":{},\"output_bytes_written_before_report\":{},\
\"inputs\":{},\"native\":{},\"artifact_attempts\":{}}}\n",
        run.completed,
        error(run.first_error.as_ref()),
        self::quote(run.stage),
        digest(Some(request.training_sha256)),
        digest(Some(request.validation_sha256)),
        account.spent_units,
        run.counter.spent(),
        account.issued_counters,
        error(account.first_failure),
        account
            .first_rejected_units
            .map_or_else(|| "null".into(), |x| x.to_string()),
        run.input_bytes_read,
        run.output_bytes_written,
        array(run.input_summaries.iter().cloned()),
        run.owner
            .as_ref()
            .map_or_else(|| "null".into(), |x| owner(x.progress())),
        array(run.outputs.iter().map(output_pin)),
    )
}
fn artifacts(run: &Run) -> Vec<(&'static str, Vec<u8>)> {
    let mut values = Vec::new();
    if let Some(initial) = &run.initial {
        values.push((
            "initial-descriptor.json",
            initial.descriptor_bytes().to_vec(),
        ));
        values.push(("initial-manifest.json", initial.manifest_bytes().to_vec()));
        values.push(("initial-weights.f32le", initial.weights_le().to_vec()));
    }
    if let Some(owner) = &run.owner {
        let update = owner.progress().update();
        let mut gradient = Vec::with_capacity(update.gradient().len() * 16);
        for value in update.gradient() {
            gradient.extend_from_slice(&value.lower.to_bits().to_le_bytes());
            gradient.extend_from_slice(&value.upper.to_bits().to_le_bytes());
        }
        if !gradient.is_empty() {
            values.push(("aggregate-gradient.interval-f64le", gradient));
        }
        if let Some(candidate) = update.candidate() {
            values.push((
                "candidate-manifest.json",
                candidate.manifest_bytes().to_vec(),
            ));
            values.push(("candidate-weights.f32le", candidate.weights_le().to_vec()));
        }
    }
    values
}

pub(super) fn finish(mut run: Run, request: &TaskCaptureRunRequestV1) -> TaskCaptureRunReceiptV1 {
    let mut report_sha256 = None;
    let mut report_bytes = 0;
    if run.output_ready && run.output_reserved {
        for (name, bytes) in artifacts(&run) {
            if let Err(error) = io::write_output(&mut run, request, name, &bytes) {
                run.fail(error);
                break;
            }
        }
        let content = report(&run, request);
        if content.len() > super::MAX_REPORT_BYTES {
            run.fail(TaskCaptureRunErrorV1::Bounds);
        } else {
            match io::write_output(&mut run, request, "report.json", content.as_bytes()) {
                Ok(digest) => {
                    report_sha256 = Some(digest);
                    report_bytes = content.len();
                }
                Err(error) => run.fail(error),
            }
        }
    }
    TaskCaptureRunReceiptV1 {
        completed: run.completed,
        first_error: run.first_error,
        account: Some(run.account.snapshot()),
        report_sha256,
        report_bytes,
        output_files: run.outputs.iter().filter(|x| x.completed).count(),
        input_bytes_read: run.input_bytes_read,
        output_bytes_written: run.output_bytes_written,
    }
}
