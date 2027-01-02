//! Host observations for the resumable HIA table owner.
//! Prediction, entropic arithmetic, clocks, cancellation and hashing retain
//! their existing implementations. Native failure never selects a Rust fallback.

use super::*;
use codex_utils_hia_native::NativeAbiError;

const WORKSPACE_BYTES: usize = 16_384;
const PREIMAGE_OFFSET: usize = 9_296;
const DIGEST_OFFSET: usize = 11_416;
const PREFIX: &[u8] = b"hepta.bellman-operator.joint-entropic-action-table.v1";
type Invoke = fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>;

#[derive(Clone, Copy)]
enum Event {
    Start,
    Checkpoint,
    Predicted(u64),
    Estimated(Digest32),
    Hashed(Digest32),
}

struct Reply {
    command: u64,
    index: u64,
    work: u64,
    detail: u64,
}

struct Session {
    source: Vec<u8>,
    frame: [u8; 128],
    workspace: Vec<u8>,
    count: u64,
}

fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(
        bytes[offset..offset + 8]
            .try_into()
            .expect("fixed wire word"),
    )
}

impl Session {
    fn new(actions: &[StableId]) -> Result<Self, JointActionTableError> {
        let count = u64::try_from(actions.len()).map_err(|_| JointActionTableError::Arithmetic)?;
        let encoded_count = if actions.len() <= MAX_ACTIONS {
            actions.len()
        } else {
            0
        };
        let mut source = vec![0; 16 + 144 * encoded_count];
        put_word(&mut source, 0, 1);
        put_word(&mut source, 8, count);
        for (index, action) in actions.iter().take(encoded_count).enumerate() {
            let key = action.as_str().as_bytes();
            if key.is_empty() || key.len() > 128 {
                return Err(JointActionTableError::NativeBoundary);
            }
            let start = 16 + 144 * index;
            put_word(&mut source, start, key.len() as u64);
            source[start + 16..start + 16 + key.len()].copy_from_slice(key);
        }
        Ok(Self {
            source,
            frame: [0; 128],
            workspace: vec![0; WORKSPACE_BYTES],
            count,
        })
    }

    fn advance(&mut self, event: Event, invoke: Invoke) -> Result<Reply, JointActionTableError> {
        self.frame.fill(0);
        put_word(&mut self.frame, 0, 1);
        let code = match event {
            Event::Start => 0,
            Event::Checkpoint => 1,
            Event::Predicted(count) => {
                put_word(&mut self.frame, 16, count);
                2
            }
            Event::Estimated(digest) => {
                self.frame[32..64].copy_from_slice(digest.as_array());
                3
            }
            Event::Hashed(digest) => {
                self.frame[32..64].copy_from_slice(digest.as_array());
                4
            }
        };
        put_word(&mut self.frame, 8, code);
        let request: [u8; 64] = self.frame[..64].try_into().expect("fixed request");
        let written = invoke(&self.source, &mut self.frame, &mut self.workspace)
            .map_err(|_| JointActionTableError::NativeBoundary)?;
        if written != 128
            || self.frame[..64] != request
            || word(&self.frame, 64) != 1
            || word(&self.frame, 104) != self.count
            || word(&self.frame, 112) != code
            || word(&self.frame, 120) != 0
        {
            return Err(JointActionTableError::NativeBoundary);
        }
        let reply = Reply {
            command: word(&self.frame, 72),
            index: word(&self.frame, 80),
            work: word(&self.frame, 88),
            detail: word(&self.frame, 96),
        };
        if !(1..=6).contains(&reply.command)
            || (reply.command <= 3 || reply.command == 5) && reply.detail != 0
        {
            return Err(JointActionTableError::NativeBoundary);
        }
        Ok(reply)
    }
}

pub(super) fn evaluate(
    model: &JointWorldModelV1,
    state: &StableId,
    actions: &[StableId],
    target: &FrozenJointEntropicTargetV1,
    control: &WorkControlV1,
    invoke: Invoke,
) -> Result<JointEntropicActionTableV1, JointActionTableError> {
    control.checkpoint(0)?;
    let mut session = Session::new(actions)?;
    let mut event = Event::Start;
    let mut predicted = 0_usize;
    let mut estimates = Vec::with_capacity(actions.len().min(MAX_ACTIONS));
    let mut pending: Option<JointEntropicEstimateV1> = None;
    let mut table_work = None;
    let mut hashed = None;
    for _ in 0..6 * MAX_ACTIONS + 4 {
        let reply = session.advance(event, invoke)?;
        match reply.command {
            1 => {
                if (pending.is_some() || hashed.is_some()) && table_work != Some(reply.work) {
                    return Err(JointActionTableError::NativeBoundary);
                }
                control.checkpoint(reply.work)?;
                if let Some(estimate) = pending.take() {
                    estimates.push(estimate);
                }
                event = Event::Checkpoint;
            }
            2 => {
                if reply.index != predicted as u64
                    || predicted >= actions.len()
                    || actions.len() > MAX_ACTIONS
                    || !estimates.is_empty()
                    || pending.is_some()
                    || hashed.is_some()
                {
                    return Err(JointActionTableError::NativeBoundary);
                }
                let prediction = predict_joint_transition(model, state, &actions[predicted])
                    .map_err(JointActionTableError::WorldModel)?;
                let count = u64::try_from(prediction.atoms.len())
                    .map_err(|_| JointActionTableError::Arithmetic)?;
                predicted += 1;
                event = Event::Predicted(count);
            }
            3 => {
                if predicted != actions.len()
                    || reply.index != estimates.len() as u64
                    || estimates.len() >= actions.len()
                    || pending.is_some()
                    || hashed.is_some()
                    || table_work.is_some_and(|work| work != reply.work)
                {
                    return Err(JointActionTableError::NativeBoundary);
                }
                table_work = Some(reply.work);
                let estimate = evaluate_joint_entropic_controlled_v1(
                    model,
                    state,
                    &actions[estimates.len()],
                    target,
                    control,
                )
                .map_err(JointActionTableError::Entropic)?;
                event = Event::Estimated(estimate.output_digest);
                pending = Some(estimate);
            }
            4 => {
                if predicted != actions.len()
                    || estimates.len() != actions.len()
                    || pending.is_some()
                    || hashed.is_some()
                    || table_work != Some(reply.work)
                    || reply.index != PREIMAGE_OFFSET as u64
                    || reply.detail != (PREFIX.len() + 16 + 32 * actions.len()) as u64
                {
                    return Err(JointActionTableError::NativeBoundary);
                }
                let preimage =
                    &session.workspace[PREIMAGE_OFFSET..PREIMAGE_OFFSET + reply.detail as usize];
                if preimage[..PREFIX.len()] != *PREFIX
                    || preimage[PREFIX.len()..PREFIX.len() + 8] != session.count.to_be_bytes()
                    || preimage[PREFIX.len() + 8..PREFIX.len() + 16] != reply.work.to_be_bytes()
                    || preimage[PREFIX.len() + 16..]
                        .chunks_exact(32)
                        .zip(&estimates)
                        .any(|(bytes, estimate)| bytes != estimate.output_digest.as_array())
                {
                    return Err(JointActionTableError::NativeBoundary);
                }
                let digest = Digest32::of_bytes(preimage);
                hashed = Some(digest);
                event = Event::Hashed(digest);
            }
            5 => {
                let Some(table_digest) = hashed else {
                    return Err(JointActionTableError::NativeBoundary);
                };
                if reply.index != session.count
                    || predicted != actions.len()
                    || estimates.len() != actions.len()
                    || pending.is_some()
                    || table_work != Some(reply.work)
                    || session.workspace[DIGEST_OFFSET..DIGEST_OFFSET + 32]
                        != *table_digest.as_array()
                {
                    return Err(JointActionTableError::NativeBoundary);
                }
                return Ok(JointEntropicActionTableV1 {
                    estimates,
                    structural_work_units: reply.work,
                    table_digest,
                    authority: AuthorityPosture::DENY_ALL,
                });
            }
            6 => {
                return Err(match reply.detail {
                    1 if matches!(event, Event::Start)
                        && actions.is_empty()
                        && reply.index == 0
                        && reply.work == 0 =>
                    {
                        JointActionTableError::EmptyActions
                    }
                    2 if matches!(event, Event::Start)
                        && actions.len() > MAX_ACTIONS
                        && reply.index == 0
                        && reply.work == 0 =>
                    {
                        JointActionTableError::ActionLimit
                    }
                    3 if matches!(event, Event::Start)
                        && reply.index < session.count
                        && reply.work == 0 =>
                    {
                        JointActionTableError::DuplicateAction(
                            actions[reply.index as usize].to_string(),
                        )
                    }
                    4 if matches!(event, Event::Predicted(_))
                        && reply.index.checked_add(1) == Some(predicted as u64) =>
                    {
                        JointActionTableError::Arithmetic
                    }
                    _ => JointActionTableError::NativeBoundary,
                });
            }
            _ => return Err(JointActionTableError::NativeBoundary),
        }
    }
    Err(JointActionTableError::NativeBoundary)
}
