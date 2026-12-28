//! Bounded real CellOwnerJournal/control-port qualification for HCSN v2.
//! This executable is a local integration host, not product registration.
mod control;
mod process_driver;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::json;
use serde_json::Value;
use std::alloc::GlobalAlloc;
use std::alloc::Layout;
use std::alloc::System;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::Arc;
use std::sync::Mutex;

pub const Q: i64 = 1 << 24;
type AnyError = Box<dyn std::error::Error>;
struct TrackedAllocator;
static LIVE: AtomicU64 = AtomicU64::new(0);
static PEAK: AtomicU64 = AtomicU64::new(0);

unsafe impl GlobalAlloc for TrackedAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let pointer = unsafe { System.alloc(layout) };
        if !pointer.is_null() {
            let live =
                LIVE.fetch_add(layout.size() as u64, Ordering::SeqCst) + layout.size() as u64;
            PEAK.fetch_max(live, Ordering::SeqCst);
        }
        pointer
    }
    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        unsafe { System.dealloc(pointer, layout) };
        LIVE.fetch_sub(layout.size() as u64, Ordering::SeqCst);
    }
}

#[global_allocator]
static ALLOCATOR: TrackedAllocator = TrackedAllocator;

pub fn heap_window() -> u64 {
    let start = LIVE.load(Ordering::SeqCst);
    PEAK.store(start, Ordering::SeqCst);
    start
}

pub fn heap_peak_since(start: u64) -> u64 {
    PEAK.load(Ordering::SeqCst).saturating_sub(start)
}

pub fn resident_bytes() -> Result<u64, AnyError> {
    let status = fs::read_to_string("/proc/self/status")?;
    let rss = status
        .lines()
        .find(|l| l.starts_with("VmRSS:"))
        .ok_or("missing Linux RSS")?;
    let kib: u64 = rss.split_whitespace().nth(1).ok_or("RSS field")?.parse()?;
    Ok(kib.checked_mul(1024).ok_or("RSS overflow")?)
}

#[repr(C)]
struct Timespec {
    seconds: i64,
    nanos: i64,
}
unsafe extern "C" {
    fn clock_gettime(clock_id: i32, output: *mut Timespec) -> i32;
}

fn now() -> u64 {
    let mut ts = Timespec {
        seconds: 0,
        nanos: 0,
    };
    let status = unsafe { clock_gettime(1, &mut ts) };
    assert!(status == 0 && ts.seconds >= 0 && ts.nanos >= 0);
    (ts.seconds as u64) * 1_000_000 + (ts.nanos as u64) / 1000
}

fn id(s: &str) -> Result<StableId, AnyError> {
    Ok(StableId::new(s)?)
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn text<'a>(v: &'a Value, name: &str) -> Result<&'a str, AnyError> {
    v[name]
        .as_str()
        .ok_or_else(|| format!("missing {name}").into())
}
fn num(v: &Value, name: &str) -> Result<u64, AnyError> {
    v[name]
        .as_u64()
        .ok_or_else(|| format!("missing {name}").into())
}

struct Encoder {
    scope: CellScopeV1,
    encoder: Digest32,
}
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if r.scope != &self.scope || r.encoder_digest != self.encoder {
            return Err(CellExecutionError::ScopeMismatch);
        }
        let values: Vec<i64> =
            serde_json::from_slice(r.observation).map_err(|_| CellExecutionError::InvalidInput)?;
        if values.len() != 6 || values.iter().any(|v| !(0..=8 * Q).contains(v)) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: self.encoder,
            feature_vector_q24: values,
            consumed_bytes: r.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn definition(
    encoder: Digest32,
    generation: Generation,
    cell: StableId,
    provider_root: &std::path::Path,
) -> Result<CellDefinitionV1, AnyError> {
    let (_, head_digest) = control::head(cell.clone(), generation, encoder)?;
    let prefix = "tools/hcsn/direct_programmed_stem_20261227/";
    let runtime_paths = [
        "r2/provider.py",
        "r2/journal.py",
        "r2/budget_features.py",
        "r2/dynamics/core.py",
        "r2/knowledge/typed_knowledge.py",
        "r2/knowledge/pft_constraints.py",
        "r2/knowledge/catalog.py",
        "r2/knowledge/budget/budget_policies.py",
        "finite_control.py",
        "phase_primitives.py",
        "r2/cell_bridge/v2/measure_provider.py",
    ];
    let mut runtime_sources = Vec::new();
    runtime_sources.push(json!([
        "native-executable",
        Digest32::of_bytes(&fs::read(std::env::current_exe()?)?).to_string()
    ]));
    for relative in runtime_paths {
        let value = fs::read(provider_root.join(format!("{prefix}{relative}")))?;
        runtime_sources.push(json!([relative, Digest32::of_bytes(&value).to_string()]));
    }
    let runtime_digest = Digest32::of_bytes(&serde_json::to_vec(&runtime_sources)?);
    let device_digest = Digest32::of_bytes(&fs::read("/proc/sys/kernel/random/boot_id")?);
    let manifest = json!({"schema":"hcsn.cell-control.manifest.v2","encoder":encoder.to_string(),
        "head":head_digest.to_string(),"profile":"budget-stop-hold-emit","generation":generation.get(),
        "prediction":"explicit-zero-reference","calibration":"qualification-only-pessimistic-fixture"});
    let manifest_digest = Digest32::of_bytes(&serde_json::to_vec(&manifest)?);
    let native = SparseConfig {
        model_digest: head_digest,
        normalization_digest: d("hcsn-q24-identity-v2"),
        generation,
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: 0,
        eligibility_decay_q24: 0,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("hcsn-cell-owner-v2")?,
        generation,
        model_id: id("hcsn-budget-stem-v2")?,
        model_manifest_digest: manifest_digest,
        encoder_digest: encoder,
        head_digest,
        weights_digest: Digest32::of_bytes(&serde_json::to_vec(&json!([
            encoder.to_string(),
            head_digest.to_string()
        ]))?),
        tokenizer_digest: d("hcsn-numeric-six-coordinate-json-no-text-tokenizer-v2"),
        preprocessor_digest: d("hcsn-readonly-json-q24-v2"),
        quantization_digest: d("signed-q24-no-clipping-v2"),
        runtime_digest,
        device_digest,
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest()?,
        input_feature_dimension: 6,
        state_width: 5,
        modulator_dimension: 1,
        // This is an explicit integration fixture, with pessimistic 100% error
        // bounds; it is not a fitted or qualified product calibration artifact.
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("qualification-only-pessimistic-calibration-fixture-v2"),
            ood_artifact_digest: d("qualification-only-unrestricted-ood-fixture-v2"),
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 64,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 16 * Q,
            minimum_confidence_ppm: 0,
            maximum_ood_ppm: 1_000_000,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: u32::MAX,
            measured_ece_ppm: 1_000_000,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 30_000_000,
            p99_latency_micros: 30_000_000,
            transient_allocation_bytes: 512 * 1024 * 1024,
            checkpoint_bytes: 64 * 1024,
            write_amplification_ppm: 4_000_000,
        },
    };
    Ok(CellDefinitionV1 {
        cell_id: cell,
        bundle_digest: manifest_digest,
        state_schema_digest: d("hcsn-cell-owner-five-q24-v2"),
        runtime,
        native,
        candidates: ["stop", "hold", "emit"]
            .into_iter()
            .enumerate()
            .map(|(i, name)| {
                Ok(CellCandidateV1 {
                    candidate_id: id(name)?,
                    activation_index: i,
                    kind: if i == 0 {
                        CellCandidateKindV1::Abstain
                    } else {
                        CellCandidateKindV1::Action
                    },
                })
            })
            .collect::<Result<Vec<_>, AnyError>>()?,
        max_input_bytes: 4096,
        max_queue_age_micros: 30_000_000,
        max_resident_bytes: 1024 * 1024 * 1024,
    })
}

fn receipt_json(r: &CellDecisionReceiptV1) -> Value {
    json!({"operation_id":r.operation_id.as_str(),"operation_digest":r.operation_digest.to_string(),
        "semantic_request_digest":r.semantic_request_digest.to_string(),
        "selected_candidate":r.selected_candidate.as_str(),"checkpoint_before":r.checkpoint_before.to_string(),
        "checkpoint_after":r.checkpoint_after.to_string(),"model_output_digest":r.model_output_digest.to_string(),
        "drive_q24":r.representation.drive_q24,"prediction_q24":r.representation.prediction_q24,
        "policy":r.policy.iter().map(|p| json!({"candidate":p.candidate_id.as_str(),"allowed":p.allowed,
            "probability_ppm":p.probability_ppm})).collect::<Vec<_>>(),
        "confidence_ppm":r.confidence_ppm,"ood_ppm":r.ood_ppm,"deadline_exceeded":r.deadline_exceeded,
        "authority_granted":r.authority.grants_any(),
        "cost":{"model_latency_micros":r.cost.model_latency_micros,"queue_age_micros":r.cost.queue_age_micros,
            "resident_bytes":r.cost.resident_bytes,"transient_allocation_bytes":r.cost.transient_allocation_bytes,
            "checkpoint_bytes":r.cost.checkpoint_bytes,"consumed_input_bytes":r.cost.consumed_input_bytes,
            "truncated_input_bytes":r.cost.truncated_input_bytes}})
}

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
    let objective = d("hcsn-budget-policy-integration-v2");
    let witness = FileAnchorWitnessStore::open(
        witness_file,
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: objective,
        },
        generation,
        512,
    )?;
    let mut owner = CellOwnerJournalV1::open(
        journal_file,
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope.clone(),
            definition: definition.clone(),
            source_frontier: d("hcsn-qualification-source-frontier-v2"),
            writer_epoch: 1,
        }],
        512,
    )?;
    File::open(&root)?.sync_all()?;
    let masks = cfg["allowed"]
        .as_array()
        .ok_or("candidate masks required")?;
    if masks.len() != 3 {
        return Err("three candidate masks required".into());
    }
    let input = CellStepInputV1 {
        operation_id: id(text(&cfg, "operation_id")?)?,
        scope: scope.clone(),
        source_frontier: d("hcsn-qualification-source-frontier-v2"),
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
    let mode = text(&cfg, "mode")?;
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
        Ok((value, status)) => {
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
