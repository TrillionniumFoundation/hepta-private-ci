//! Real typed test owner, projected features only. The oracle is independent.
use super::*;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;
use std::path::Path;
use std::time::Instant;
const U: i64 = 1 << 20;
const WIDTH: usize = 11;
const INPUT: usize = 256;
const FRAMES: usize = 360 * 4;

struct SpeechEncoder;
impl CellInputEncoderV1<HcsnEventConfigV1> for SpeechEncoder {
    fn encode(
        &self,
        req: &CellEncodingRequestV1<'_, HcsnEventConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if req.observation.len() != INPUT * 4 {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut y = Vec::with_capacity(INPUT);
        for word in req.observation.chunks_exact(4) {
            let v = i64::from(u32::from_le_bytes(checked(word.try_into())));
            if !(0..=2 * U).contains(&v) {
                return Err(CellExecutionError::InvalidInput);
            }
            y.push((v - U) * 16);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: req.encoder_digest,
            feature_vector_q24: y,
            consumed_bytes: req.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn distances(x: &[i64], head: &[i64]) -> Result<[i64; 40], NeuronModelError> {
    if x.len() != INPUT
        || head.len() != 40 * INPUT
        || x.iter().any(|v| !(-Q..=Q).contains(v) || v % 16 != 0)
        || head.iter().any(|v| !(0..=12 * U).contains(v))
    {
        return Err(NeuronModelError::Rejected);
    }
    let mut ds = [0; 40];
    for (j, row) in head.chunks_exact(INPUT).enumerate() {
        // Each squared term <= (12*2^20)^2 and total < 2^56.
        ds[j] = row
            .iter()
            .zip(x)
            .map(|(w, v)| {
                let delta = 6 * (v / 16 + U) - w;
                delta * delta
            })
            .sum();
    }
    Ok(ds)
}

fn margins(ds: [i64; 40]) -> [i64; WIDTH] {
    let mut best = [i64::MAX; 10];
    for (j, v) in ds.into_iter().enumerate() {
        best[j / 4] = best[j / 4].min(v);
    }
    let mut y = [0; WIDTH];
    for (j, own) in best.iter().enumerate() {
        let mut other = i64::MAX;
        for (i, &z) in best.iter().enumerate() {
            if i != j {
                other = other.min(z);
            }
        }
        // Independent i128 rational vs the reduced HIA quotient.
        let d = i128::from(other - own);
        let denom = i128::from(6 * U).pow(2);
        let scale = i128::from(8 * Q);
        let a = ((d.abs() * scale + denom / 2) / denom).min(scale);
        y[j] = (a * d.signum()) as i64;
    }
    y
}

struct ReaderPort {
    head: Vec<i64>,
    rows: Vec<[i64; 40]>,
    cfg: NeuronRuntimeConfigV1,
    last: [i64; WIDTH],
    micros: Vec<u64>,
}
impl NeuronInferenceControlPort for ReaderPort {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let t = Instant::now();
        let c = &self.cfg;
        if r.model_id != c.model_id
            || r.encoder_digest != c.encoder_digest
            || r.head_digest != c.head_digest
            || r.weights_digest != c.weights_digest
            || r.expected_output_width as usize != WIDTH
        {
            return Err(NeuronModelError::Rejected);
        }
        let ds = distances(&r.feature_vector_q24, &self.head)?;
        self.rows.push(ds);
        self.last = margins(ds);
        let us = t.elapsed().as_nanos().div_ceil(1000).max(1) as u64;
        self.micros.push(us);
        build_neuron_feature_receipt_v1(
            r,
            NeuronModelRuntimeTupleV1 {
                model_id: c.model_id.clone(),
                model_manifest_digest: c.model_manifest_digest,
                weights_digest: c.weights_digest,
                tokenizer_digest: c.tokenizer_digest,
                preprocessor_digest: c.preprocessor_digest,
                quantization_digest: c.quantization_digest,
                runtime_digest: c.runtime_digest,
                device_digest: c.device_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: c.encoder_digest,
                head_digest: c.head_digest,
                drive_q24: self.last.to_vec(),
                prediction_q24: vec![0; WIDTH],
                queue_age_micros: 0,
                latency_micros: us,
                // Numerical payload accounting only, not process RSS.
                observed_memory_bytes: (self.head.len() * 8) as u64,
                transient_allocation_bytes: ((40 + 10 + 3 * WIDTH) * 8) as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

use crate::hcsn_role_editor::{self as guard, HostPolicy, Ticket};
use codex_hepta_types::Generation;
use std::fs;
use std::io::Write;
type JournalOwner = CellOwnerJournalV1<FileAnchorWitnessStore, guard::Bound>;
const BANK_SIZE: usize = 40 * INPUT * 8;
const SIX: usize = 6 * INPUT * 8;

fn config(bank: &[u8], source: &[u8], mode: CellUpdateModeV1) -> (guard::Definition, ReaderPort) {
    let physical_digest = Digest32::from_array(checked(source.try_into()));
    let mut identity = b"spoken.v1.projection.q20.centroids6.margin8.dt91.dt135".to_vec();
    identity.extend_from_slice(source);
    identity.extend_from_slice(Digest32::of_bytes(bank).as_array());
    let mut base = definition_event();
    base.bundle_digest = Digest32::of_bytes(&identity);
    base.state_schema_digest = d("HCSN.dual.clock.eleven.width.eight.words.q30");
    base.max_input_bytes = 1024;
    base.max_resident_bytes = 1 << 20;
    base.native.model_digest = Digest32::of_bytes(bank);
    base.native.width = WIDTH;
    base.native.normalization_digest = d("two.dct8.unit.q20.shifted");
    base.runtime.model_manifest_digest = base.bundle_digest;
    base.runtime.weights_digest = physical_digest;
    base.runtime.head_digest = base.native.model_digest;
    base.runtime.native_config_digest = checked(base.native.digest());
    base.runtime.encoder_digest = d("perception.dct8x16.x2.leu32.q20");
    base.runtime.normalization_digest = base.native.normalization_digest;
    base.runtime.input_feature_dimension = INPUT;
    base.runtime.state_width = WIDTH;
    base.runtime.resource_envelope.p95_latency_micros = 250_000;
    base.runtime.resource_envelope.p99_latency_micros = 1_000_000;
    base.candidates = (0..WIDTH)
        .map(|j| CellCandidateV1 {
            candidate_id: if j == 10 {
                id("abstain")
            } else {
                id(&format!("digit-{j}"))
            },
            activation_index: j,
            kind: if j == 10 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    let model = ReaderPort {
        rows: Vec::new(),
        head: bank
            .chunks_exact(8)
            .map(|b| i64::from_le_bytes(checked(b.try_into())))
            .collect(),
        cfg: base.runtime.clone(),
        last: [0; WIDTH],
        micros: Vec::with_capacity(FRAMES),
    };
    let (mut role, profile) =
        super::super::super::roles::describe(&base, CellRoleV1::Representation);
    role.capability_profile.update_mode = mode;
    let cfg = checked(base.bind_role(CellFamilyV1::Perception, &scope("run1"), role, profile));

    (cfg, model)
}

fn advance(
    owner: &mut JournalOwner,
    def: &guard::Definition,
    model: &mut ReaderPort,
    feature: &[u8],
    k: usize,
) -> u8 {
    let now = (k % 4 + 1) as u64 * 2_000_000;
    let mut input = request(&format!("obs-{k}"), now, 0);
    input.deadline_micros = now + 1_000_000;
    input.observation = feature.to_vec();
    input.candidates = def
        .candidates
        .iter()
        .map(|c| CellCandidateMaskV1 {
            candidate_id: c.candidate_id.clone(),
            allowed: true,
        })
        .collect();
    let receipt = commit(owner, def, &CellRoleEncoderV1(&SpeechEncoder), model, input);
    assert!(!receipt.deadline_exceeded);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.cost.consumed_input_bytes, 1024);
    assert_eq!(receipt.cost.checkpoint_bytes, 600);
    def.candidates
        .iter()
        .position(|c| c.candidate_id == receipt.selected_candidate)
        .unwrap_or_else(|| panic!("choice")) as u8
}

struct Trace {
    choices: Vec<u8>,
    rows: Vec<[i64; 40]>,
    state_words: Vec<u32>,
    drives: Vec<i64>,
}
impl Trace {
    fn digest(&self) -> Digest32 {
        let wire: Vec<u8> = self
            .rows
            .iter()
            .flatten()
            .flat_map(|x| x.to_le_bytes())
            .collect();
        Digest32::of_bytes(&wire)
    }
}

fn control(bank: &[u8], stream: &[u8], inputs: &[u8]) -> Trace {
    let (cfg, mut model) = config(bank, stream, CellUpdateModeV1::InferenceOnly);
    let mut choices = Vec::new();
    let mut state_words = Vec::new();
    let mut drives = Vec::new();
    for chunk in 0..360 {
        let fixture = Fixture::new();
        let mut owner = checked(open_typed(&fixture, cfg.clone()));
        for j in 0..4 {
            let k = chunk * 4 + j;
            choices.push(advance(
                &mut owner,
                &cfg,
                &mut model,
                &inputs[1024 * k..1024 * (k + 1)],
                k,
            ));
            let snap = checked(owner.snapshot(&scope("run1")));
            let state = snap
                .checkpoint
                .as_ref()
                .unwrap_or_else(|| panic!("checkpoint"));
            assert_eq!(state.sequence(), (j + 1) as u64);
            for channel in state.state_q30() {
                state_words.extend_from_slice(channel);
            }
            drives.extend_from_slice(&model.last);
            if j % 2 == 1 {
                drop(owner);
                let prior = checked(fs::read(fixture.0.join(JOURNAL_FILE)));
                let witness = checked(fs::read(fixture.0.join("witness")));
                owner = checked(open_typed(&fixture, cfg.clone()));
                assert!(prior == checked(fs::read(fixture.0.join(JOURNAL_FILE))));
                assert!(witness == checked(fs::read(fixture.0.join("witness"))));
                assert!(snap == checked(owner.snapshot(&scope("run1"))));
            }
        }
    }
    assert_eq!(model.rows.len(), 1440);
    assert_eq!(state_words.len(), 1440 * 11 * 8);
    assert_eq!(drives.len(), 1440 * 11);
    Trace {
        choices,
        rows: model.rows,
        state_words,
        drives,
    }
}
fn policy(cfg: &guard::Definition) -> HostPolicy {
    HostPolicy {
        family: CellFamilyV1::Perception,
        role: CellRoleV1::Representation,
        mode: cfg.native.role().capability_profile.update_mode,
        principal: scope("run1").principal_digest,
        module: id("proposal"),
        role_definition: checked(cfg.semantic_digest()),
    }
}
fn update(def: &guard::Definition, packet: Digest32) -> CellUpdateRequestV1 {
    let name = "spoken.prototype.row00";
    let mut m = b"hepta.cell.trainable-mask.v1".to_vec();
    m.extend_from_slice(&(name.len() as u32).to_be_bytes());
    m.extend_from_slice(name.as_bytes());
    CellUpdateRequestV1 {
        proposal_id: id("support-delete-one"),
        scope: scope("run1"),
        base_bundle_digest: def.bundle_digest,
        source_frontier: d("frontier"),
        dataset_digest: packet,
        dataset_bytes: SIX as u64,
        credit_profile_digest: d("spoken.leave.slot0.round6over5.v1"),
        trainable_mask_digest: Digest32::of_bytes(&m),
        trainable_parameters: vec![id(name)],
        from_generation: def.runtime.generation,
        candidate_generation: checked(Generation::new(def.runtime.generation.get() + 1)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: SIX as u64,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 512 * 1024 * 1024,
        },
    }
}

fn probe(
    tag: &str,
    kind: &str,
    dir: &Path,
    parent: &[u8],
    source: &[u8],
    support_digest: Digest32,
    feature: &[u8],
) -> Option<Vec<u8>> {
    let mode = match kind {
        "forbidden" => CellUpdateModeV1::InferenceOnly,
        "other-mode" => CellUpdateModeV1::OnlineConstrained,
        _ => CellUpdateModeV1::BatchCandidate,
    };
    let (cfg, mut model) = config(parent, source, mode);
    let mut host = policy(&cfg);
    let fixture = Fixture::new();
    let mut owner = checked(open_typed(&fixture, cfg.clone()));
    advance(&mut owner, &cfg, &mut model, feature, 0);
    let mut req = update(&cfg, support_digest);
    if kind == "cost" {
        req.budget.maximum_working_bytes = (BANK_SIZE + SIX) as u64;
    }
    if kind == "wrong-owner" {
        host.module = id("observer");
    }
    if kind == "off-mask" {
        req.trainable_parameters[0] = id("spoken.prototype.row01");
    }
    let ticket = Ticket::bind(&cfg, &owner, host, &req);
    if kind == "stale" {
        assert!(ticket.is_ok());
        advance(&mut owner, &cfg, &mut model, feature, 1);
    }
    if kind == "wrong-job" {
        req.proposal_id = id("different");
    }
    let prior = checked(owner.snapshot(&scope("run1")));
    let journal = checked(fs::read(fixture.0.join(JOURNAL_FILE)));
    let witness = checked(fs::read(fixture.0.join("witness")));
    drop(owner);
    let cold = checked(open_typed(&fixture, cfg.clone()));
    let mut header = [0_u8; 56];
    header[..32].copy_from_slice(support_digest.as_array());
    header[32..].copy_from_slice(b"hcsn.speech.row0.6to5.v1");
    let mut calls = guard::Calls::default();
    let mut reads = 0;
    let outcome = ticket.and_then(|t| {
        guard::propose_bound(
            &cfg,
            &cold,
            t,
            &req,
            &header,
            || {
                reads += 1;
                let mut b = checked(fs::read(dir.join("head.bin")));
                let mut s = checked(fs::read(dir.join("support.bin")));
                if kind == "bad-support" {
                    s[0] ^= 1;
                }
                if kind == "bad-bank" {
                    b[0] ^= 1;
                }
                b.extend_from_slice(&s);
                Ok(b)
            },
            &mut calls,
        )
    });
    let dims = (
        calls.learner,
        reads,
        calls.parent_load,
        calls.external_start,
        calls.candidate_return,
    );
    let result = match kind {
        "candidate" => {
            let detached = checked(outcome).unwrap_or_else(|| panic!("missing candidate"));
            assert_eq!(dims, (1, 1, 1, 1, 1));
            assert_eq!(detached.candidate.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(
                detached.candidate.candidate_generation,
                req.candidate_generation
            );
            assert_eq!(
                detached.candidate.candidate_artifact_digest,
                Digest32::of_bytes(&detached.bytes)
            );
            assert_eq!(
                detached.candidate.changed_parameters,
                req.trainable_parameters
            );
            assert!(detached.bytes[2048..] == parent[2048..]);
            assert!(detached.bytes[..2048] != parent[..2048]);
            Some(detached.bytes)
        }
        "bad-bank" | "bad-support" => {
            assert!(outcome.is_err());
            assert_eq!(dims, (1, 1, 1, 0, 0));
            None
        }
        "cost" => {
            assert!(matches!(outcome, Err(CellExecutionError::InvalidInput)));
            assert_eq!(dims, (1, 1, 1, 1, 0));
            None
        }
        _ => {
            assert!(outcome.is_err());
            assert_eq!(dims, (0, 0, 0, 0, 0));
            None
        }
    };
    assert!(checked(cold.snapshot(&scope("run1"))) == prior);
    drop(cold);
    let after = checked(open_typed(&fixture, cfg));
    assert!(checked(after.snapshot(&scope("run1"))) == prior);
    assert!(checked(fs::read(fixture.0.join(JOURNAL_FILE))) == journal);
    assert!(checked(fs::read(fixture.0.join("witness"))) == witness);
    checked(writeln!(
        std::io::stderr().lock(),
        "SPKCALL,{tag},{kind},{},{},{},{},{}",
        dims.0,
        dims.1,
        dims.2,
        dims.3,
        dims.4
    ));
    result
}

fn first_index(ds: &[i64; 40]) -> usize {
    ds.iter()
        .enumerate()
        .min_by_key(|&(_, v)| *v)
        .unwrap_or_else(|| panic!("empty"))
        .0
}
fn replace_row(path: &Path, row: &[u8]) {
    assert_eq!(row.len(), 2048);
    let mut f = checked(fs::OpenOptions::new().write(true).open(path));
    checked(f.write_all(row));
    checked(f.sync_all());
}
fn run(tag: &str, head: &str, stream: &str, inputs_hash: &str, decision_hash: &str) {
    let dir = Path::new(&checked(std::env::var("HCSN_PRIVATE_SPOKEN"))).join(tag);
    let parent = checked(fs::read(dir.join("head.bin")));
    let source = checked(fs::read(dir.join("stream.bin")));
    assert_eq!(parent.len(), BANK_SIZE);
    assert_eq!(Digest32::of_bytes(&parent).to_string(), head);
    assert_eq!(
        Digest32::from_array(checked(source.as_slice().try_into())).to_string(),
        stream
    );
    let digest = Digest32::from_array(checked(
        checked(fs::read(dir.join("packet.digest"))).try_into(),
    ));
    // Prime the immutable owner using a support-only centroid outside the edited row.
    // No evaluation feature, support packet or test label goes to this step.
    let feature: Vec<u8> = parent[2048..4096]
        .chunks_exact(8)
        .flat_map(|word| {
            let sum = i64::from_le_bytes(checked(word.try_into()));
            (((sum + 3) / 6) as u32).to_le_bytes()
        })
        .collect();
    for kind in [
        "forbidden",
        "other-mode",
        "wrong-owner",
        "off-mask",
        "wrong-job",
        "stale",
        "bad-support",
        "bad-bank",
        "cost",
    ] {
        assert!(probe(tag, kind, &dir, &parent, &source, digest, &feature).is_none());
    }
    let child = probe(tag, "candidate", &dir, &parent, &source, digest, &feature)
        .unwrap_or_else(|| panic!("detached"));
    let fixture = Fixture::new();
    let path = fixture.0.join("scratch.bin");
    {
        let mut f = checked(
            fs::OpenOptions::new()
                .create_new(true)
                .write(true)
                .open(&path),
        );
        checked(f.write_all(&parent));
        checked(f.sync_all());
    }
    let inputs = checked(fs::read(dir.join("inputs.bin")));
    assert_eq!(inputs.len(), FRAMES * 1024);
    assert_eq!(Digest32::of_bytes(&inputs).to_string(), inputs_hash);
    let baseline = control(&checked(fs::read(&path)), &source, &inputs);
    assert_eq!(
        Digest32::of_bytes(&baseline.choices).to_string(),
        decision_hash
    );
    replace_row(&path, &child[..2048]);
    let edited = checked(fs::read(&path));
    assert!(edited == child);
    let altered = control(&edited, &source, &inputs);
    replace_row(&path, &parent[..2048]);
    let restored = checked(fs::read(&path));
    assert!(restored == parent && parent == checked(fs::read(dir.join("head.bin"))));
    let back = control(&restored, &source, &inputs);
    assert!(baseline.rows == back.rows && baseline.choices == back.choices);
    assert!(baseline.drives == back.drives && baseline.state_words == back.state_words);
    let words = parent
        .chunks_exact(8)
        .zip(edited.chunks_exact(8))
        .filter(|(a, b)| a != b)
        .count();
    let mut protected = 0;
    let mut effect = 0;
    let mut nearest = 0;
    let mut class = 0;
    let mut terminal = 0;
    for (k, (a, b)) in baseline.rows.iter().zip(&altered.rows).enumerate() {
        assert!(a[1..] == b[1..]);
        protected += a.len() - 1;
        effect += usize::from(a[0] != b[0]);
        let left = first_index(a);
        let right = first_index(b);
        nearest += usize::from(left != right);
        class += usize::from(left / 4 != right / 4);
        terminal += usize::from(k % 4 == 3 && left / 4 != right / 4);
    }
    assert!(effect > 0 && words > 0 && words <= 256);
    let choices = baseline
        .choices
        .iter()
        .zip(&altered.choices)
        .filter(|(a, b)| a != b)
        .count();
    let final_choices = baseline
        .choices
        .iter()
        .zip(&altered.choices)
        .enumerate()
        .filter(|(k, (a, b))| k % 4 == 3 && a != b)
        .count();
    let drive_changes = baseline
        .drives
        .iter()
        .zip(&altered.drives)
        .filter(|(a, b)| a != b)
        .count();
    let state_changes = baseline
        .state_words
        .iter()
        .zip(&altered.state_words)
        .filter(|(a, b)| a != b)
        .count();
    checked(writeln!(
        std::io::stderr().lock(),
        "SPKROW,{tag},{head},{},{},{},{},{},{words},{effect},{protected},{nearest},{class},{terminal},{choices},{final_choices},{drive_changes},{state_changes}",
        Digest32::of_bytes(&edited),
        Digest32::of_bytes(&restored),
        baseline.digest(),
        altered.digest(),
        back.digest()
    ));
}

#[test]
fn spoken_case_0() {
    run(
        "0.1B",
        "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a",
        "6cc258c2c832b4e532a500f61f9a348cd031d35d065eac8dc084ff26e66d0f03",
    );
}

#[test]
fn spoken_case_1() {
    run(
        "0.5B",
        "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8",
        "f06b9b33027ed1465924a511ee4cd886e774fa4c55d8996fbc8e3dfddf121250",
    );
}

#[test]
fn spoken_case_2() {
    run(
        "1B",
        "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2",
        "341d14c5f99844ce21d12f961f7e53fe1c321668082a5ccfc1eb556cc9d0862b",
    );
}
