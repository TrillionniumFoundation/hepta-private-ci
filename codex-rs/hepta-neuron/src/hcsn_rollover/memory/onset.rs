//! First-tick, signed-score transport on calibrated cells at rest.
//! The two primary quotes and a quote that carries their joint rounding
//! residual consume exactly five bytes. The scale is shared by both ends.
use super::A;
use super::B;
use super::Calibration;
use super::Error;
use super::State;

pub struct Onset<'a> {
    table: &'a Calibration,
    scale: f64,
    initial: State,
}

impl<'a> Onset<'a> {
    /// The sender and receiver agree on a positive scale before the first score.
    pub fn new(table: &'a Calibration, scale: f64) -> Result<Self, Error> {
        if !scale.is_finite() || scale <= 0.0 {
            return Err(Error::Parameter);
        }
        let initial = table.quiet()?.state;
        Ok(Self {
            table,
            scale,
            initial,
        })
    }

    fn quote(&self, drive: f64) -> Result<f64, Error> {
        Ok(self.table.step(self.initial, drive)?.s.exp_m1())
    }

    fn recover(&self, quote: f64) -> Result<f64, Error> {
        let mid = quote.ln_1p() / 2.0;
        let pair = self.table.channels(mid)?;
        Ok(mid / A + pair.cost + (pair.risk - self.initial.h) / (1.0 + B))
    }

    fn coarse(&self, byte: u8) -> Result<f64, Error> {
        Ok(self.recover(-f64::from(byte >> 4) / 60.0)?
            + self.recover(-f64::from(byte & 15) / 60.0)?)
    }

    /// Read two first-tick absolute normalized quotes, then drive a third
    /// fresh cell with the joint residual. There is no label input.
    pub fn encode(&self, score: f64) -> Result<[u8; 5], Error> {
        let offset = self.scale * score;
        if !(-0.02..=0.02).contains(&offset) {
            return Err(Error::Input);
        }
        let t = (0.5 + 25.0 * score).clamp(0.0, 1.0);
        let weight = t * t * (3.0 - 2.0 * t);
        let drive = offset - 0.5;
        let a = self.quote(weight * drive)?;
        let b = self.quote((1.0 - weight) * drive)?;
        let code = |q: f64| (-60.0 * q).round().clamp(0.0, 15.0) as u8;
        let byte = (code(a) << 4) | code(b);
        let residual = self.recover(a)? + self.recover(b)? - self.coarse(byte)?;
        if residual.abs() > 0.067 {
            return Err(Error::State);
        }
        let fine = self.quote(residual)?;
        if !(-0.04..=0.04).contains(&fine) {
            return Err(Error::State);
        }
        let value = ((fine + 0.04) * f64::from(u32::MAX) / 0.08).round() as u32;
        let [a, b, c, d] = value.to_le_bytes();
        Ok([byte, a, b, c, d])
    }

    /// Recover the score using only five bytes and the agreed calibration.
    /// The caller provides packet integrity and selects the matching scale.
    pub fn decode(&self, packet: [u8; 5]) -> Result<f64, Error> {
        let [byte, a, b, c, d] = packet;
        let value = u32::from_le_bytes([a, b, c, d]);
        let fine = 0.08 * (f64::from(value) / f64::from(u32::MAX)) - 0.04;
        let offset = 0.5 + self.coarse(byte)? + self.recover(fine)?;
        let score = offset / self.scale;
        if !score.is_finite() || offset.abs() > 0.020000001 {
            return Err(Error::Input);
        }
        Ok(score)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // A linear cost and zero pressure give a separate, analytic table
    // for testing packing, the seam and invalid scales. Real-table trials
    // use the pinned calibration in the hcsn_rollover example.
    fn linear() -> Calibration {
        let mut values = vec![0.0; 4096 * 8];
        for row in values.chunks_exact_mut(8) {
            row[0] = 1.0;
        }
        Calibration { values }
    }

    #[test]
    fn five_byte_relay_preserves_scores_across_the_seam() -> Result<(), Error> {
        let table = linear();
        let scale = 0.001;
        let sender = Onset::new(&table, scale)?;
        let receiver = Onset::new(&table, scale)?;
        for score in [-20.0, -1.0, -0.02, -0.009, 0.0, 0.017, 0.02, 1.0, 20.0] {
            let packet = sender.encode(score)?;
            let out = receiver.decode(packet)?;
            assert!((score - out).abs() * scale < 4.0e-11);
        }
        Ok(())
    }

    #[test]
    fn rejects_invalid_scale_drive_and_packet() -> Result<(), Error> {
        let table = linear();
        for scale in [0.0, -0.01, f64::NAN, f64::INFINITY] {
            assert!(matches!(Onset::new(&table, scale), Err(Error::Parameter)));
        }
        let relay = Onset::new(&table, /*scale*/ 0.01)?;
        for score in [-2.1, 2.1, f64::NAN, f64::INFINITY] {
            assert_eq!(relay.encode(score), Err(Error::Input));
        }
        assert_eq!(relay.decode([0; 5]), Err(Error::Input));
        Ok(())
    }
}
