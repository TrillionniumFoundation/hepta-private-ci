//! Literal reply fixtures for owner protocol tests, not HIA execution evidence.
use super::support::Clock;
use super::support::Q;
use super::*;
use crate::CellDirectQuarterNativeReturnV1;
use crate::CellDirectQuarterPortV1;
use crate::CellMemNativePortV1;
use crate::CellMemNativeReturnV1;
use crate::CellVersionTraceNativeReturnV1;
use crate::CellVersionTracePortV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;

pub(super) struct Effect {
    pub(super) calls: usize,
    pub(super) fail_at: Option<usize>,
    pub(super) corrupt_at: Option<usize>,
    pub(super) corrupt_call: Option<usize>,
    pub(super) expire_at: Option<(usize, u64)>,
    clock: Clock,
}
impl Effect {
    fn new(clock: &Clock) -> Self {
        Self {
            calls: 0,
            fail_at: None,
            corrupt_at: None,
            corrupt_call: None,
            expire_at: None,
            clock: clock.clone(),
        }
    }
    fn begin(&mut self) -> Result<(), CellExecutionError> {
        self.calls += 1;
        if self.fail_at == Some(self.calls) {
            Err(CellExecutionError::OwnerUnavailable)
        } else {
            Ok(())
        }
    }
    fn finish(&self, output: &mut [u8]) {
        if let Some(i) = self.corrupt_at
            && self.corrupt_call.is_none_or(|n| n == self.calls)
        {
            output[i] ^= 1;
        }
        if let Some((n, at)) = self.expire_at
            && self.calls == n
        {
            self.clock.0.set(at);
        }
    }
}
pub(super) struct Forward {
    pub(super) effect: Effect,
}
impl CellDirectQuarterPortV1 for Forward {
    fn library_digest(&self) -> Digest32 {
        d("forward-library")
    }
    fn invoke(
        &mut self,
        input: &[u8; 128],
    ) -> Result<CellDirectQuarterNativeReturnV1, CellExecutionError> {
        self.effect.begin()?;
        let mut output = *input;
        output[..8].copy_from_slice(b"HPMDWO01");
        let theta = i64::from_le_bytes(checked(input[16..24].try_into()));
        output[24..32].copy_from_slice(&(theta / 4).to_le_bytes());
        self.effect.finish(&mut output);
        let [
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        ] = buffers(input, &output);
        Ok(CellDirectQuarterNativeReturnV1 {
            status: 128,
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        })
    }
}
pub(super) struct Trace {
    pub(super) effect: Effect,
}
impl CellVersionTracePortV1 for Trace {
    fn library_digest(&self) -> Digest32 {
        d("trace-library")
    }
    fn invoke(
        &mut self,
        input: &[u8; 832],
    ) -> Result<CellVersionTraceNativeReturnV1, CellExecutionError> {
        self.effect.begin()?;
        let mut state = input[256..].to_vec();
        let op = word(input, 24);
        if op == 1 {
            assert_eq!(word(&state, 5), 0, "fixture accepts only zero genesis");
            put(&mut state, 4, 1);
            put(&mut state, 5, 1);
            for (i, x) in [1, 0, u64::MAX, 0, 0, 0, 1, 0].into_iter().enumerate() {
                put(&mut state, 8 + i, x);
            }
        } else if op == 2 {
            assert_eq!(
                (word(&state, 3), word(&state, 4), word(input, 28)),
                (0, 1, (Q / 4) as u64)
            );
            put(&mut state, 3, 1);
            put(&mut state, 4, 2);
            put(&mut state, 12, 1);
            put(&mut state, 13, (Q / 4) as u64);
        } else {
            assert_eq!(op, 3);
        }
        let mut output = [0; 832];
        output[..192].copy_from_slice(&input[..192]);
        output[..8].copy_from_slice(b"HPLVTO01");
        output[192..768].copy_from_slice(&state);
        if op == 3 {
            assert_eq!(word(&state, 13), (Q / 4) as u64);
            let g = word(input, 29) as i64;
            let lo = g.div_euclid(4);
            let remainder = g.rem_euclid(4);
            let credit = lo + i64::from(remainder > 2 || (remainder == 2 && lo % 2 != 0));
            put(&mut output, 96, credit as u64);
        }
        self.effect.finish(&mut output);
        let [
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        ] = buffers(input, &output);
        Ok(CellVersionTraceNativeReturnV1 {
            status: 832,
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        })
    }
}

pub(super) struct Memory {
    pub(super) literal: crate::cell_mem_tests::LiteralPort,
    pub(super) expire_at: Option<(usize, u64)>,
    clock: Clock,
}
impl CellMemNativePortV1 for Memory {
    fn library_digest(&self) -> Digest32 {
        d("mem-library")
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        let reply = self.literal.transition(source, command)?;
        if let Some((n, at)) = self.expire_at
            && self.literal.calls == n
        {
            self.clock.0.set(at);
        }
        Ok(reply)
    }
}
pub(super) struct Ports {
    pub(super) forward: Forward,
    pub(super) trace: Trace,
    pub(super) memory: Memory,
}
impl Ports {
    pub(super) fn new(clock: &Clock) -> Self {
        Self {
            forward: Forward {
                effect: Effect::new(clock),
            },
            trace: Trace {
                effect: Effect::new(clock),
            },
            memory: Memory {
                literal: crate::cell_mem_tests::LiteralPort::default(),
                expire_at: None,
                clock: clock.clone(),
            },
        }
    }
    pub(super) fn count(&self) -> usize {
        self.forward.effect.calls + self.trace.effect.calls + self.memory.literal.calls
    }
    pub(super) fn write(
        &mut self,
        owner: &mut support::Owner,
        operation: CellMemCreditOperationV1,
        parameters: &mut support::Parameters,
    ) -> Result<Arc<CellMemCreditWriteReceiptV1>, CellExecutionError> {
        owner.write(
            operation,
            parameters,
            &mut self.forward,
            &mut self.trace,
            &mut self.memory,
        )
    }
}
fn buffers(input: &[u8], output: &[u8]) -> [Vec<u8>; 6] {
    let mut before = vec![0xd3; input.len() + 32];
    before[16..16 + input.len()].copy_from_slice(input);
    let untouched = vec![0xa5; output.len() + 32];
    let mut after = untouched.clone();
    after[16..16 + output.len()].copy_from_slice(output);
    [
        before.clone(),
        before,
        untouched,
        after,
        vec![0xc7; 32],
        vec![0xc7; 32],
    ]
}
fn word(raw: &[u8], n: usize) -> u64 {
    u64::from_le_bytes(checked(raw[n * 8..n * 8 + 8].try_into()))
}
fn put(raw: &mut [u8], n: usize, value: u64) {
    raw[n * 8..n * 8 + 8].copy_from_slice(&value.to_le_bytes());
}
