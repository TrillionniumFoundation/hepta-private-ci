//! Test three controller editions decoded from actual F32 projections.
//! The shared driver passes through the already computed vector. No external actions.
#![forbid(unsafe_code)]
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value, json};

const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s.to_owned()).unwrap()
}
fn gen1() -> Generation {
    Generation::new(1).unwrap()
}
fn values(v: &Value) -> Vec<i64> {
    v.as_array()
        .unwrap()
        .iter()
        .map(|x| x.as_i64().unwrap())
        .collect()
}

fn projector(name: &str, n: usize, m: usize, w: Vec<i64>) -> ModalityProjectorV1 {
    assert_eq!(n * m, w.len());
    let modality = id(name);
    let bias = vec![0; m];
    let signature = canonical_modality_projector_digest_v1(&modality, gen1(), n, m, &w, &bias);
    let mut altered = w.clone();
    altered[0] ^= 1;
    assert!(matches!(
        ModalityProjectorV1::new(
            modality.clone(),
            gen1(),
            signature,
            n,
            m,
            altered,
            bias.clone()
        ),
        Err(MultimodalStemError::ProjectorDigestMismatch)
    ));
    ModalityProjectorV1::new(modality, gen1(), signature, n, m, w, bias).unwrap()
}

struct Carry(usize);
impl SharedEncoderDriver for Carry {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{
    AuthorityPosture, CellCapabilityProfileV1, CellDefinitionV2, CellPersistenceClassV1,
    CellRoleMetricProfileV1, CellRoleV1, CellUpdateModeV1,
};
use std::time::Instant;

const EXPIRES: u64 = 512;
fn digest(x: &[u8]) -> Digest32 {
    Digest32::of_bytes(x)
}
fn objective(cell: &StableId) -> Digest32 {
    Digest32::of_parts(&[b"signed-series", cell.as_str().as_bytes()])
}
#[derive(Clone, Copy)]
struct Edit {
    n: usize,
    sum: bool,
    pos: i64,
    neg: i64,
    mask: i64,
    uncertain: i64,
    check: bool,
}
impl Edit {
    fn from_packet(v: &Value) -> Self {
        let x = values(v);
        assert_eq!(x.len(), 7);
        assert!((1..=64).contains(&x[0]));
        assert!([0, 1].contains(&x[1]) && [0, 1].contains(&x[6]));
        assert_eq!(x[2..6], [1, -1, -1, 1]);
        Self {
            n: x[0] as usize,
            sum: x[1] != 0,
            pos: x[2],
            neg: x[3],
            mask: x[4],
            uncertain: x[5],
            check: x[6] != 0,
        }
    }
    fn independent(&self, raw: &[i64]) -> i64 {
        if raw.is_empty() {
            return 0;
        }
        assert_eq!(raw.len(), 2);
        let k = Q / 1024;
        assert!(
            raw.iter()
                .all(|v| (-999 * k..=999 * k).contains(v) && v % k == 0)
        );
        let (mut x, d) = (raw[0] / k, raw[1] / k);
        let mut y = 0;
        for _ in 0..self.n {
            y = if self.sum { y + x } else { x };
            x += d;
        }
        64 * y
    }
}
fn pair(j: usize) -> (usize, bool) {
    (1 << j, j % 2 == 1)
}
fn project_index(j: usize) -> usize {
    let (n, total) = pair(j);
    208 + 2 * (n - 1) + usize::from(total)
}
fn check_expected(j: usize, features: &[i64]) -> i64 {
    // Reconstruction from two deliberately different rows near the opposite end.
    let (n, total) = pair(j);
    let (p, q) = if j == 6 { (0, 1) } else { (62, 63) };
    let d = features[208 + 2 * q] - features[208 + 2 * p];
    let a = features[208 + 2 * p] - (p as i64) * d;
    if total {
        (n as i64) * (2 * a + ((n - 1) as i64) * d) / 2
    } else {
        a + ((n - 1) as i64) * d
    }
}
fn calibration(j: usize, scale: i64) -> (Digest32, Digest32) {
    // Exact sign series with known zero-error arithmetic, plus +/-5 term perturbations.
    let mut pos = Vec::new();
    let mut neg = Vec::new();
    for a in -3..=3i64 {
        for d in [-2, -1, 1, 2] {
            let mut f = [0i64; 339];
            let mut x = a;
            let mut sum = 0;
            for k in 0..64 {
                sum += x;
                f[208 + 2 * k] = x * 64;
                f[209 + 2 * k] = sum * 64;
                x += d;
            }
            let y = f[project_index(j)];
            if y == 0 {
                continue;
            }
            let r = check_expected(j, &f);
            assert_eq!(y, r);
            pos.extend_from_slice(&y.to_le_bytes());
            for corrupt in [y - 320, y + 320] {
                assert!((r - corrupt).abs() * 1_000_000 / scale > 0);
                neg.extend_from_slice(&corrupt.to_le_bytes());
            }
        }
    }
    (digest(&pos), digest(&neg))
}

fn verified<T, E: std::fmt::Debug>(r: Result<T, E>) -> T {
    r.unwrap()
}
fn tag(s: &str) -> Digest32 {
    digest(s.as_bytes())
}
fn scope(name: &StableId) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: name.clone(),
        run_id: id("seven"),
        principal_digest: tag("principal"),
    }
}

fn describe<K: CellKernelV1>(
    base: &CellDefinitionV1<K>,
    role: CellRoleV1,
    window: Digest32,
) -> (CellDefinitionV2, CellRoleMetricProfileV1) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        objective(&base.cell_id),
        tag("signed-series.agreement"),
        tag("mechanism.only.no.qualification"),
        window,
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: tag("series.339.q24"),
        output_schema_digest: tag("advisory.direction"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: tag("inputs"),
        output_port_digest: tag("outputs"),
        termination_port_digest: tag("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: tag("budget"),
        evaluation_profile_digest: verified(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope(&base.cell_id).digest(),
        lineage_digest: base.runtime.encoder_digest,
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: tag("abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    (typed, profile)
}

type TypedCell = CellDefinitionV1<CellRoleKernelV1<SparseConfig>>;
type Owner = CellPartitionOwnerV1<CellRoleKernelV1<SparseConfig>>;

struct Circuit {
    def: TypedCell,
    owner: Owner,
    head: CellHeadV1,
    frontier: Digest32,
    index: usize,
    edit: Edit,
}
fn create(
    j: usize,
    name: StableId,
    encoder: Digest32,
    scale: i64,
    edit: Edit,
    program: Digest32,
) -> Circuit {
    let generation = gen1();
    let mut w = vec![0i64; 339 * 7];
    let bias = vec![0i64; 7];
    assert_eq!(pair(j), (edit.n, edit.sum));
    let ix = 208 + 2 * (edit.n - 1) + usize::from(edit.sum);
    w[ix] = Q * edit.pos;
    w[339 + ix] = Q * edit.neg;
    w[5 * 339 + ix] = Q;
    w[3 * 339 + 336] = Q * edit.mask;
    w[4 * 339 + 337] = Q * edit.mask;
    w[6 * 339 + 338] = Q * edit.uncertain;
    let hd = canonical_cell_head_digest_v1(&name, generation, encoder, 339, 5, &w, &bias, 0);
    let head = CellHeadV1::new(
        name.clone(),
        generation,
        encoder,
        hd,
        339,
        5,
        w.clone(),
        bias.clone(),
        0,
    )
    .unwrap();
    w[ix] = 0;
    assert!(CellHeadV1::new(name.clone(), generation, encoder, hd, 339, 5, w, bias, 0).is_err());
    let signature = Digest32::of_parts(&[
        b"joint-role.v2",
        program.as_array(),
        &scale.to_be_bytes(),
        hd.as_array(),
        encoder.as_array(),
        include_bytes!("main.rs"),
    ]);
    let preprocessing = tag("checked.shared.q24");
    let native = SparseConfig {
        model_digest: head.head_digest(),
        normalization_digest: preprocessing,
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
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let (positive, negative) = calibration(j, scale);
    let selected = NeuronRuntimeConfigV1 {
        config_id: id("research.series.config"),
        generation,
        model_id: id("research.series"),
        model_manifest_digest: signature,
        encoder_digest: encoder,
        head_digest: head.head_digest(),
        weights_digest: head.head_digest(),
        tokenizer_digest: digest(b"no.tokenizer"),
        preprocessor_digest: preprocessing,
        quantization_digest: tag("q24.exact.signed-series"),
        runtime_digest: digest(include_bytes!("main.rs")),
        device_digest: digest(b"synthetic.identity.cpu"),
        normalization_digest: preprocessing,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: 339,
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: positive,
            ood_artifact_digest: negative,
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: EXPIRES,
            zero_confidence_error_q24: scale,
            maximum_in_domain_error_q24: scale,
            minimum_confidence_ppm: 1_000_000,
            maximum_ood_ppm: 0,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 256,
            measured_ece_ppm: 0,
            maximum_ece_ppm: 0,
            measured_false_acceptance_ppm: 0,
            maximum_false_acceptance_ppm: 0,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 10_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };

    let base = CellDefinitionV1 {
        cell_id: name.clone(),
        bundle_digest: signature,
        state_schema_digest: tag("sparse.sign.v1"),
        native,
        runtime: selected,
        candidates: ["up", "down", "abstain"]
            .into_iter()
            .enumerate()
            .map(|(i, s)| CellCandidateV1 {
                candidate_id: id(s),
                activation_index: i,
                kind: if i == 2 {
                    CellCandidateKindV1::Abstain
                } else {
                    CellCandidateKindV1::SlowPath
                },
            })
            .collect(),
        max_input_bytes: 4096,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 1 << 20,
    };
    use CellFamilyV1 as F;
    use CellRoleV1 as R;
    let specs = [
        (F::Perception, R::Representation),
        (F::Memory, R::MemoryRead),
        (F::Prediction, R::Predictor),
        (F::Control, R::Router),
        (F::Action, R::ActionProposal),
        (F::Verification, R::Evaluator),
        (F::Learning, R::Plasticity),
    ];
    let location = scope(&name);
    let frontier = Digest32::of_parts(&[b"series.boundary", encoder.as_array(), hd.as_array()]);
    let (role, profile) = describe(&base, specs[j].1, frontier);
    for (i, (family, _)) in specs.iter().enumerate() {
        if j != i {
            assert!(
                base.clone()
                    .bind_role(*family, &location, role.clone(), profile.clone())
                    .is_err()
            );
        }
    }
    let def = base
        .bind_role(specs[j].0, &location, role, profile)
        .unwrap();
    let mut owner = Owner::new(1, 600).unwrap();
    owner.admit(location, &def, frontier, 1).unwrap();
    Circuit {
        def,
        owner,
        head,
        frontier,
        index: j,
        edit,
    }
}

struct Shared<'a>(&'a SharedFeatureBatchV1);
impl CellInputEncoderV1 for Shared<'_> {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let x = self
            .0
            .features_for_cell(&r.scope.cell_id)
            .ok_or(CellExecutionError::EncodingMismatch)?;
        let obs: Vec<_> = x.iter().flat_map(|i| i.to_le_bytes()).collect();
        if obs != r.observation || self.0.encoder_digest() != r.encoder_digest {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            feature_vector_q24: x.to_vec(),
            encoder_digest: r.encoder_digest,
            consumed_bytes: obs.len(),
            truncated_bytes: 0,
        })
    }
}

struct Port<'a> {
    c: &'a NeuronRuntimeConfigV1,
    h: &'a CellHeadV1,
    batch: &'a SharedFeatureBatchV1,
    j: usize,
    fault: i64,
    paired: bool,
    compare: Option<i64>,
    mismatch: bool,
    calls: usize,
}
impl NeuronInferenceControlPort for Port<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let cfg = self.c;
        if r.generation != cfg.generation
            || r.model_id != cfg.model_id
            || r.encoder_digest != cfg.encoder_digest
            || r.head_digest != self.h.head_digest()
            || r.weights_digest != cfg.weights_digest
            || r.expected_output_width != 5
            || r.feature_vector_q24.as_slice() != self.batch.feature_vector_q24()
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let out = self.h.evaluate(self.batch).unwrap();
        let mut drive_q24 = out.action_logits_q24.to_vec();
        let p = check_expected(self.j, &r.feature_vector_q24);
        let mut prediction_q24 = vec![
            p,
            -p,
            0,
            -r.feature_vector_q24[336],
            -r.feature_vector_q24[337],
        ];
        assert_eq!(drive_q24[0], out.value_q24);
        assert_eq!(out.abstain, r.feature_vector_q24[338] != 0);
        assert_eq!(drive_q24[0], p);
        drive_q24[0] += self.fault;
        drive_q24[1] -= self.fault;
        if self.paired {
            prediction_q24[0] += self.fault;
            prediction_q24[1] -= self.fault;
        }
        if let Some(w) = self.compare {
            if drive_q24[0] != w
                || drive_q24[1] != -w
                || prediction_q24[0] != w
                || prediction_q24[1] != -w
            {
                self.mismatch = true;
                // Preserve the time step. No injected activation enters this checkpoint.
                drive_q24.fill(0);
                prediction_q24.fill(0);
                prediction_q24[2] = Q;
            }
        }
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: cfg.model_id.clone(),
            model_manifest_digest: cfg.model_manifest_digest,
            weights_digest: cfg.weights_digest,
            tokenizer_digest: cfg.tokenizer_digest,
            preprocessor_digest: cfg.preprocessor_digest,
            quantization_digest: cfg.quantization_digest,
            runtime_digest: cfg.runtime_digest,
            device_digest: cfg.device_digest,
        };
        let receipt = build_neuron_feature_receipt_v1(
            r,
            runtime,
            NeuronFeatureObservationV1 {
                encoder_digest: cfg.encoder_digest,
                head_digest: cfg.head_digest,
                drive_q24,
                prediction_q24,
                observed_memory_bytes: (7 * 340 * 8) as u64,
                transient_allocation_bytes: (5 * 8 * 4) as u64,
                queue_age_micros: 0,
                latency_micros: start.elapsed().as_micros() as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .unwrap();
        assert!(!receipt.authority.grants_any());

        Ok(receipt)
    }
}

impl Circuit {
    fn consume(
        &mut self,
        batch: &SharedFeatureBatchV1,
        n: u64,
        err: i64,
        paired: bool,
        raw: &[i64],
    ) -> Value {
        let link = Shared(batch);
        let encoder = CellRoleEncoderV1(&link);
        let def = &self.def;
        let owner = &mut self.owner;
        let f = batch.feature_vector_q24();
        let missing = f[338] != 0;
        let input = CellStepInputV1 {
            operation_id: id(&format!("step.{n}")),
            scope: scope(&def.cell_id),
            source_frontier: self.frontier,
            objective_digest: objective(&def.cell_id),
            ndu_snapshot_digest: tag("no-updates"),
            monotonic_micros: n * 20_000_000,
            deadline_micros: n * 20_000_000 + 10_000_000,
            observation: f.iter().flat_map(|v| v.to_le_bytes()).collect(),
            candidates: def
                .candidates
                .iter()
                .map(|c| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: !missing || c.kind == CellCandidateKindV1::Abstain,
                })
                .collect(),
        };
        let start = Instant::now();
        let now = || n * 20_000_000 + start.elapsed().as_micros() as u64;
        if n == 1 {
            let mut bad = input.clone();
            bad.observation[0] ^= 1;
            assert!(matches!(
                prepare_cell_step(def, owner, &encoder, bad, now()),
                Err(CellExecutionError::EncodingMismatch)
            ));
            let mut stale = input.clone();
            stale.source_frontier = tag("old");
            assert!(matches!(
                prepare_cell_step(def, owner, &encoder, stale, now()),
                Err(CellExecutionError::StaleSource)
            ));
        }
        let mut port = Port {
            c: &def.runtime,
            h: &self.head,
            batch,
            j: self.index,
            fault: err,
            paired,
            compare: if self.edit.check {
                Some(self.edit.independent(raw))
            } else {
                None
            },
            mismatch: false,
            calls: 0,
        };
        let prepared = prepare_cell_step(def, owner, &encoder, input.clone(), now()).unwrap();
        let inferred = infer_cell_with_clock(prepared, owner, &mut port, now).unwrap();
        let proposal = decide_cell(inferred, now()).unwrap();
        let r = commit_cell_step(owner, proposal, now()).unwrap();
        assert_eq!(port.calls, 1);
        assert!(!r.authority.grants_any() && !r.deadline_exceeded);
        let replay = enter_cell_step(def, owner, &encoder, input.clone(), now()).unwrap();
        match replay {
            CellStepEntryV1::Replayed(receipt) => assert_eq!(*receipt, r),
            _ => panic!("not replayed"),
        }
        let choice = def
            .candidates
            .iter()
            .position(|c| c.candidate_id == r.selected_candidate)
            .unwrap();
        let proof = def
            .role_evidence_digest(owner, &input, self.frontier)
            .unwrap();
        assert!(!proof.is_zero());
        let snapshot = owner.snapshot(&input.scope).unwrap();
        assert_eq!(snapshot.checkpoint.unwrap().sequence(), n);
        let pick = r.representation.drive_q24[0];
        json!([
            pick,
            choice,
            r.confidence_ppm,
            r.ood_ppm,
            proof.to_string(),
            r.checkpoint_after.to_string(),
            r.semantic_request_digest.to_string(),
            r.operation_digest.to_string(),
            r.model_output_digest.to_string(),
            r.cost.model_latency_micros,
            port.mismatch
        ])
    }
}
fn main() {
    let packet: Value = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let labels = values(&packet["labels"]);
    assert_eq!(labels.len(), 198);
    let layers = vec![
        projector("stroke", 384, 198, values(&packet["stroke"])),
        projector("holes", 9, 10, values(&packet["holes"])),
        projector("series", 2, 128, values(&packet["series"])),
    ];
    let stem = MultimodalStemProjectionV1::new(gen1(), layers).unwrap();
    assert_eq!(stem.feature_width(), 339);
    let manifest = stem.manifest_digest();
    let page = packet["page"].as_str().unwrap();
    let mut binding = Vec::new();
    binding.extend_from_slice(b"research.joint.pass-through.v1");
    binding.extend_from_slice(manifest.as_array());
    binding.extend_from_slice(page.as_bytes());
    for v in &labels {
        binding.extend_from_slice(&v.to_be_bytes());
    }
    let key = Digest32::of_bytes(&binding);
    let mut owner = SharedEncoderOwnerV1::new(key, gen1(), Carry(0)).unwrap();
    let names = [
        "perception",
        "memory",
        "prediction",
        "control",
        "action",
        "verification",
        "learning",
    ]
    .map(id);
    let mut results = Vec::new();
    let mut rejected = 0;
    let parameters = &packet["control"];
    let scale = parameters["scale"].as_i64().unwrap();
    assert_eq!(parameters["duration"], EXPIRES);
    assert_eq!(parameters["limit"], 999);
    let program = digest(&serde_json::to_vec(parameters).unwrap());
    assert!(scale == 16 * Q || scale == 1_000_000);
    let mut circuits: Vec<_> = names
        .iter()
        .enumerate()
        .map(|(j, k)| {
            create(
                j,
                k.clone(),
                key,
                scale,
                Edit::from_packet(&parameters["heads"][j]),
                program,
            )
        })
        .collect();
    let defs: Vec<_> = circuits
        .iter()
        .map(|c| c.def.semantic_digest().unwrap().to_string())
        .collect();
    let heads: Vec<_> = circuits
        .iter()
        .map(|c| c.head.head_digest().to_string())
        .collect();
    let mut n = 0u64;
    for (i, row) in packet["cases"].as_array().unwrap().iter().enumerate() {
        let mut inputs = Vec::new();
        for name in ["stroke", "holes", "series"] {
            if !row[name].is_null() {
                inputs.push(ModalityInputV1 {
                    modality_id: id(name),
                    features_q24: values(&row[name]),
                });
            }
        }
        let req = MultimodalStemRequestV1 {
            generation: gen1(),
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: manifest,
            inputs,
        };
        if req.inputs.is_empty() {
            assert!(matches!(
                stem.project(&req),
                Err(MultimodalStemError::NoModalitiesPresent)
            ));
            rejected += 1;
            continue;
        }
        let answer = stem.project(&req).unwrap();
        if i < 8 {
            let mut swap = req.clone();
            swap.inputs.reverse();
            assert_eq!(answer, stem.project(&swap).unwrap());
            let mut wrong = req.clone();
            wrong.generation = Generation::new(2).unwrap();
            assert!(matches!(
                stem.project(&wrong),
                Err(MultimodalStemError::GenerationMismatch)
            ));
            let mut bad = req.clone();
            bad.inputs[0].features_q24[0] ^= 1;
            assert!(matches!(
                stem.project(&bad),
                Err(MultimodalStemError::SourceDigestMismatch)
            ));
            let mut stale = req.clone();
            stale.modality_manifest_digest = key;
            assert!(matches!(
                stem.project(&stale),
                Err(MultimodalStemError::ManifestDigestMismatch)
            ));
            let mut dup = req.clone();
            dup.inputs = vec![dup.inputs[0].clone(); 2];
            dup.source_digest = canonical_multimodal_source_digest_v1(&dup.inputs);
            assert!(stem.project(&dup).is_err());
        }
        let source = answer.feature_vector_q24();
        let share = SharedEncoderRequestV1 {
            request_id: id(&format!("item.{i}")),
            generation: gen1(),
            encoder_digest: key,
            input_digest: canonical_shared_encoder_input_digest_v1(source),
            input_features_q24: source.to_vec(),
        };
        if i < 8 {
            let mut invalid = share.clone();
            invalid.input_features_q24[0] ^= 1;
            assert!(matches!(
                owner.encode_for_cells(&invalid, &names),
                Err(SharedEncoderError::InputDigestMismatch)
            ));
            assert!(matches!(
                owner.encode_for_cells(&share, &vec![id("repeat"); 2]),
                Err(SharedEncoderError::DuplicateCellId(_))
            ));
        }
        let batch = owner.encode_for_cells(&share, &names).unwrap();
        for name in &names {
            let view = batch.features_for_cell(name).unwrap();
            assert_eq!(view, source);
            assert!(std::ptr::eq(view, batch.feature_vector_q24()));
        }
        assert!(batch.features_for_cell(&id("foreign")).is_none());
        let v = batch.features_for_cell(&names[0]).unwrap();
        let mask = answer.missing_mask();
        for j in 0..3 {
            assert_eq!(v[336 + j], Q * ((mask >> j) as i64 & 1));
        }

        n += 1;
        let j = row["break_role"].as_u64().unwrap_or(99) as usize;
        let delta = row["offset"].as_i64().unwrap_or(0);
        let raw = if row["series"].is_null() {
            Vec::new()
        } else {
            values(&row["series"])
        };
        let decisions: Vec<_> = circuits
            .iter_mut()
            .enumerate()
            .map(|(k, c)| {
                c.consume(
                    &batch,
                    n,
                    if j == k { delta } else { 0 },
                    row["paired"] == true,
                    &raw,
                )
            })
            .collect();
        results.push(json!([mask, answer.stem_digest().to_string(), decisions]));
    }
    assert_eq!(owner.into_driver().0, results.len());
    println!(
        "{}",
        json!({"manifest":manifest.to_string(),"encoder":key.to_string(),"calls":results.len(),
        "no_modalities":rejected,"results":results,"definitions":defs,"heads":heads})
    );
}
