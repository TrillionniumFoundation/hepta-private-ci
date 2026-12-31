//! Rust owner, typed role, head and journal. Only this wrapper selects the next generation.
use crate::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{
    AuthorityPosture, CellCapabilityProfileV1, CellDefinitionV2, CellPersistenceClassV1,
    CellRoleMetricProfileV1, CellRoleV1, CellUpdateModeV1,
};
use serde_json::Value;

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::time::Instant;

const MAX: usize = 64;
pub type Kernel = CellRoleKernelV1<TemporalTraceConfigV2>;
pub type Spec = CellJournalPartitionV1<Kernel>;
pub type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, Kernel>;
pub fn file(name: &str, new: bool) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(new)
        .open(name)
        .unwrap()
}
pub fn witness(name: &str, g: u64, new: bool) -> FileAnchorWitnessStore {
    let scope = JournalScope {
        scope_digest: tag(name),
        objective_digest: tag("objective"),
    };
    FileAnchorWitnessStore::open(
        file(&format!("{name}.anchor"), new),
        scope,
        generation(g),
        MAX,
    )
    .unwrap()
}

pub fn spec(c: &Control, h: &CellHeadV1, mode: CellUpdateModeV1) -> Spec {
    configured(c, h, mode, true)
}
fn configured(c: &Control, h: &CellHeadV1, mode: CellUpdateModeV1, scaled: bool) -> Spec {
    let g = h.generation().get();
    let normalization = tag(if scaled {
        "positive-margin-256"
    } else {
        "raw-value"
    });
    let cell = h.cell_id().clone();
    let scope = CellScopeV1 {
        agent_id: id("local"),
        cell_id: cell.clone(),
        run_id: id("experiment"),
        principal_digest: tag("lab"),
    };
    let native = TemporalTraceConfigV2 {
        model_digest: h.head_digest(),
        normalization_digest: normalization,
        generation: generation(g),
        width: 5,
        time_constant_micros: 1,
    };
    let manifest = Digest32::of_parts(&[
        b"handover-v1",
        c.page.as_array(),
        normalization.as_array(),
        h.head_digest().as_array(),
        hash(&c.bytes).as_array(),
    ]);
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id(&format!("readout.config")),
        generation: generation(g),
        model_id: id(&format!("readout.model")),
        model_manifest_digest: manifest,
        encoder_digest: head::enc(),
        head_digest: h.head_digest(),
        weights_digest: hash(&c.bytes),
        tokenizer_digest: tag("no-text"),
        preprocessor_digest: normalization,
        quantization_digest: tag("Q24"),
        runtime_digest: Digest32::of_parts(&[
            include_bytes!("journal.rs"),
            include_bytes!("head.rs"),
            include_bytes!("neuron.rs"),
        ]),
        device_digest: tag("isolated-host-cpu"),
        normalization_digest: normalization,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: head::WIDTH,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: tag("synthetic.permissive.not.calibrated"),
            ood_artifact_digest: tag("no.field.qualification"),
            generation: generation(g),
            valid_from_sequence: 1,
            expires_after_sequence: 256,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 16 * Q,
            minimum_confidence_ppm: 0,
            maximum_ood_ppm: 1_000_000,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 256,
            measured_ece_ppm: 1_000_000,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 100_000,
            p99_latency_micros: 1_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };

    let candidates = ["positive", "negative", "abstain"]
        .iter()
        .enumerate()
        .map(|(j, n)| CellCandidateV1 {
            candidate_id: id(n),
            activation_index: j,
            kind: if j == 2 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::SlowPath
            },
        })
        .collect();
    let base = CellDefinitionV1 {
        cell_id: cell,
        bundle_digest: manifest,
        state_schema_digest: tag("temporal.q61"),
        runtime,
        native,
        candidates,
        max_input_bytes: 256,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 1 << 20,
    };
    let role = CellRoleV1::Decision;
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        tag("objective"),
        tag("direct.symbol.agreement"),
        hash(include_bytes!("policy.rs")),
        c.page,
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: tag("q24.jrc1.v1"),
        output_schema_digest: tag("advisory.symbol.v1"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: tag("inputs"),
        output_port_digest: tag("outputs"),
        termination_port_digest: tag("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: mode,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: tag("budget"),
        evaluation_profile_digest: profile.content_digest().unwrap(),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope.digest(),
        lineage_digest: tag("lineage"),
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

    let definition = base
        .bind_role(CellFamilyV1::Control, &scope, typed, profile)
        .unwrap();
    Spec {
        scope,
        definition,
        source_frontier: c.page,
        writer_epoch: 1,
    }
}
struct Encoder;
impl CellInputEncoderV1<Kernel> for Encoder {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_, Kernel>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if r.observation.len() != 8 * head::WIDTH {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let x = r
            .observation
            .chunks_exact(8)
            .map(|s| i64::from_le_bytes(s.try_into().unwrap()))
            .collect();
        Ok(CellEncodedInputV1 {
            feature_vector_q24: x,
            encoder_digest: r.encoder_digest,
            consumed_bytes: r.observation.len(),
            truncated_bytes: 0,
        })
    }
}
pub struct Local<'a> {
    pub head: &'a CellHeadV1,
    pub cfg: &'a NeuronRuntimeConfigV1,
    pub calls: usize,
    pub scaled: bool,
}
fn drive([loss, value, unc]: [i64; 3], scaled: bool) -> Vec<i64> {
    let value = if scaled {
        value + 256 * value.signum()
    } else {
        value
    };
    // The last two state coordinates keep continuous information even when decisions agree.
    vec![
        value,
        -value,
        if loss > 0 || unc != 0 || value == 0 {
            4 * Q
        } else {
            0
        },
        loss,
        unc,
    ]
}
impl NeuronInferenceControlPort for Local<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let cfg = self.cfg;
        if r.generation != cfg.generation
            || r.model_id != cfg.model_id
            || r.encoder_digest != cfg.encoder_digest
            || r.head_digest != self.head.head_digest()
            || r.weights_digest != cfg.weights_digest
            || r.expected_output_width != 5
            || r.feature_vector_q24.len() != head::WIDTH
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let drive_q24 = drive(head::forward(self.head, &r.feature_vector_q24), self.scaled);
        let prediction_q24 = vec![0; 5];
        let transient = 8 * (drive_q24.capacity() + prediction_q24.capacity());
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
                observed_memory_bytes: (8 * (self.head.weights_q24().len() + 3)) as u64,
                transient_allocation_bytes: transient as u64,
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

fn input(spec: &Spec, age: usize, x: &[i64]) -> CellStepInputV1 {
    const TAU: u64 = 1_000_000;
    let def = &spec.definition;
    CellStepInputV1 {
        operation_id: id(&format!("{}.age-{age}", spec.scope.cell_id.as_str())),
        scope: spec.scope.clone(),
        source_frontier: spec.source_frontier,
        objective_digest: tag("objective"),
        ndu_snapshot_digest: tag("frozen"),
        monotonic_micros: (age as u64 + 1) * TAU,
        deadline_micros: (age as u64 + 2) * TAU,
        observation: x.iter().flat_map(|w| w.to_le_bytes()).collect(),
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    }
}

fn open(g: u64, s: &Spec, new: bool) -> Result<Journal, CellExecutionError> {
    let name = format!("case-{g}");
    Journal::open(
        file(&name, new),
        witness(&name, g, new),
        vec![s.clone()],
        MAX,
    )
}
fn replay(
    g: u64,
    c: &Control,
    h: &CellHeadV1,
    s: &Spec,
    j: &mut Journal,
    cases: &[Case],
    cold: bool,
    scaled: bool,
) -> Value {
    let d = &s.definition;
    let mut local = Local {
        head: h,
        cfg: &d.runtime,
        calls: 0,
        scaled,
    };
    let mut panel = policy::Sample::default();
    let mut decisions = String::new();
    let mut missed = vec![];
    let mut states = vec![];
    let mut observed = vec![];
    let mut previous = None;
    for (age, v) in cases.iter().enumerate() {
        let x = v.features(c);
        let op = input(s, age, &x);
        let time = op.monotonic_micros;
        let fresh = if !cold {
            let prepared = prepare_cell_step(d, j, &Encoder, op.clone(), time).unwrap();
            let inferred = infer_cell_with_clock(prepared, j, &mut local, || time).unwrap();
            let proposal = decide_cell(inferred, time).unwrap();
            Some(commit_cell_step(j, proposal, time).unwrap())
        } else {
            None
        };
        let CellStepEntryV1::Replayed(r) =
            enter_cell_step(d, j, &Encoder, op.clone(), time).unwrap()
        else {
            panic!("missing prior receipt")
        };
        if let Some(a) = fresh {
            assert_eq!(&a, &*r);
        }
        if let Some(p) = previous {
            assert_eq!(p, r.checkpoint_before);
        }
        previous = Some(r.checkpoint_after);
        assert_eq!(
            r.semantic_request_digest,
            canonical_cell_step_request_digest_v1(d, &op).unwrap()
        );
        assert!(!r.authority.grants_any() && !r.deadline_exceeded);
        assert_eq!(r.representation.drive_q24, drive(v.oracle(c), scaled));
        assert_eq!(r.bundle_digest, d.bundle_digest);
        assert_eq!(r.source_frontier, c.page);
        let i = d
            .candidates
            .iter()
            .position(|u| u.candidate_id == r.selected_candidate)
            .unwrap();
        if i != head::decision(v.oracle(c)) {
            assert!(!scaled && !cold);
            let trace: Vec<i64> = j
                .snapshot(&s.scope)
                .unwrap()
                .checkpoint
                .unwrap()
                .trace_q24()
                .collect();
            missed.push(json!({"age":age,"expected":head::decision(v.oracle(c)),"actual":i,"readout":v.oracle(c),"q24":trace}));
        }
        panel.add(s, j, &op, &r, i, head::decision(v.oracle(c)));
        decisions.push((b'0' + i as u8) as char);
        states.extend_from_slice(r.checkpoint_after.as_array());
        observed.extend(
            r.representation
                .drive_q24
                .iter()
                .flat_map(|v| v.to_le_bytes()),
        );
    }
    assert_eq!(local.calls, if cold { 0 } else { cases.len() });
    let cp = j.snapshot(&s.scope).unwrap().checkpoint.unwrap();
    assert_eq!(Some(cp.digest()), previous);
    assert_eq!(cp.sequence(), cases.len() as u64);
    let trace: Vec<u8> = cp
        .trace_q61()
        .iter()
        .flat_map(|n| n.to_le_bytes())
        .collect();
    let review = panel.inspect(s, j, scaled);
    json!({"review":review,"generation":g,"page":c.page.to_string(),"weights":hash(&c.bytes).to_string(),"head":h.head_digest().to_string(),
        "bundle":d.bundle_digest.to_string(),"definition":d.semantic_digest().unwrap().to_string(),
        "actions":decisions,"missed":missed,"states":hash(&states).to_string(),"drives":hash(&observed).to_string(),
        "trace":hash(&trace).to_string()})
}
pub fn handover(
    pages: &[Control; 3],
    cases: &[Case],
    plan: [usize; 5],
    cold: bool,
    scaled: bool,
) -> Value {
    assert!(!cases.is_empty() && cases.len() <= 16);
    let mut pending = pages[0].bytes.clone();
    let mut steps = vec![];
    let mut neurons = vec![];
    let mut edits = vec![];
    let mut previous = None;
    for (index, &k) in plan.iter().enumerate() {
        let g = index as u64 + 1;
        let c = &pages[k];
        let name = format!("g-{g}.q24");
        if !cold {
            assert_eq!(pending, c.bytes);
            let mut raw = file(&name, true);
            raw.write_all(&pending).unwrap();
            raw.sync_all().unwrap();
        }
        let raw = std::fs::read(&name).unwrap();
        let h = c.make(g, &raw);
        let s = configured(c, &h, CellUpdateModeV1::OutcomeProposal, scaled);
        if let Some(old) = previous {
            let op = input(&s, cases.len(), &cases[0].features(c));
            let time = op.monotonic_micros;
            assert_eq!(
                prepare_cell_step(&s.definition, &old, &Encoder, op, time).err(),
                Some(CellExecutionError::IncompatibleBundle)
            );
        }
        if index > 0 {
            // Wrong definition on a real retired journal. The readback must leave both files unchanged.
            let path = format!("case-{}", g - 1);
            let files =
                || [path.clone(), format!("{path}.anchor")].map(|x| std::fs::read(x).unwrap());
            let before = files();
            assert_eq!(
                open(g - 1, &s, false).err(),
                Some(CellExecutionError::JournalCorrupt)
            );
            assert_eq!(files(), before);
        }
        let mut owner = open(g, &s, !cold).unwrap();
        steps.push(replay(g, c, &h, &s, &mut owner, cases, cold, scaled));
        if scaled {
            let observed = neuron::run(g, c, &h, &s, cases, cold);
            if !cold {
                assert_eq!(steps[index]["actions"], observed["actions"]);
            }
            neurons.push(observed);
        }
        if !cold && index + 1 < plan.len() {
            let target = &pages[plan[index + 1]];
            let (next, p) = if scaled {
                proposal::propose(&owner, &s, c, &h, target)
            } else {
                let (raw, _, info) = head::edit(&h, target);
                (raw, info)
            };
            pending = next;
            edits.push(p);
        }
        previous = Some(owner);
    }
    for (a, b) in [(1, 3), (0, 4)] {
        for col in ["weights", "page", "actions", "drives", "trace"] {
            assert_eq!(steps[a][col], steps[b][col]);
        }
        if scaled && !cold {
            for col in ["signals", "eligibility", "actions"] {
                assert_eq!(neurons[a][col], neurons[b][col]);
            }
            for col in ["binding", "anchor"] {
                assert_ne!(neurons[a][col], neurons[b][col]);
            }
        }
        for col in ["bundle", "definition", "head", "states"] {
            assert_ne!(steps[a][col], steps[b][col]);
        }
    }
    if scaled {
        for i in 0..2 {
            assert_ne!(steps[i]["actions"], steps[i + 1]["actions"]);
        }
    }
    json!({"neurons":neurons,"versions":steps,"edits":edits,"wrong_journal_rejected":4,"wrong_live_definition_rejected":4,"single_bit_plan_rejections":crate::WIRE*8,
   "native_receipt_replays":steps.len()*cases.len(),"neuron_model_calls":if !scaled{0}else if cold{5}else{5*cases.len()},"cell_model_calls":if cold{0}else{steps.len()*cases.len()}})
}
