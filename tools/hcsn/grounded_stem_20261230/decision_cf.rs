//! Research-only Control/Decision adapter. No effect, release or metric admission.
use codex_hepta_infer_core::*;
use codex_hepta_neuron::*;
use codex_hepta_types::*;
use serde::{Deserialize, de::DeserializeOwned};
use serde_json::{Value, json};
use std::{
    fs::OpenOptions,
    io::{self, Write},
    time::Instant,
};

type Kernel = CellRoleKernelV1<SparseConfig>;
type Definition = CellDefinitionV1<Kernel>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, Kernel>;
const WIDTH: usize = 10;
const LEN: usize = 512;
const N: usize = 50;
const Q: i64 = 1 << 24;
const DENY: AuthorityPosture = AuthorityPosture::DENY_ALL;

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn d(b: impl AsRef<[u8]>) -> Digest32 {
    Digest32::of_bytes(b.as_ref())
}
fn read<T: DeserializeOwned>() -> T {
    let mut s = String::new();
    io::stdin().read_line(&mut s).unwrap();
    serde_json::from_str(&s).unwrap()
}
fn send(v: Value) {
    println!("{v}");
    io::stdout().flush().unwrap()
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Spec {
    model: String,
    runtime: String,
    weights: String,
    head: String,
    host: String,
    baseline: String,
    observations: String,
    calibration: String,
    rejection: String,
    ece: u32,
    far: u32,
}
fn bind(spec: &Spec, scope: &CellScopeV1) -> Definition {
    let generation = Generation::new(1).unwrap();
    let role = CellRoleV1::Decision;
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        d("one visible control click or abstain, original terminal raw reward"),
        spec.baseline.parse().unwrap(),
        d("diagnostic only, no acceptance policy"),
        spec.observations.parse().unwrap(),
    );
    use CellRoleMetricKindV1::*;
    assert_eq!(
        profile.required_metrics,
        [
            DecisionRegret,
            DecisionPropensity,
            DecisionCoverage,
            DecisionAbstention,
            DecisionTaskSuccess
        ]
    );
    // Sparse scores must exceed the threshold. The frozen integer gate is >= 100.
    let native = SparseConfig {
        generation,
        width: WIDTH,
        top_k: 1,
        model_digest: spec.head.parse().unwrap(),
        normalization_digest: d("signed score / 2048"),
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 99 * (Q / 2048),
        threshold_max_q24: 99 * (Q / 2048),
        eligibility_decay_q24: 0,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("diagnostic-only"),
        generation,
        model_id: id("frozen-hia-action-v9"),
        model_manifest_digest: spec.model.parse().unwrap(),
        encoder_digest: d(
            "512 groups of three UTF-8 bytes per unsigned Q24 big-endian word, zero pad",
        ),
        head_digest: native.model_digest,
        weights_digest: spec.weights.parse().unwrap(),
        tokenizer_digest: d("UTF-8 bytes"),
        preprocessor_digest: spec.head.parse().unwrap(),
        quantization_digest: d("integer weights, Q24 score/2048"),
        runtime_digest: spec.runtime.parse().unwrap(),
        device_digest: spec.host.parse().unwrap(),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: LEN,
        state_width: WIDTH,
        modulator_dimension: 1,
        // These are previous 100-case diagnostic measurements. Full ppm domain only for the isolated observer.
        calibration: NeuronCalibrationProfileV1 {
            generation,
            calibration_artifact_digest: spec.calibration.parse().unwrap(),
            ood_artifact_digest: spec.rejection.parse().unwrap(),
            valid_from_sequence: 1,
            expires_after_sequence: N as u64,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: spec.ece,
            measured_false_acceptance_ppm: spec.far,
            maximum_ece_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 5_000_000,
            transient_allocation_bytes: 64 << 20,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    let def = CellDefinitionV1 {
        cell_id: scope.cell_id.clone(),
        bundle_digest: runtime.model_manifest_digest,
        state_schema_digest: d("SparseCheckpoint width 10 v1"),
        runtime,
        native,
        candidates: (0..WIDTH)
            .map(|i| CellCandidateV1 {
                candidate_id: id(&format!("slot-{i}")),
                activation_index: i,
                kind: if i == WIDTH - 1 {
                    CellCandidateKindV1::Abstain
                } else {
                    CellCandidateKindV1::Action
                },
            })
            .collect(),
        max_input_bytes: 3 * LEN,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 512 << 20,
    };
    // Negative control using exact cell_test_support.rs thresholds, no fabricated readings.
    let mut fixture = def.clone();
    fixture.runtime.calibration.maximum_ece_ppm = 50_000;
    assert!(fixture.semantic_digest().is_err());
    let mut fixture = def.clone();
    fixture.runtime.calibration.maximum_false_acceptance_ppm = 20_000;
    assert!(fixture.semantic_digest().is_err());
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("q p nodes JSON"),
        output_schema_digest: d("slot 0..8 or 9 abstain"),
        state_schema_digest: def.state_schema_digest,
        input_port_digest: def.runtime.encoder_digest,
        output_port_digest: def.runtime.head_digest,
        termination_port_digest: d("no effects stop after one readout"),
        owner_module: id("local-diagnostic"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d(format!("{:?}", def.runtime.resource_envelope)),
        evaluation_profile_digest: profile.content_digest().unwrap(),
        authority: DENY,
    };
    let desc = CellDefinitionV2 {
        cell_id: def.cell_id.clone(),
        generation,
        scope_digest: scope.digest(),
        lineage_digest: def.runtime.weights_digest,
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: def.bundle_digest,
        state_schema_digest: def.state_schema_digest,
        port_abi_digest: d("NeuronInferenceControlPort local V1"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("unverified-local-observer"),
        authority: DENY,
    };
    assert!(
        def.clone()
            .bind_role(CellFamilyV1::Action, scope, desc.clone(), profile.clone())
            .is_err()
    );
    def.bind_role(CellFamilyV1::Control, scope, desc, profile)
        .unwrap()
}

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        req: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if req.observation.len() > 3 * LEN || req.observation.contains(&0) {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut q = vec![0; LEN];

        for (i, &b) in req.observation.iter().enumerate() {
            q[i / 3] |= i64::from(b) << (8 * (2 - i % 3));
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: req.encoder_digest,
            feature_vector_q24: q,
            consumed_bytes: req.observation.len(),
            truncated_bytes: 0,
        })
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Reply {
    drive: Vec<i64>,
    prediction: Vec<i64>,
    artifact: String,
    request: String,
    rss: u64,
    transient: u64,
}
struct Live<'a> {
    cfg: &'a NeuronRuntimeConfigV1,
    artifact: Option<Digest32>,
    calls: usize,
}
impl NeuronInferenceControlPort for Live<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let t = Instant::now();
        let c = self.cfg;
        assert_eq!(r.feature_vector_q24.len(), LEN);
        assert_eq!(r.model_id, c.model_id);
        assert_eq!(r.generation, c.generation);
        assert_eq!(r.weights_digest, c.weights_digest);
        assert_eq!(r.head_digest, c.head_digest);
        assert_eq!(r.encoder_digest, c.encoder_digest);

        let raw: Vec<u8> = r
            .feature_vector_q24
            .iter()
            .flat_map(|&v| {
                assert!((0..Q).contains(&v));
                [(v >> 16) as u8, (v >> 8) as u8, v as u8]
            })
            .collect();
        let observation = std::str::from_utf8(&raw).unwrap().trim_end_matches('\0');
        send(json!({"observation":observation,"request":r.input_digest.to_string()}));
        let ans: Reply = read();
        assert_eq!(ans.request, r.input_digest.to_string());
        assert!(
            self.artifact
                .replace(ans.artifact.parse().unwrap())
                .is_none()
        );
        self.calls += 1;
        let tuple = NeuronModelRuntimeTupleV1 {
            model_id: c.model_id.clone(),
            model_manifest_digest: c.model_manifest_digest,
            weights_digest: c.weights_digest,
            tokenizer_digest: c.tokenizer_digest,
            preprocessor_digest: c.preprocessor_digest,
            quantization_digest: c.quantization_digest,
            runtime_digest: c.runtime_digest,
            device_digest: c.device_digest,
        };
        let obs = NeuronFeatureObservationV1 {
            encoder_digest: c.encoder_digest,
            head_digest: c.head_digest,
            drive_q24: ans.drive,
            prediction_q24: ans.prediction,
            observed_memory_bytes: ans.rss,
            transient_allocation_bytes: ans.transient,
            latency_micros: t.elapsed().as_micros() as u64,
            queue_age_micros: 0,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = build_neuron_feature_receipt_v1(r, tuple, obs).unwrap();
        verify_neuron_feature_receipt_v1(r, &receipt).unwrap();
        assert_eq!(receipt.authority, DENY);
        let mut wrong = receipt.clone();
        wrong.drive_q24[0] ^= 1;
        assert!(verify_neuron_feature_receipt_v1(r, &wrong).is_err());
        Ok(receipt)
    }
}

fn open(
    def: &Definition,
    scope: &CellScopeV1,
    frontier: Digest32,
) -> Result<Journal, CellExecutionError> {
    let file = |name| {
        OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .open(name)
            .unwrap()
    };
    let ctx = JournalScope {
        scope_digest: scope.digest(),
        objective_digest: def.native.role().objective_digest,
    };
    let witness =
        FileAnchorWitnessStore::open(file("decision.witness"), ctx, def.runtime.generation, 512)
            .unwrap();
    CellOwnerJournalV1::open(
        file("decision.journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope.clone(),
            definition: def.clone(),
            source_frontier: frontier,
            writer_epoch: 1,
        }],
        512,
    )
}

#[derive(Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct Arm {
    slot: usize,
    done: bool,
    raw: i64,
    timeout: bool,
    obs: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Trial {
    first: Vec<Arm>,
    second: Vec<Arm>,
    actual: Arm,
    request: String,
    ordinal: usize,
}
fn measure(trial: &Trial, step: &CellStepInputV1, record: &CellDecisionReceiptV1) -> [i64; 5] {
    let selected = record
        .policy
        .iter()
        .position(|p| p.candidate_id == record.selected_candidate)
        .unwrap();
    assert_eq!(trial.request, record.operation_digest.to_string());
    assert!(trial.first == trial.second);
    let legal: Vec<usize> = step
        .candidates
        .iter()
        .enumerate()
        .filter_map(|(j, p)| p.allowed.then_some(j))
        .collect();
    assert_eq!(legal.len(), trial.first.len());
    let digest = d(&step.observation).to_string();
    for (slot, a) in legal.iter().zip(&trial.first) {
        assert_eq!(*slot, a.slot);
        assert_eq!(a.obs, digest);
        assert!(a.done && matches!(a.raw, -1 | 1));
        assert!(!a.timeout || a.raw == -1);
        assert!(a.slot != WIDTH - 1 || a.timeout);
    }
    let observed = &trial.actual;
    assert_eq!(selected, observed.slot);
    assert!(trial.first.iter().any(|a| a == observed));
    let best = trial.first.iter().map(|a| a.raw).max().unwrap();
    let abstain = selected == WIDTH - 1;
    [
        (best - observed.raw) << 32,
        i64::from(record.policy[selected].probability_ppm),
        i64::from(!abstain) * 1_000_000,
        i64::from(abstain) * 1_000_000,
        i64::from(observed.done && observed.raw == 1) * 1_000_000,
    ]
}

fn main() {
    let spec: Spec = read();
    let scope = CellScopeV1 {
        agent_id: id("local"),
        cell_id: id("hia-decision"),
        run_id: id("frozen-diagnostic"),
        principal_digest: d("unverified local research host only"),
    };
    let def = bind(&spec, &scope);
    let frontier: Digest32 = spec.observations.parse().unwrap();
    let mut log = open(&def, &scope, frontier).unwrap();
    let encoder = CellRoleEncoderV1(&Encoder);
    let start = Instant::now();
    let now = || 1 + start.elapsed().as_micros() as u64;
    let mut model = Live {
        cfg: &def.runtime,
        artifact: None,
        calls: 0,
    };
    let mut records = Vec::new();
    let mut prev = Digest32::ZERO;
    for i in 0..N {
        let observation: String = read();
        let value: Value = serde_json::from_str(&observation).unwrap();
        let n = value["nodes"].as_array().unwrap().len();
        assert!(n < WIDTH);
        let clock = now();
        let step = CellStepInputV1 {
            operation_id: id(&format!("observation-{i}")),
            scope: scope.clone(),
            source_frontier: frontier,
            objective_digest: def.native.role().objective_digest,
            ndu_snapshot_digest: d("isolated observation only"),
            monotonic_micros: clock,
            deadline_micros: clock + 10_000_000,
            observation: observation.into_bytes(),
            candidates: def
                .candidates
                .iter()
                .enumerate()
                .map(|(j, c)| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: j < n || j == WIDTH - 1,
                })
                .collect(),
        };
        let prep = |x, t| prepare_cell_step(&def, &log, &encoder, x, t);
        assert!(matches!(
            prep(step.clone(), step.deadline_micros),
            Err(CellExecutionError::DeadlineExceeded)
        ));
        let mut bad = step.clone();
        bad.candidates.last_mut().unwrap().allowed = false;
        assert!(matches!(
            prep(bad, now()),
            Err(CellExecutionError::IncompleteCandidates)
        ));
        let mut stale = step.clone();
        stale.source_frontier = d("stale");
        assert!(matches!(
            prep(stale, now()),
            Err(CellExecutionError::StaleSource)
        ));
        let prepared = prep(step.clone(), now()).unwrap();
        let inferred = infer_cell_with_clock(prepared, &mut log, &mut model, now).unwrap();
        let proposed = decide_cell(inferred, now()).unwrap();
        let artifact = model.artifact.take().unwrap();
        assert!(def.role_evidence_digest(&log, &step, artifact).is_err());
        let committed = commit_cell_step(&mut log, proposed, now()).unwrap();
        let subject = def.role_evidence_digest(&log, &step, artifact).unwrap();
        assert_eq!(committed.authority, DENY);
        assert!(!committed.deadline_exceeded);
        assert_eq!(committed.checkpoint_before, prev);
        prev = committed.checkpoint_after;
        assert_ne!(prev, Digest32::ZERO);
        assert!(committed.representation.validate().is_ok());
        assert_eq!(committed.cost.consumed_input_bytes, step.observation.len());
        assert_eq!(committed.cost.truncated_input_bytes, 0);
        let selected = committed
            .policy
            .iter()
            .position(|p| p.candidate_id == committed.selected_candidate)
            .unwrap();
        assert!(committed.policy[selected].allowed);
        let ppm = committed
            .policy
            .iter()
            .map(|p| p.probability_ppm)
            .collect::<Vec<_>>();
        assert_eq!(ppm.iter().sum::<u32>(), 1_000_000);
        assert_eq!(ppm[selected], 1_000_000);
        let cost = &committed.cost;
        send(
            json!({"slot":selected,"ppm":ppm,"confidence":committed.confidence_ppm,"ood":committed.ood_ppm,
            "subject":subject.to_string(),"request":committed.operation_digest.to_string(),
            "latency":cost.model_latency_micros,"queue":cost.queue_age_micros,
            "rss":cost.resident_bytes,"transient":cost.transient_allocation_bytes,"state":cost.checkpoint_bytes}),
        );
        records.push((step, committed, artifact, subject));
    }
    drop(log);
    let cold = open(&def, &scope, frontier).unwrap();
    let role = def.native.role();

    let mut total = [0_i64; 5];
    let mut evidence = std::collections::BTreeSet::new();
    for (i, (step, record, artifact, subject)) in records.iter().enumerate() {
        let CellStepEntryV1::Replayed(replayed) =
            enter_cell_step(&def, &cold, &encoder, step.clone(), now()).unwrap()
        else {
            panic!("cold replay requested a fresh dispatch")
        };
        assert_eq!(replayed.as_ref(), record);
        assert_eq!(
            def.role_evidence_digest(&cold, step, *artifact).unwrap(),
            *subject
        );
        assert_ne!(
            def.role_evidence_digest(&cold, step, d("changed")).unwrap(),
            *subject
        );
        let mut bad = step.clone();
        bad.observation.push(b' ');
        assert!(enter_cell_step(&def, &cold, &encoder, bad, now()).is_err());

        let raw: String = read();
        let trial: Trial = serde_json::from_str(&raw).unwrap();
        assert_eq!(trial.ordinal, i);
        let values = measure(&trial, step, record);
        let observed = d(format!("vm={artifact};arms={raw}"));
        let combined = def.role_evidence_digest(&cold, step, observed).unwrap();
        let plan = def.native.metric_profile();
        let metrics = CellRoleMetricReceiptV1 {
            cell_id: role.cell_id.clone(),
            generation: role.generation,
            role: role.role,
            proposer_id: role.owner_module.clone(),
            evaluator_id: role.evidence_owner.clone(),
            profile_digest: plan.content_digest().unwrap(),
            baseline_digest: plan.no_change_baseline_digest,
            evaluation_window_digest: plan.future_window_digest,
            evidence_digest: combined,
            authority: DENY,
            metrics: plan
                .required_metrics
                .iter()
                .copied()
                .zip(values)
                .map(|(kind, value)| CellRoleMetricV1 {
                    kind,
                    unit: kind.unit(),
                    value,
                    sample_count: 1,
                    observation_digest: d(format!("{combined}:{kind:?}:{value}")),
                })
                .collect(),
        };
        let verified = def
            .check_role_metrics(&cold, step, observed, &metrics)
            .unwrap();
        assert_eq!(verified, metrics.content_digest(plan).unwrap());
        assert!(evidence.insert(verified.to_string()));
        // A repeat must be a read-only lookup of the same result.
        assert_eq!(
            verified,
            def.check_role_metrics(&cold, step, observed, &metrics)
                .unwrap()
        );
        for j in 0..5 {
            let mut missing = metrics.clone();
            missing.metrics.remove(j);
            assert!(matches!(missing.content_digest(plan),
                Err(CellRoleGateErrorV1::MissingMetric(kind)) if kind==plan.required_metrics[j]));
            assert!(
                def.check_role_metrics(&cold, step, observed, &missing)
                    .is_err()
            );
            total[j] += values[j];
        }
        assert!(
            def.check_role_metrics(&cold, step, *artifact, &metrics)
                .is_err()
        );
        assert!(
            def.check_role_metrics(&cold, &records[(i + 1) % N].0, observed, &metrics)
                .is_err()
        );
        let mut wrong = metrics.clone();
        wrong.evidence_digest = *subject;
        assert!(
            def.check_role_metrics(&cold, step, observed, &wrong)
                .is_err()
        );
        send(
            json!({"metric_values":values,"record":verified.to_string(),"observation":combined.to_string()}),
        );
    }
    assert_eq!(model.calls, N);
    assert_eq!(
        cold.snapshot(&scope)
            .unwrap()
            .checkpoint
            .unwrap()
            .sequence(),
        N as u64
    );
    drop(cold);
    assert!(open(&def, &scope, d("alternate frontier")).is_err());

    send(
        json!({"committed":records.len(),"cold_replayed":records.len(),"calls":model.calls,
        "structural_checks":evidence.len(),"metric_sums":total,
        "missing_metric_rejections":5*N,"cross_case_rejections":N,
        "vm_only_rejections":N,"stale_evidence_rejections":N,
        "ece_fixture_rejected":true,"far_fixture_rejected":true,"wrong_family_rejected":true,
        "wrong_journal_frontier_rejected":true,"authority":"DENY_ALL"}),
    );
}
