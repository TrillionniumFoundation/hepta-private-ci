//! Two paused, deterministic PEN computations under one operation-vector budget.
//! No labels, hidden decoder peek, physical price, thread owner or neural optimality.
use super::{HcsnPenPhaseV1, HcsnPenPredictionV1};
use super::point::{HcsnPenPointErrorV1, HcsnPenPointModeV1, HcsnPenPointSessionV1,
    HcsnPenPointViewV1, HcsnPenPointWorkV1, HcsnPenPointEventV1};

#[path = "hcsn_pen_portfolio_dp.rs"]
pub(crate) mod dp;

const BEGIN: [u64; 15] = [0,1,0,0,0,0,0,0,0,0,0,0,0,0,0];
const POINT: [u64; 15] = [2,0,24,48,48,24,24,24,24,0,0,24,24,1,96];
const EMIT: [u64; 15] = [0,0,0,0,0,0,0,0,0,480,24,0,0,0,0];
const CALL_CAP: u16 = 40;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPortfolioActionV1 { Refine(u8), Emit(u8) }
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPortfolioModeV1 { Ready, Complete, Failed }
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPortfolioErrorV1 {
    Input, OperationBudget, Closed, OutputClosed, Horizon, CallCap, Contract,
    Child(HcsnPenPointErrorV1),
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnPenPortfolioStartFailureV1 {
    pub error: HcsnPenPortfolioErrorV1,
    pub used: HcsnPenPointWorkV1,
    pub held: HcsnPenPointWorkV1,
}
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnPenPortfolioControlWorkV1 {
    pub attempts: u16,
    pub admitted: u16,
    pub settled: u16,
    pub child_begins: u16,
    pub child_refines: u16,
    pub child_emits: u16,
    pub child_views: u16,
    pub position_reads: u16,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnPenPortfolioViewV1 {
    pub children: [HcsnPenPointViewV1; 2],
    pub paid_mask: u8,
    pub admitted_actions: [Option<HcsnPenPortfolioActionV1>; 18],
    pub output_words: [Option<[u32; 10]>; 2],
    pub output_spikes: [Option<u16>; 2],
    pub mode: HcsnPenPortfolioModeV1,
    pub limit: HcsnPenPointWorkV1,
    pub used: HcsnPenPointWorkV1,
    pub remaining: HcsnPenPointWorkV1,
    pub held: HcsnPenPointWorkV1,
    pub control: HcsnPenPortfolioControlWorkV1,
    pub last_error: Option<HcsnPenPortfolioErrorV1>,
}

/// One owner of two non-cloneable sessions. No access to mutable child sessions.
/// Serial computational scheduling: an unselected child's state does not evolve.
pub struct HcsnPenPortfolioV1<'m> {
    children: [HcsnPenPointSessionV1<'m>; 2],
    outputs: [Option<HcsnPenPredictionV1>; 2],
    points: [u8; 2],
    paid: u8,
    actions: [Option<HcsnPenPortfolioActionV1>; 18],
    mode: HcsnPenPortfolioModeV1,
    limit: HcsnPenPointWorkV1,
    used: HcsnPenPointWorkV1,
    remaining: HcsnPenPointWorkV1,
    held: HcsnPenPointWorkV1,
    control: HcsnPenPortfolioControlWorkV1,
    last_error: Option<HcsnPenPortfolioErrorV1>,
}

impl HcsnPenPortfolioV1<'_> {
    /// Two begins, at most total_points Refines, and one paid Emit per output.
    /// Each child's private limit is only a ceiling; this shared limit is enforced
    /// BEFORE any selected child operation. All non-model work is additional.
    pub fn limit_for_points(total_points: u8) -> Option<HcsnPenPointWorkV1> {
        if total_points > 16 { return None; }
        Some(HcsnPenPointWorkV1 { units: std::array::from_fn(|i|
            2 * BEGIN[i] + u64::from(total_points) * POINT[i] + 2 * EMIT[i]) })
    }
}

impl<'m> HcsnPenPortfolioV1<'m> {
    pub fn start(
        models: [&'m HcsnPenPhaseV1; 2], inputs: [[u8; 16]; 2],
        limit: HcsnPenPointWorkV1,
    ) -> Result<Self, HcsnPenPortfolioStartFailureV1> {
        let fail = |error, used, held| HcsnPenPortfolioStartFailureV1 {
            error, used: HcsnPenPointWorkV1 { units: used },
            held: HcsnPenPointWorkV1 { units: held },
        };
        if inputs.iter().flatten().any(|&v| v > 100) {
            return Err(fail(HcsnPenPortfolioErrorV1::Input, [0; 15], [0; 15]));
        }
        if (0..15).any(|i| limit.units[i] < 2 * BEGIN[i] + 2 * EMIT[i]) {
            return Err(fail(HcsnPenPortfolioErrorV1::OperationBudget, [0; 15], [0; 15]));
        }
        let local = HcsnPenPointWorkV1::full_pass_limit();
        // A returned error from the fixed constructor occurs before numeric work.
        // Still retain its whole BEGIN reservation, rather than claim unknown work=0.
        let first = models[0].start_point_session_v1(&inputs[0], local)
            .map_err(|e| fail(HcsnPenPortfolioErrorV1::Child(e), [0; 15], BEGIN))?;
        let second = models[1].start_point_session_v1(&inputs[1], local)
            .map_err(|e| fail(HcsnPenPortfolioErrorV1::Child(e), BEGIN, BEGIN))?;
        let a = first.view(); let b = second.view();
        if a.used.units != BEGIN || b.used.units != BEGIN ||
            a.mode != HcsnPenPointModeV1::Ready || b.mode != HcsnPenPointModeV1::Ready {
            return Err(fail(HcsnPenPortfolioErrorV1::Contract, [0; 15],
                std::array::from_fn(|i| 2 * BEGIN[i])));
        }
        let used = HcsnPenPointWorkV1 { units: std::array::from_fn(|i| 2 * BEGIN[i]) };
        Ok(Self {
            children: [first, second], outputs: [None, None], points: [0, 0], paid: 0, actions: [None; 18],
            mode: HcsnPenPortfolioModeV1::Ready, limit, used,
            remaining: HcsnPenPointWorkV1 { units: std::array::from_fn(|i| limit.units[i] - used.units[i]) },
            held: HcsnPenPointWorkV1::default(),
            control: HcsnPenPortfolioControlWorkV1 { child_begins: 2, child_views: 2,
                ..HcsnPenPortfolioControlWorkV1::default() },
            last_error: None,
        })
    }

    /// A bounded metadata observation, not a model forward or readout.
    /// Snapshot copies/serialization have no claimed physical price.
    pub fn view(&self) -> HcsnPenPortfolioViewV1 {
        HcsnPenPortfolioViewV1 {
            children: [self.children[0].view(), self.children[1].view()], paid_mask: self.paid,
            admitted_actions: self.actions,
            output_words: self.outputs.map(|v| v.map(|p| p.logits.map(f32::to_bits))),
            output_spikes: self.outputs.map(|v| v.map(|p| p.spike_count)),
            mode: self.mode, limit: self.limit, used: self.used, remaining: self.remaining,
            held: self.held, control: self.control, last_error: self.last_error,
        }
    }

    /// The only state used by the declared count-table policy. No decoder peek.
    pub fn position(&mut self) -> Result<([u8; 2], u8), HcsnPenPortfolioErrorV1> {
        if self.control.position_reads == CALL_CAP {
            return Err(HcsnPenPortfolioErrorV1::CallCap);
        }
        self.control.position_reads += 1;
        if self.mode != HcsnPenPortfolioModeV1::Ready {
            return Err(HcsnPenPortfolioErrorV1::Closed);
        }
        Ok((self.points, self.paid))
    }

    pub fn limit(&self) -> HcsnPenPointWorkV1 { self.limit }

    /// Past reset observations only. No new model operation or decoder.
    pub fn events(&self, output: usize) -> Option<&[HcsnPenPointEventV1]> {
        self.children.get(output).map(|child| child.events())
    }

    fn reject(&mut self, error: HcsnPenPortfolioErrorV1) -> HcsnPenPortfolioErrorV1 {
        if self.mode != HcsnPenPortfolioModeV1::Failed { self.last_error = Some(error); }
        error
    }

    fn fatal(&mut self, error: HcsnPenPortfolioErrorV1) -> HcsnPenPortfolioErrorV1 {
        self.mode = HcsnPenPortfolioModeV1::Failed; self.last_error = Some(error); error
    }

    pub fn step(&mut self, action: HcsnPenPortfolioActionV1)
        -> Result<(), HcsnPenPortfolioErrorV1>
    {
        if self.control.attempts == CALL_CAP { return Err(self.reject(HcsnPenPortfolioErrorV1::CallCap)); }
        self.control.attempts += 1;
        if self.mode != HcsnPenPortfolioModeV1::Ready {
            return Err(self.reject(HcsnPenPortfolioErrorV1::Closed));
        }
        let (i, emit) = match action {
            HcsnPenPortfolioActionV1::Refine(i) => (usize::from(i), false),
            HcsnPenPortfolioActionV1::Emit(i) => (usize::from(i), true),
        };
        if i >= 2 { return Err(self.reject(HcsnPenPortfolioErrorV1::Input)); }
        if self.paid & (1 << i) != 0 { return Err(self.reject(HcsnPenPortfolioErrorV1::OutputClosed)); }
        if !emit && self.points[i] == 8 { return Err(self.reject(HcsnPenPortfolioErrorV1::Horizon)); }
        let reservation = if emit { EMIT } else { POINT };
        let unpaid = 2 - self.paid.count_ones() as u64;
        let future_heads = unpaid - if emit { 1 } else { 0 };
        if (0..15).any(|j| self.remaining.units[j] < reservation[j] + future_heads * EMIT[j]) {
            return Err(self.reject(HcsnPenPortfolioErrorV1::OperationBudget));
        }
        let before = self.children[i].view(); self.control.child_views += 1;
        if before.completed_points != self.points[i] || before.mode != HcsnPenPointModeV1::Ready {
            return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract));
        }
        if usize::from(self.control.admitted) >= self.actions.len() {
            return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract));
        }
        for (j, amount) in reservation.iter().enumerate() {
            self.remaining.units[j] -= amount; self.held.units[j] += amount;
        }
        self.actions[usize::from(self.control.admitted)] = Some(action);
        self.control.admitted += 1;
        let result = if emit {
            self.control.child_emits += 1;
            self.children[i].emit().map(Some)
        } else {
            self.control.child_refines += 1;
            self.children[i].refine().map(|()| None)
        };
        let after = self.children[i].view(); self.control.child_views += 1;
        let mut delta = [0_u64; 15];
        for j in 0..15 {
            let Some(value) = after.used.units[j].checked_sub(before.used.units[j]) else {
                return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract));
            };
            if value > reservation[j] { return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract)); }
            delta[j] = value;
        }
        // Settle only a completely validated actual vector. A contract mismatch
        // leaves all reservation held and closes this portfolio; no silent refund.
        for j in 0..15 {
            self.held.units[j] -= reservation[j];
            self.used.units[j] += delta[j];
            self.remaining.units[j] += reservation[j] - delta[j];
        }
        self.control.settled += 1;
        match result {
            Err(error) => Err(self.fatal(HcsnPenPortfolioErrorV1::Child(error))),
            Ok(output) => {
                if emit {
                    if after.mode != HcsnPenPointModeV1::Emitted ||
                        after.completed_points != self.points[i] || output.is_none() {
                        return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract));
                    }
                    self.outputs[i] = output; self.paid |= 1 << i;
                } else {
                    if after.mode != HcsnPenPointModeV1::Ready ||
                        after.completed_points != self.points[i] + 1 || output.is_some() {
                        return Err(self.fatal(HcsnPenPortfolioErrorV1::Contract));
                    }
                    self.points[i] += 1;
                }
                self.last_error = None;
                if self.paid == 3 { self.mode = HcsnPenPortfolioModeV1::Complete; }
                Ok(())
            }
        }
    }
}

impl std::fmt::Display for HcsnPenPortfolioErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for HcsnPenPortfolioErrorV1 {}
impl std::fmt::Display for HcsnPenPortfolioStartFailureV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for HcsnPenPortfolioStartFailureV1 {}
