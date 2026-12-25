//! Optional held-out replay. Only the prior 32 observations are visible to
//! the journal and training fit. Subsequent labels go to the scorer only.
use super::*;
use crate::CellTemporalForecastNativeV1;
use crate::CellTemporalReadoutNativeV1;
use crate::CellTemporalReadoutV1;
use pretty_assertions::assert_eq;

pub(super) const PANEL: &str = "HEPTA_TEST_READOUT_PANEL";
const VALIDATION: usize = 32;

pub(super) fn cases(endpoint: bool) -> (u16, u16) {
    let Some(value) = std::env::var_os(PANEL) else {
        return (0, if endpoint { 24 } else { 1 });
    };
    assert!(endpoint);
    let value = checked(value.to_str().ok_or("range"));
    let (first, count) = checked(value.split_once(',').ok_or("range"));
    let first: u16 = checked(first.parse());
    let count: u16 = checked(count.parse());
    assert!(first < 773 && (1..=24).contains(&count) && first + count <= 773);
    (first, count)
}

struct Peer {
    stream: UnixStream,
    credit: CreditPeer,
    image: Digest32,
}

impl CellTemporalForecastNativeV1 for Peer {
    fn library_digest(&self) -> Digest32 {
        self.credit.library_digest()
    }
    fn invoke(&mut self, source: &[u8], output: &mut [u8; 80]) -> Result<u64, CellExecutionError> {
        self.credit.invoke(source, output)
    }
}

impl CellTemporalReadoutNativeV1 for Peer {
    fn readout_library_digest(&self) -> Digest32 {
        self.image
    }
    fn readout(&mut self, operands: [u64; 5]) -> Result<u64, CellExecutionError> {
        let mut payload = [0_u8; 41];
        payload[0] = b'D';
        for (v, entry) in operands.iter().zip(payload[1..].chunks_exact_mut(8)) {
            entry.copy_from_slice(&v.to_le_bytes());
        }
        let mut output = [0; 8];
        self.stream
            .write_all(&payload)
            .and_then(|()| self.stream.read_exact(&mut output))
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        Ok(u64::from_le_bytes(output))
    }
}

impl Peer {
    fn open(stream: UnixStream) -> Self {
        let credit = checked(CreditPeer::from_channel(checked(stream.try_clone()), b'C'));
        let mut stream = stream;
        let mut image = [0; 32];
        checked(stream.read_exact(&mut image));
        Self {
            stream,
            credit,
            image: Digest32::from_array(image),
        }
    }

    fn send(&mut self, payload: &[u8]) {
        checked(self.stream.write_all(payload));
    }

    fn number(&mut self) -> i64 {
        let mut v = [0; 8];
        checked(self.stream.read_exact(&mut v));
        let value = i64::from_le_bytes(v);
        assert!((-(1_i64 << 42)..=(1_i64 << 42)).contains(&value));
        value
    }

    fn report(&mut self, fit: &CellTemporalReadoutV1) {
        self.send(b"F");
        self.send(&fit.rate_q12().to_le_bytes());
        self.send(&fit.evaluated_rates().to_le_bytes());
        let (a, b) = fit.training_loss_q48();
        self.send(&a.to_le_bytes());
        self.send(&b.to_le_bytes());
        self.send(fit.credit().causal_training_digest.as_array());
        self.send(fit.digest().as_array());
    }
}

struct Evaluation {
    peer: Peer,
    raw: i64,
    old: i64,
}

impl Evaluation {
    fn offer(&mut self) -> [i64; 4] {
        self.peer.send(b"V");
        [
            0,
            self.peer.number(),
            self.peer.number(),
            self.peer.number(),
        ]
    }

    fn propose(&mut self, fit: &CellTemporalReadoutV1) -> i64 {
        checked(fit.correction_native_q24(self.raw.clamp(-8 * Q, 8 * Q), self.old, &mut self.peer))
    }

    fn submit(&mut self, prediction: i64) -> i64 {
        self.peer.send(b"P");
        self.peer.send(&prediction.to_le_bytes());
        let next = self.peer.number();
        let observed = next - self.raw;
        let x = self.raw.clamp(-8 * Q, 8 * Q);
        let expected = (self.old + x) / 2;
        self.peer.send(b"T");
        for value in [self.old, x, 10, 10] {
            self.peer.send(&value.to_le_bytes());
        }
        self.old = self.peer.number();
        assert_eq!(self.old, expected);
        self.raw = next;
        observed
    }

    fn choose(&mut self, fit: &CellTemporalReadoutV1) -> usize {
        let mut losses = [0_u128; 5];
        for _ in 0..VALIDATION {
            let [a, b, c, d] = self.offer();
            let candidate = self.propose(fit);
            let observed = self.submit(candidate);
            for (acc, value) in losses.iter_mut().zip([a, b, c, d, candidate]) {
                *acc += u128::from((observed - value).unsigned_abs()).pow(2);
            }
        }
        let best = checked((0..4).min_by_key(|&i| losses[i]).ok_or("no branch"));
        let chosen = if losses[4] < losses[best] && 20 * losses[4] <= 19 * losses[best] {
            4
        } else {
            best
        };
        self.peer.send(&[b'S', best as u8, chosen as u8]);
        for cost in losses {
            self.peer.send(&cost.to_le_bytes());
        }
        chosen
    }

    fn heldout(&mut self, fit: &CellTemporalReadoutV1, selected: usize, horizon: usize) {
        let mut total = 0_u128;
        for _ in 0..horizon {
            let arms = self.offer();
            let action = if selected == 4 {
                self.propose(fit)
            } else {
                arms[selected]
            };
            let observed = self.submit(action);
            total += u128::from((observed - action).unsigned_abs()).pow(2);
        }
        self.peer.send(b"E");
        self.peer.send(&total.to_le_bytes());
        let mut ack = [0];
        checked(self.peer.stream.read_exact(&mut ack));
        assert_eq!(ack, *b"Y");
    }
}

pub(super) struct Panel<'a> {
    pub(super) batch: &'a [&'a CellStepInputV1],
    pub(super) plan: CellTemporalForecastPlanV1,
    pub(super) reference: &'a CellTemporalReadoutV1,
    pub(super) features: &'a [i64],
    pub(super) index: u16,
}

pub(super) fn play(journal: &mut Journal, channel: &UnixStream, run: Panel<'_>) {
    let mut peer = Peer::open(checked(channel.try_clone()));
    let fit = checked(journal.fit_temporal_readout_native(run.batch, run.plan, &mut peer));
    assert_eq!(&fit, run.reference);
    peer.report(&fit);
    let raw = peer.number();
    assert_eq!(raw.clamp(-8 * Q, 8 * Q), run.features[0]);
    let mut evaluation = Evaluation {
        peer,
        raw,
        old: run.features[1],
    };
    let selected = evaluation.choose(&fit);
    let again = checked(journal.fit_temporal_readout(run.batch, run.plan));
    assert_eq!(again, fit);
    // The numerical host gives no authority to write a generation.
    let horizon = if run.index < 414 { 48 } else { 13 };
    evaluation.heldout(&again, selected, horizon);
}
