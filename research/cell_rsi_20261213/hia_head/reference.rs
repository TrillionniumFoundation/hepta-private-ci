// Generated from pinned rust_subject.rs plus independent frame adapter.
// NUMERIC evaluation only: owner, digest and generation are excluded.
use std::sync::Arc;
const CELL_HEAD_Q24_SCALE: i128 = 1 << 24;
const MAX_CELL_HEAD_Q24_V1: i64 = 8 << 24;
#[derive(Debug)]
enum CellHeadError { ArithmeticOverflow, OutputRangeViolation }
struct NumericHead {
    input_width: usize,
    action_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}
struct NumericOutput {
    action_logits_q24: Arc<[i64]>,
    value_q24: i64,
    uncertainty_q24: i64,
    abstain: bool,
}
impl NumericHead {
    fn evaluate_numeric(&self, features: &[i64]) -> Result<NumericOutput, CellHeadError> {
        let row_count = self.action_width + 2;
        let mut scores = Vec::with_capacity(row_count);
        for row in 0..row_count {
            let bias = i128::from(self.bias_q24[row])
                .checked_mul(CELL_HEAD_Q24_SCALE)
                .ok_or(CellHeadError::ArithmeticOverflow)?;
            let mut accumulator = bias;
            let row_start = row * self.input_width;
            for (offset, feature) in features.iter().copied().enumerate() {
                let weight = self.weights_q24[row_start + offset];
                let product = i128::from(feature)
                    .checked_mul(i128::from(weight))
                    .ok_or(CellHeadError::ArithmeticOverflow)?;
                accumulator = accumulator
                    .checked_add(product)
                    .ok_or(CellHeadError::ArithmeticOverflow)?;
            }
            let raw = accumulator
                .checked_div(CELL_HEAD_Q24_SCALE)
                .ok_or(CellHeadError::ArithmeticOverflow)?;
            let score = i64::try_from(raw).map_err(|_| CellHeadError::ArithmeticOverflow)?;
            if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&score) {
                return Err(CellHeadError::OutputRangeViolation);
            }
            scores.push(score);
        }

        let value_q24 = scores[self.action_width];
        let uncertainty_q24 = scores[self.action_width + 1];
        if uncertainty_q24 < 0 {
            return Err(CellHeadError::OutputRangeViolation);
        }
        let action_logits_q24: Arc<[i64]> =
            Arc::from(scores[..self.action_width].to_vec().into_boxed_slice());
        let abstain = uncertainty_q24 > self.abstain_threshold_q24;
        Ok(NumericOutput { action_logits_q24, value_q24, uncertainty_q24, abstain })
    }
}
fn word(frame: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(frame[at..at + 8].try_into().unwrap())
}
fn put(frame: &mut [u8], at: usize, value: u64) {
    frame[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn evaluate_frame(frame: &mut [u8]) -> u64 {
    if frame.len() < 64 { return 1; }
    let width = word(frame, 8);
    let actions = word(frame, 16);
    let threshold = word(frame, 24);
    if word(frame, 0) != 1 || !(1..=4096).contains(&width)
        || !(1..=16).contains(&actions) || threshold > MAX_CELL_HEAD_Q24_V1 as u64
        || word(frame, 32) != 0 || word(frame, 40) != 0 || word(frame, 56) != 0 {
        return 1;
    }
    let width = width as usize;
    let actions = actions as usize;
    let rows = actions + 2;
    let input_count = width + rows * width + rows;
    if frame.len() != 64 + 8 * (input_count + rows) { return 1; }
    let mut inputs = Vec::with_capacity(input_count);
    for i in 0..input_count {
        let x = word(frame, 64 + 8 * i) as i64;
        if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&x) { return 1; }
        inputs.push(x);
    }
    let bias_start = width + rows * width;
    let head = NumericHead {
        input_width: width,
        action_width: actions,
        weights_q24: inputs[width..bias_start].to_vec(),
        bias_q24: inputs[bias_start..].to_vec(),
        abstain_threshold_q24: threshold as i64,
    };
    let output = match head.evaluate_numeric(&inputs[..width]) {
        Ok(output) => output,
        Err(CellHeadError::OutputRangeViolation) => return 2,
        Err(CellHeadError::ArithmeticOverflow) => panic!("proved-domain i128 overflow"),
    };
    let outbase = 64 + 8 * input_count;
    for (i, value) in output.action_logits_q24.iter().copied().enumerate() {
        put(frame, outbase + 8 * i, value as u64);
    }
    put(frame, outbase + 8 * actions, output.value_q24 as u64);
    put(frame, outbase + 8 * (actions + 1), output.uncertainty_q24 as u64);
    put(frame, 48, u64::from(output.abstain));
    0
}
// Caller owns exclusive frame storage and disjoint 16-byte argument/result slots.
// The unused second result word deliberately remains unspecified.
#[no_mangle]
pub unsafe extern "C" fn cell_head_reference(args: *const u64, result: *mut u64) {
    let frame_ptr = unsafe { *args } as *mut u8;
    let frame_len = unsafe { *args.add(1) } as usize;
    let frame = unsafe { std::slice::from_raw_parts_mut(frame_ptr, frame_len) };
    let status = evaluate_frame(frame);
    unsafe { *result = status; }
}
