//! Local mock-MMS policy only. It never holds any production tool or external account.
#![forbid(unsafe_code)]

use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error;
use std::io::Read;
use std::io::Write;

const Q: i64 = 1 << 24;
const INPUT: usize = 18;
const WIDTH: usize = INPUT + INPUT * INPUT;
const ACTIONS: usize = 9;
const PADDED: usize = 45;
type Live = [u8; 21];
type Fallible<T> = Result<T, Box<dyn Error>>;

/// Convert the observed literal activations to directed unlike pairs.
struct Pairs;

impl SharedEncoderDriver for Pairs {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let d = &request.input_features_q24[..INPUT];
        let mut features = Vec::with_capacity(WIDTH);
        features.extend_from_slice(d);
        for &x in d {
            for &y in d {
                features.push(x * (Q - y) / Q);
            }
        }
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

struct Model {
    head: CellHeadV1,
    config: SparseConfig,
}

impl Model {
    fn build(live: &Live, generation: Generation) -> Fallible<Self> {
        let config = SparseConfig {
            model_digest: Digest32::of_bytes(b"local-mms-dictionary-v1"),
            normalization_digest: Digest32::of_bytes(b"nine-active-padded-45"),
            generation,
            width: PADDED,
            top_k: 9,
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
        let mut binding = b"literal-pairs-342-v1".to_vec();
        binding.extend_from_slice(config.digest()?.as_array());
        let encoder = Digest32::of_bytes(&binding);
        let id = StableId::new("local-mms-candidate-readout")?;
        let mut weights = vec![0; WIDTH * (ACTIONS + 2)];
        let bias = vec![0; ACTIONS + 2];
        for a in 0..ACTIONS {
            let present = |i: usize| {
                let pos = a * INPUT + i;
                live[pos / 8] & (128 >> (pos % 8)) != 0
            };
            if !(0..INPUT).any(present) {
                return Err("empty action row".into());
            }
            for i in (0..INPUT).filter(|&i| present(i)) {
                weights[a * WIDTH + i] = Q / 32;
                for j in (0..INPUT).filter(|&j| present(j)) {
                    weights[(ACTIONS + 1) * WIDTH + INPUT + i * INPUT + j] += Q / 1024;
                }
            }
        }
        let threshold = 0;
        let digest = canonical_cell_head_digest_v1(
            &id, generation, encoder, WIDTH, ACTIONS, &weights, &bias, threshold,
        );
        let head = CellHeadV1::new(
            id, generation, encoder, digest, WIDTH, ACTIONS, weights, bias, threshold,
        )?;
        Ok(Self { head, config })
    }

    fn infer(&self, x: u8) -> Fallible<i16> {
        let mut drive = vec![0; PADDED];
        drive[1] = Q;
        for i in 0..8 {
            drive[2 + i] = if x & (1 << i) != 0 { Q } else { 0 };
            drive[10 + i] = Q - drive[2 + i];
        }
        let scope = Digest32::of_bytes(b"offline-mms-proposal-v1");
        let tick = SparseTick {
            scope_digest: scope,
            objective_digest: self.config.model_digest,
            ndu_digest: Digest32::of_bytes(b"answer-literals"),
            body_digest: scope,
            input_digest: canonical_shared_encoder_input_digest_v1(&drive),
            sequence: 1,
            monotonic_micros: 1,
            drive_q24: drive,
            prediction_q24: vec![0; PADDED],
        };
        let (checkpoint, signal) = sparse_tick(&self.config, &tick, None)?;
        if signal.authority != AuthorityPosture::DENY_ALL
            || signal.config_digest != self.config.digest()?
            || signal.checkpoint_after != checkpoint.digest()
            || signal.activation_q24 != tick.drive_q24
            || signal.activation_q24.iter().filter(|&&v| v == Q).count() != 9
        {
            return Err("sparse signal".into());
        }
        let encoder = self.head.encoder_digest();
        let generation = self.head.generation();
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new("single-local-simulation")?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&signal.activation_q24),
            input_features_q24: signal.activation_q24,
        };
        let mut owner = SharedEncoderOwnerV1::new(encoder, generation, Pairs)?;
        let batch = owner.encode_for_cells(&request, std::slice::from_ref(self.head.cell_id()))?;
        if batch
            .feature_vector_q24()
            .iter()
            .filter(|&&v| v == Q)
            .count()
            != 90
        {
            return Err("literal expansion".into());
        }
        let out = self.head.evaluate(&batch)?;
        if out.head_digest != self.head.head_digest() {
            return Err("head binding".into());
        }
        if out.abstain {
            return Ok(-1);
        }
        let mut answer = 0;
        for (j, &score) in out.action_logits_q24.iter().enumerate() {
            if score > 0 {
                answer |= 1 << j;
            }
        }
        Ok(answer)
    }
}

#[derive(Default)]
struct Owner {
    enrolled: bool,
    generation: u64,
    prefixes: [Option<Live>; 2],
    model: Option<Model>,
    pending: Option<Vec<i16>>,
}

impl Owner {
    fn enroll(&mut self, snapshots: [Live; 3]) -> Fallible<()> {
        if self.enrolled {
            return Err("single enrollment per study process".into());
        }
        let [left, right, joint] = snapshots;
        if (0..21).any(|i| joint[i] & !(left[i] & right[i]) != 0) {
            return Err("joint is not a refinement".into());
        }
        self.enrolled = true;
        self.generation = 1;
        self.prefixes = [Some(left), Some(right)];
        self.model = Some(Model::build(&joint, Generation::new(self.generation)?)?);
        Ok(())
    }

    fn withdraw(&mut self, code: u8) -> Fallible<()> {
        self.pending = None;
        self.model = None;
        self.generation += 1;
        match code {
            b'A' => self.prefixes[0] = None,
            b'B' => self.prefixes[1] = None,
            b'X' => self.prefixes = [None, None],
            _ => return Err("unknown withdrawal".into()),
        }
        if let Some(live) = self.prefixes.iter().flatten().next() {
            self.model = Some(Model::build(live, Generation::new(self.generation)?)?);
        }
        Ok(())
    }
}

fn main() -> Fallible<()> {
    let mut reader = std::io::stdin().lock();
    let mut writer = std::io::stdout().lock();
    let mut owner = Owner::default();
    let mut code = [0; 1];
    while reader.read(&mut code)? == 1 {
        let mut reply = vec![1_u8];
        match code[0] {
            b'M' => {
                let mut data = [[0; 21]; 3];
                for snapshot in &mut data {
                    reader.read_exact(snapshot)?;
                }
                owner.enroll(data)?;
            }
            b'A' | b'B' | b'X' if owner.enrolled => owner.withdraw(code[0])?,
            b'P' => {
                let mut count = [0; 2];
                reader.read_exact(&mut count)?;
                let n = usize::from(u16::from_le_bytes(count));
                if !(1..=256).contains(&n) || owner.pending.is_some() {
                    return Err("one bounded pending batch".into());
                }
                let mut answers = vec![0; n];
                reader.read_exact(&mut answers)?;
                if let Some(model) = &owner.model {
                    owner.pending = Some(
                        answers
                            .into_iter()
                            .map(|x| model.infer(x))
                            .collect::<Fallible<_>>()?,
                    );
                } else {
                    reply[0] = 0;
                }
            }
            b'T' => {
                if let Some(actions) = owner.pending.take() {
                    for value in actions {
                        reply.extend_from_slice(&value.to_le_bytes());
                    }
                } else {
                    reply[0] = 0;
                }
            }
            _ => return Err("unknown state or operation".into()),
        }
        writer.write_all(&reply)?;
        writer.flush()?;
    }
    Ok(())
}
