use crate::Error;
use crate::PenPhase;
use crate::Prediction;
use crate::CLASSES;
use crate::STEPS;
use std::os::raw::c_int;

extern "C" {
    fn hepta_forward_aten(
        values: *const f32,
        rows: *const u8,
        n: i64,
        logits: *mut f32,
        events: *mut i64,
    ) -> c_int;
}

impl PenPhase {
    pub fn predict_batch_aten(&self, rows: &[u8]) -> Result<Vec<Prediction>, Error> {
        let stride = 2 * STEPS;
        if rows.is_empty() || rows.len() % stride != 0 {
            return Err(Error::InputLength);
        }
        if rows.iter().any(|&b| b > 100) {
            return Err(Error::Coordinate);
        }
        let n = rows.len() / stride;
        let mut out = Vec::with_capacity(n);
        for block in rows.chunks(512 * stride) {
            let m = block.len() / stride;
            let mut logits = vec![[0.0; CLASSES]; m];
            let mut spikes = vec![0_i64; m];
            // Exact fixed model geometry was verified by load(). Each borrowed output owns
            // m complete elements. All four slices stay alive for this synchronous call.
            let status = unsafe {
                hepta_forward_aten(
                    self.original_values.as_ptr(),
                    block.as_ptr(),
                    m as i64,
                    logits.as_mut_ptr().cast(),
                    spikes.as_mut_ptr(),
                )
            };
            if status != 0 {
                return Err(Error::Arithmetic);
            }
            for (row, count) in logits.into_iter().zip(spikes) {
                if !(0..=(STEPS * crate::WIDTH) as i64).contains(&count) {
                    return Err(Error::Arithmetic);
                }
                out.push(Prediction {
                    logits: row,
                    spike_count: count as u16,
                });
            }
        }
        Ok(out)
    }
}
