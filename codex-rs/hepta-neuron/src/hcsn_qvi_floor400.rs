//! One affine Rust carry, an external scalar quote, and paid selected dynamics.
use crate::HcsnQviBoundaryPairedOutputV2;
use crate::hcsn_qvi;
use crate::hcsn_qvi_boundary_output::BoundaryCursor;
use crate::hcsn_qvi_floor400_contract::*;
use crate::hcsn_qvi_floor400_ledger::HcsnQviFloor400CallLedgerV1;
use crate::hcsn_qvi_floor400_model::HcsnQviFloor400ModelV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[derive(Clone, Debug)]
pub struct HcsnQviFloor400ChallengeV1 {
    pub digest: Digest32,
    pub session_identity: Digest32,
    pub request_digest: Digest32,
    pub output_digest: Digest32,
    pub floor_digest: Digest32,
    pub observation_digest: Digest32,
    pub state_digest: Digest32,
    pub generation: usize,
    pub pre_controller_remaining: usize,
    pub input_code: u8,
    pub state: hcsn_qvi::State,
    pub calls: HcsnQviFloor400CallLedgerV1,
}

#[derive(Clone, Debug)]
pub struct HcsnQviFloor400VisitV1 {
    pub challenge: HcsnQviFloor400ChallengeV1,
    pub returned_word: u32,
    pub reply_accepted: bool,
    pub action: u8,
    pub probability_plus: Option<f64>,
    pub sign: Option<i8>,
    pub quote_reconciled: bool,
}

#[derive(Clone, Debug)]
pub struct HcsnQviFloor400FailureV1 {
    pub reason: HcsnQviFloor400ErrorV1,
    pub calls: HcsnQviFloor400CallLedgerV1,
    pub committed_ticks: usize,
    pub last_committed_state: Option<hcsn_qvi::State>,
    pub visits: Vec<HcsnQviFloor400VisitV1>,
}

impl std::fmt::Display for HcsnQviFloor400FailureV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "Floor400 failed: {:?}; charged={}",
            self.reason,
            self.calls.attempted_units()
        )
    }
}
impl std::error::Error for HcsnQviFloor400FailureV1 {}

/// No Clone, public state setter, caller route, rewind or second finish exists.
#[must_use]
pub struct HcsnQviFloor400V1<'model> {
    owner: &'model HcsnQviFloor400ModelV1,
    cursor: BoundaryCursor<'model>,
    request: HcsnQviFloor400RequestV1,
    session_identity: Digest32,
    initial_state: hcsn_qvi::State,
    calls: HcsnQviFloor400CallLedgerV1,
    visits: Vec<HcsnQviFloor400VisitV1>,
}

/// Consumes the ready owner. Only this pending owner can accept its challenge.
#[must_use]
pub struct HcsnQviFloor400PendingV1<'model> {
    session: HcsnQviFloor400V1<'model>,
    challenge: HcsnQviFloor400ChallengeV1,
}

#[derive(Clone, Debug)]
pub struct HcsnQviFloor400ExecutionV1 {
    pub request_digest: Digest32,
    pub floor_digest: Digest32,
    pub initial_state: hcsn_qvi::State,
    pub output: HcsnQviBoundaryPairedOutputV2,
    pub visits: Vec<HcsnQviFloor400VisitV1>,
    pub calls: HcsnQviFloor400CallLedgerV1,
    pub token: u8,
    pub charged_units: usize,
    pub remaining_units: usize,
    pub authority: AuthorityPosture,
}

pub enum HcsnQviFloor400TransitionV1<'model> {
    Continue(Box<HcsnQviFloor400V1<'model>>),
    Complete(Box<HcsnQviFloor400ExecutionV1>),
}

fn state_bytes(state: &hcsn_qvi::State) -> Vec<u8> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(&state.escape)
        .flat_map(|x| x.to_le_bytes())
        .collect()
}

impl HcsnQviFloor400ModelV1 {
    pub fn start(
        &self,
        request: HcsnQviFloor400RequestV1,
    ) -> Result<HcsnQviFloor400V1<'_>, HcsnQviFloor400FailureV1> {
        let mut calls = HcsnQviFloor400CallLedgerV1::default();
        if request.expected_output != self.output.digest() || request.expected_floor != self.digest
        {
            return Err(HcsnQviFloor400FailureV1 {
                reason: HcsnQviFloor400ErrorV1::Binding,
                calls,
                committed_ticks: 0,
                last_committed_state: None,
                visits: Vec::new(),
            });
        }
        let session_identity =
            crate::hcsn_qvi_floor400_session::fresh_session_identity().map_err(|reason| {
                HcsnQviFloor400FailureV1 {
                    reason,
                    calls,
                    committed_ticks: 0,
                    last_committed_state: None,
                    visits: Vec::new(),
                }
            })?;
        let cursor = self
            .output
            .start_cursor_accounted(&request.input, &mut calls.physical)
            .map_err(|error| HcsnQviFloor400FailureV1 {
                reason: HcsnQviFloor400ErrorV1::Output(error),
                calls,
                committed_ticks: 0,
                last_committed_state: None,
                visits: Vec::new(),
            })?;
        let initial_state = cursor.state().clone();
        Ok(HcsnQviFloor400V1 {
            owner: self,
            cursor,
            request,
            session_identity,
            initial_state,
            calls,
            visits: Vec::new(),
        })
    }
}

impl<'model> HcsnQviFloor400V1<'model> {
    fn failure(self, reason: HcsnQviFloor400ErrorV1) -> HcsnQviFloor400FailureV1 {
        HcsnQviFloor400FailureV1 {
            reason,
            calls: self.calls,
            committed_ticks: self.cursor.depth(),
            last_committed_state: Some(self.cursor.state().clone()),
            visits: self.visits,
        }
    }

    pub fn issue(mut self) -> Result<HcsnQviFloor400PendingV1<'model>, HcsnQviFloor400FailureV1> {
        let generation = self.visits.len();
        if generation > 2 || self.calls.attempted_units() != 1 + 18 * generation {
            return Err(self.failure(HcsnQviFloor400ErrorV1::Invariant));
        }
        let remaining = 40 - self.calls.attempted_units();
        self.calls.controller.attempted += 1;
        // Public admission costs the controller unit even when no ELF is called.
        if !self.owner.observed.iter().any(|row| {
            row.iter()
                .zip(self.request.input.pixels)
                .all(|(a, b)| a.to_bits() == b.to_bits())
        }) {
            return Err(self.failure(HcsnQviFloor400ErrorV1::UnknownContext));
        }
        if self.cursor.state().validate().is_err() || self.cursor.depth() != 16 * generation {
            return Err(self.failure(HcsnQviFloor400ErrorV1::Numerical));
        }
        let bucket = if generation == 2 {
            0
        } else {
            self.request.buckets[generation]
        };
        let code = bucket + 16 * (2 - generation as u8) + 64 * (3 - generation as u8);
        let state = self.cursor.state().clone();
        let state_words = state_bytes(&state);
        let mut public = b"hepta.rust-floor400.observable.v1".to_vec();
        for x in self.request.input.pixels {
            public.extend_from_slice(&x.to_le_bytes());
        }
        public.extend_from_slice(&(generation as u32).to_le_bytes());
        public.extend_from_slice(&(remaining as u32).to_le_bytes());
        public.extend_from_slice(&state_words);
        let observation_digest = Digest32::of_bytes(&public);
        let digest = Digest32::of_parts(&[
            b"hepta.rust-floor400.challenge.v1",
            self.session_identity.as_array(),
            self.owner.digest.as_array(),
            self.request.digest.as_array(),
            observation_digest.as_array(),
            &[code],
        ]);
        let challenge = HcsnQviFloor400ChallengeV1 {
            digest,
            session_identity: self.session_identity,
            request_digest: self.request.digest,
            output_digest: self.owner.output.digest(),
            floor_digest: self.owner.digest,
            observation_digest,
            state_digest: Digest32::of_bytes(&state_words),
            generation,
            pre_controller_remaining: remaining,
            input_code: code,
            state,
            calls: self.calls,
        };
        Ok(HcsnQviFloor400PendingV1 {
            session: self,
            challenge,
        })
    }
}

impl<'model> HcsnQviFloor400PendingV1<'model> {
    pub fn challenge(&self) -> &HcsnQviFloor400ChallengeV1 {
        &self.challenge
    }

    /// A transport failure consumes the same pending owner; paid work remains.
    pub fn reject_transport(self) -> HcsnQviFloor400FailureV1 {
        self.session.failure(HcsnQviFloor400ErrorV1::Transport)
    }

    pub fn accept(
        self,
        reply: HcsnQviFloor400ReplyV1,
    ) -> Result<HcsnQviFloor400TransitionV1<'model>, HcsnQviFloor400FailureV1> {
        let Self {
            mut session,
            challenge,
        } = self;
        let generation = challenge.generation;
        let action = (reply.word % 4) as u8;
        let valid = reply.challenge == challenge.digest
            && reply.code == challenge.input_code
            && reply.artifact == session.owner.native
            && quoted_word(reply.code) == Some(reply.word);
        session.visits.push(HcsnQviFloor400VisitV1 {
            challenge,
            returned_word: reply.word,
            reply_accepted: valid,
            action,
            probability_plus: None,
            sign: None,
            quote_reconciled: false,
        });
        if !valid {
            return Err(session.failure(HcsnQviFloor400ErrorV1::Reply));
        }
        session.calls.controller.completed += 1;
        let quoted_remaining = ((reply.word / 16) % 64) as usize;
        if action == 0 {
            let HcsnQviFloor400V1 {
                owner,
                cursor,
                request,
                initial_state,
                mut calls,
                mut visits,
                ..
            } = session;
            let committed_ticks = cursor.depth();
            let last_state = cursor.state().clone();
            let output = cursor
                .finish_accounted(&mut calls.physical)
                .map_err(|error| HcsnQviFloor400FailureV1 {
                    reason: HcsnQviFloor400ErrorV1::Output(error),
                    calls,
                    committed_ticks,
                    last_committed_state: Some(last_state),
                    visits: visits.clone(),
                })?;
            let token = output
                .sample_token(request.token_uniform)
                .map_err(|error| HcsnQviFloor400FailureV1 {
                    reason: HcsnQviFloor400ErrorV1::Output(error),
                    calls,
                    committed_ticks,
                    last_committed_state: Some(output.state.clone()),
                    visits: visits.clone(),
                })?;
            let charged_units = calls.attempted_units();
            if charged_units != 4 + 18 * generation
                || charged_units != calls.completed_units()
                || charged_units > 40
                || 40 - charged_units != quoted_remaining
            {
                return Err(HcsnQviFloor400FailureV1 {
                    reason: HcsnQviFloor400ErrorV1::Invariant,
                    calls,
                    committed_ticks,
                    last_committed_state: Some(output.state),
                    visits,
                });
            }
            visits[generation].quote_reconciled = true;
            return Ok(HcsnQviFloor400TransitionV1::Complete(Box::new(
                HcsnQviFloor400ExecutionV1 {
                    request_digest: request.digest,
                    floor_digest: owner.digest,
                    initial_state,
                    output,
                    visits,
                    calls,
                    token,
                    charged_units,
                    remaining_units: 40 - charged_units,
                    authority: AuthorityPosture::DENY_ALL,
                },
            )));
        }
        if generation >= 2 || !matches!(action, 1 | 2) {
            return Err(session.failure(HcsnQviFloor400ErrorV1::Invariant));
        }
        session.calls.innovation.attempted += 1;
        let mut features = [0.0; 15];
        features[..8].copy_from_slice(&session.cursor.readout());
        features[8..13].copy_from_slice(&session.cursor.encoded());
        features[13] = generation as f64 / 2.0;
        features[14] = (39 - 18 * generation) as f64 / 40.0;
        let column = usize::from(action - 1);
        let raw = features
            .iter()
            .enumerate()
            .map(|(i, x)| x * session.owner.signal_weight[i][column])
            .sum::<f64>()
            + session.owner.signal_bias[column];
        let e = (-raw.abs()).exp();
        let probability = 1.0 / 16.0
            + (14.0 / 16.0)
                * if raw >= 0.0 {
                    1.0 / (1.0 + e)
                } else {
                    e / (1.0 + e)
                };
        if !raw.is_finite()
            || !probability.is_finite()
            || !(1.0 / 16.0..=15.0 / 16.0).contains(&probability)
        {
            return Err(session.failure(HcsnQviFloor400ErrorV1::Numerical));
        }
        let sign: i8 = if session.request.innovations[generation] < 1.0 - probability {
            -1
        } else {
            1
        };
        session.visits[generation].probability_plus = Some(probability);
        session.visits[generation].sign = Some(sign);
        session.calls.innovation.completed += 1;
        let encoded = session.cursor.encoded();
        let delta = [0.30, -0.20, 0.15, -0.25, 0.35];
        let held = std::array::from_fn(|i| {
            encoded[i]
                + 0.25 * (session.owner.driver[column][i] + f64::from(sign) * delta[i]).tanh()
        });
        if let Err(error) = session.cursor.advance_accounted(
            16 * (generation + 1),
            held,
            &mut session.calls.physical,
        ) {
            return Err(session.failure(HcsnQviFloor400ErrorV1::Output(error)));
        }
        if session.calls.attempted_units() != 1 + 18 * (generation + 1)
            || session.calls.attempted_units() != session.calls.completed_units()
            || 40 - session.calls.attempted_units() != quoted_remaining
        {
            return Err(session.failure(HcsnQviFloor400ErrorV1::Invariant));
        }
        session.visits[generation].quote_reconciled = true;
        Ok(HcsnQviFloor400TransitionV1::Continue(Box::new(session)))
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "hcsn_qvi_floor400_tests.rs"]
mod tests;
