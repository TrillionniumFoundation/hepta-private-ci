//! Canonical CellOwner lifecycle host; frozen v2 inference modules are reused.
#[path = "../v2/control.rs"]
mod control;
mod fixture;
#[path = "../v2/process_driver.rs"]
mod process_driver;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
pub use fixture::heap_peak_since;
pub use fixture::heap_window;
pub use fixture::resident_bytes;
pub use fixture::Q;
use fixture::*;
use serde_json::json;
use serde_json::Value;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::Mutex;

fn run() -> Result<(Value, i32), AnyError> {
    let path = std::env::args()
        .nth(1)
        .ok_or("configuration JSON path required")?;
    let raw = fs::read(path)?;
    if raw.len() > 64 * 1024 {
        return Err("configuration bound".into());
    }
    let cfg: Value = serde_json::from_slice(&raw)?;
    let scope_name = text(&cfg, "provider_scope")?;
    let scope = CellScopeV1 {
        agent_id: id("hcsn-local-qualification-host")?,
        cell_id: id("hcsn-budget-decision-cell")?,
        run_id: id(scope_name)?,
        principal_digest: d("hcsn-local-fixture-principal-no-external-authority"),
    };
    let encoder = Digest32::from_str(text(&cfg, "model_identity")?)?;
    let generation = Generation::new(num(&cfg, "generation")?)?;
    let definition = definition(
        encoder,
        generation,
        scope.cell_id.clone(),
        std::path::Path::new(text(&cfg, "provider_cwd")?),
    )?;
    let input_encoder = Encoder {
        scope: scope.clone(),
        encoder,
    };
    let root = PathBuf::from(text(&cfg, "state_dir")?);
    let mode = text(&cfg, "mode")?;
    let source_frontier = Digest32::from_str(text(&cfg, "source_frontier")?)?;
    let writer_epoch = num(&cfg, "writer_epoch")?;
    let objective = d("hcsn-budget-policy-integration-v2");
    let specs = vec![CellJournalPartitionV1 {
        scope: scope.clone(),
        definition: definition.clone(),
        source_frontier,
        writer_epoch,
    }];
    if mode == "inspect" || mode == "read-only-replay" {
        let witness = FileAnchorWitnessStore::open(
            File::open(root.join("witness.bin"))?,
            JournalScope {
                scope_digest: scope.digest(),
                objective_digest: objective,
            },
            generation,
            512,
        )?;
        let owner = CellOwnerJournalReadbackV1::open(
            File::open(root.join("owner.bin"))?,
            witness,
            specs,
            512,
        )?;
        let snapshot = owner.snapshot(&scope)?;
        let pending = owner.pending_inference(&scope)?;
        let mut result = json!({"schema":"hcsn.cell-owner-lifecycle.native.v3", "status":"read-only",
            "generation":generation.get(),"model_identity":encoder.to_string(),"physical_calls":0,
            "definition_digest":snapshot.definition_digest.to_string(),"bundle_digest":definition.bundle_digest.to_string(),
            "source_frontier":snapshot.source_frontier.to_string(),"writer_epoch":snapshot.writer_epoch,
            "owner_revision":snapshot.revision,"checkpoint_digest":snapshot.checkpoint.as_ref().map(|c|c.digest().to_string()),
            "pending":pending.as_ref().map(|p| json!({"operation_id":p.operation_id.as_str(),
                "generation":p.model_request.generation.get(),"encoder_digest":p.model_request.encoder_digest.to_string(),
                "semantic_request_digest":p.semantic_request_digest.to_string(),"host_queue_age_micros":p.host_queue_age_micros}))});
        if mode == "read-only-replay" {
            let receipt = owner
                .lookup(
                    &scope,
                    &id(text(&cfg, "operation_id")?)?,
                    Digest32::from_str(text(&cfg, "semantic_request_digest")?)?,
                )?
                .ok_or("committed operation absent")?;
            result["receipt"] = receipt_json(&receipt);
        }
        return Ok((result, 0));
    }
    fs::create_dir_all(root.join("executions"))?;
    let journal_file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join("owner.bin"))?;
    let witness_file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join("witness.bin"))?;
    let witness = FileAnchorWitnessStore::open(
        witness_file,
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: objective,
        },
        generation,
        512,
    )?;
    let mut owner = CellOwnerJournalV1::open(journal_file, witness, specs, 512)?;
    File::open(&root)?.sync_all()?;
    if mode == "initialize" {
        let snapshot = owner.snapshot(&scope)?;
        if snapshot.revision != 0
            || snapshot.checkpoint.is_some()
            || owner.pending_inference(&scope)?.is_some()
        {
            return Err("new owner is not pristine".into());
        }
        return Ok((
            json!({"status":"initialized","generation":generation.get(),"model_identity":encoder.to_string(),
            "definition_digest":snapshot.definition_digest.to_string(),"bundle_digest":definition.bundle_digest.to_string(),
            "source_frontier":snapshot.source_frontier.to_string(),"writer_epoch":snapshot.writer_epoch,
            "owner_revision":0,"checkpoint_digest":null,"physical_calls":0}),
            0,
        ));
    }
    if mode == "reset-probe" {
        owner.reset_at_frontier(&scope, d("v3-probe-frontier"), writer_epoch + 1)?;
        return Err("unexpected reset accepted".into());
    }
    let masks = cfg["allowed"]
        .as_array()
        .ok_or("candidate masks required")?;
    if masks.len() != 3 {
        return Err("three candidate masks required".into());
    }
    let input = CellStepInputV1 {
        operation_id: id(text(&cfg, "operation_id")?)?,
        scope: scope.clone(),
        source_frontier,
        objective_digest: objective,
        ndu_snapshot_digest: d("hcsn-local-qualification-ndu-v2"),
        monotonic_micros: num(&cfg, "monotonic_micros")?,
        deadline_micros: num(&cfg, "deadline_micros")?,
        observation: serde_json::to_vec(&cfg["input_q24"])?,
        candidates: definition
            .candidates
            .iter()
            .zip(masks)
            .map(|(c, m)| {
                Ok(CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: m.as_bool().ok_or("boolean mask required")?,
                })
            })
            .collect::<Result<Vec<_>, AnyError>>()?,
    };
    if mode == "recover" {
        let mut readback = control::Readback {
            runtime: definition.runtime.clone(),
            provider_scope: scope_name.to_owned(),
            record_dir: root.join("executions"),
            original_lookup: PathBuf::from(text(&cfg, "readback_observation")?),
            reads: 0,
            queue_evidence: None,
            diagnostic: None,
        };
        let pending = owner
            .pending_inference(&scope)?
            .ok_or("no pending admission")?;
        let recovered_queue = pending.host_queue_age_micros.is_none();
        if recovered_queue {
            let r = &pending.model_request;
            let request = codex_hepta_infer_core::NeuronFeatureRequestV1 {
                request_id: r.request_id.clone(),
                generation: r.generation,
                model_id: r.model_id.clone(),
                encoder_digest: r.encoder_digest,
                head_digest: r.head_digest,
                weights_digest: r.weights_digest,
                input_digest: r.input_digest,
                feature_vector_q24: r.feature_vector_q24.clone(),
                expected_output_width: r.expected_output_width,
            };
            let Some(age) = readback.recorded_queue(&request, pending.admitted_at_micros)? else {
                return Ok((
                    json!({"status":"pending","physical_calls":0,"readback_reads":readback.reads,
                    "retained_admission":true,"host_queue_age_micros":null}),
                    0,
                ));
            };
            if age > definition.max_queue_age_micros {
                return Err("recovered queue exceeds bound".into());
            }
            owner.record_host_queue_age(
                &scope,
                &pending.operation_id,
                codex_hepta_infer_core::neuron_feature_request_digest_v1(&request)?,
                age,
            )?;
        }
        let recovered = recover_cell_inference(
            &definition,
            &owner,
            &input_encoder,
            input,
            &mut readback,
            now(),
        );
        return match recovered {
            Ok(inferred) => {
                let proposal = decide_cell(inferred, now())?;
                let receipt = commit_cell_step(&mut owner, proposal, now())?;
                Ok((
                    json!({"schema":"hcsn.cell-owner-qualification.v2","status":"recovered-committed",
                    "physical_calls":0,"readback_reads":readback.reads,"receipt":receipt_json(&receipt),
                    "owner_revision":owner.snapshot(&scope)?.revision,"original_queue_cost_recovered":recovered_queue}),
                    0,
                ))
            }
            Err(CellExecutionError::InferencePending) => Ok((
                json!({"status":"pending","physical_calls":0,
                "readback_reads":readback.reads,"retained_admission":owner.pending_inference(&scope)?.is_some()}),
                0,
            )),
            Err(e) => Err(format!("readback {e:?}: {:?}", readback.diagnostic).into()),
        };
    }
    let entered = enter_cell_step(&definition, &owner, &input_encoder, input.clone(), now());
    if mode == "retry-pending" && matches!(&entered, Err(CellExecutionError::InferencePending)) {
        let pending = owner
            .pending_inference(&scope)?
            .ok_or("lost durable admission")?;
        return Ok((
            json!({"schema":"hcsn.cell-owner-qualification.v2","status":"pending-retry-refused",
            "physical_calls":0,"second_dispatch_refused":true,"host_queue_age_micros":pending.host_queue_age_micros,
            "owner_revision":owner.snapshot(&scope)?.revision,"rejected_at":"enter_cell_step"}),
            0,
        ));
    }
    match entered? {
        CellStepEntryV1::Replayed(receipt) => Ok((
            json!({"schema":"hcsn.cell-owner-qualification.v2",
            "status":"replayed","physical_calls":0,"receipt":receipt_json(&receipt),
            "owner_revision":owner.snapshot(&scope)?.revision}),
            0,
        )),
        CellStepEntryV1::Ready(prepared) => {
            let argv = cfg["provider_argv"]
                .as_array()
                .ok_or("provider argv")?
                .iter()
                .map(|v| v.as_str().map(str::to_owned).ok_or("argv strings"))
                .collect::<Result<Vec<_>, _>>()?;
            let queue_times = Arc::new(Mutex::new(Vec::new()));
            let mut control = control::Control {
                runtime: definition.runtime.clone(),
                cell: scope.cell_id.clone(),
                provider_scope: scope_name.to_owned(),
                argv,
                cwd: PathBuf::from(text(&cfg, "provider_cwd")?),
                expected_revision: num(&cfg, "expected_revision")?,
                record_dir: root.join("executions"),
                fail_after_record: mode == "fault-after-record",
                queue_times: queue_times.clone(),
                calls: 0,
                last_record: None,
                diagnostic: None,
            };
            let inferred = infer_cell_with_clock(*prepared, &mut owner, &mut control, || {
                let sampled = now();
                queue_times.lock().expect("clock samples").push(sampled);
                sampled
            });
            if mode == "retry-pending" {
                if inferred.is_ok() || control.calls != 0 {
                    return Err("pending operation redispatched".into());
                }
                let pending = owner
                    .pending_inference(&scope)?
                    .ok_or("lost durable admission")?;
                return Ok((
                    json!({"schema":"hcsn.cell-owner-qualification.v2","status":"pending-retry-refused",
                    "physical_calls":0,"second_dispatch_refused":true,"host_queue_age_micros":pending.host_queue_age_micros,
                    "owner_revision":owner.snapshot(&scope)?.revision}),
                    0,
                ));
            }
            let inferred =
                inferred.map_err(|e| format!("inference {e:?}: {:?}", control.diagnostic))?;
            let proposal = decide_cell(inferred, now())?;
            let receipt = commit_cell_step(&mut owner, proposal, now())?;
            Ok((
                json!({"schema":"hcsn.cell-owner-qualification.v2","status":"committed",
                "physical_calls":control.calls,"receipt":receipt_json(&receipt),"model_record":control.last_record,
                "owner_revision":owner.snapshot(&scope)?.revision,"provider_revision":control.expected_revision,
                "production_adoption":false,"product_calibration_qualified":false,
                "native_allocation_coverage_complete":false}),
                0,
            ))
        }
    }
}

fn main() {
    match run() {
        Ok((mut value, status)) => {
            let path = std::env::args().nth(1).expect("configuration");
            let cfg: Value = serde_json::from_slice(&fs::read(path).expect("configuration bytes"))
                .expect("configuration JSON");
            value["generation"] = cfg["generation"].clone();
            value["model_identity"] = cfg["model_identity"].clone();
            println!(
                "{}",
                serde_json::to_string_pretty(&value).expect("result JSON")
            );
            std::io::stdout().flush().expect("flush result");
            if status != 0 {
                std::process::exit(status);
            }
        }
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    }
}
