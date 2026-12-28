//! One reusable implicit quotation cell. This uses the stitched table and
//! normalized quotes in experiments/hcsn_rollover_flow/implicit, separate
//! from the continuous-time absolute quotes in relay. Each sample advances
//! the local clock. There is no shared global clock or persistent model.
mod onset;
mod planned;

pub use onset::Onset;

use super::Error;
use super::TABLE;
use super::decode;
use codex_hepta_types::Digest32;

const PIN: &str = "2244e26e85a174af9e1e6d9238ada6da5c9226551fa6e39e58168badc482b8c5";
const A: f64 = 0.45 / 2.0;
const B: f64 = 0.0135 / 2.0;
const READ_SCALE: f64 = 0.0145 * 0.0145;
const CLEAR_STEPS: usize = 700;

/// One read-only calibration, shared across any number of independent slots.
pub struct Calibration {
    values: Vec<f64>,
}

#[derive(Clone, Copy)]
struct State {
    s: f64,
    h: f64,
}

struct Channels {
    cost: f64,
    risk: f64,
    cost_slope: f64,
    risk_slope: f64,
}

/// A new slot is quiet. Each replacement drives the same two states through
/// the erase controller before the next write. No label is cached.
pub struct Slot<'a> {
    table: &'a Calibration,
    state: State,
}

/// Smooth next-slot drive and its derivatives in normalized quote coordinates.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Pulse {
    pub drive: f64,
    pub gradient: [f64; 2],
}

/// t^12/(1+t^12) and the derivative of the resulting negative half pulse.
/// Reciprocal evaluation above t=1 avoids large intermediate powers.
pub fn receive(pair: [f64; 2]) -> Result<Pulse, Error> {
    if pair.iter().any(|v| !(-1.0..=1.0).contains(v)) {
        return Err(Error::Input);
    }
    let [x, y] = pair;
    let v = (x * x + y * y) / (2.0 * READ_SCALE);
    let t = if v > 1.0 { v.recip() } else { v };
    let p = t.powi(12);
    let den = 1.0 + p;
    let (num, d) = if v > 1.0 {
        (1.0, p * t)
    } else {
        (p, t.powi(11))
    };
    let slope = -6.0 * d / (den * den * READ_SCALE);
    Ok(Pulse {
        drive: -0.5 * num / den,
        gradient: [slope * x, slope * y],
    })
}

impl Calibration {
    /// Accept only the exact 4096 by 8 little-endian binary64 training table.
    pub fn load(table: &[u8]) -> Result<Self, Error> {
        let digest = PIN.parse::<Digest32>().map_err(|_| Error::Digest)?;
        let values = decode(table, digest, 0, TABLE)?;
        Ok(Self { values })
    }

    fn channels(&self, s: f64) -> Result<Channels, Error> {
        let t = (s + 0.05 + 8.0) * 256.0;
        if !(0.0..4096.0).contains(&t) {
            return Err(Error::State);
        }
        let i = t as usize;
        let x = t - i as f64;
        let v = &self.values[8 * i..8 * i + 8];
        let k = v[0] + x * (v[1] + x * (v[2] + x * v[3]));
        let r = v[4] + x * (v[5] + x * (v[6] + x * v[7]));
        Ok(Channels {
            cost: s * k,
            risk: 1.5 * r,
            cost_slope: k + s * 256.0 * (v[1] + x * (2.0 * v[2] + 3.0 * x * v[3])),
            risk_slope: 384.0 * (v[5] + x * (2.0 * v[6] + 3.0 * x * v[7])),
        })
    }

    pub fn quiet(&self) -> Result<Slot<'_>, Error> {
        let h = self.channels(0.0)?.risk;
        Ok(Slot {
            table: self,
            state: State { s: 0.0, h },
        })
    }

    // Recover the current slow coordinate from two fast readings and the last command.
    fn observe(&self, last: f64, s: f64, command: f64) -> Result<f64, Error> {
        let prev = self.channels((last + s) * 0.5)?;
        Ok(prev.risk + (1.0 - B) * ((s - last) / (2.0 * A) + prev.cost - command))
    }

    fn prescribe(&self, s: f64, slow: f64, target: f64) -> Result<f64, Error> {
        let next = self.channels((s + target) * 0.5)?;
        Ok((target - s) / (2.0 * A) + next.cost + (next.risk - slow) / (1.0 + B))
    }

    fn step(&self, state: State, u: f64) -> Result<State, Error> {
        let State { s, h } = state;
        if !(-0.61..=0.61).contains(&s)
            || !(-0.45..=0.45).contains(&h)
            || !(-0.53..=0.53).contains(&u)
        {
            return Err(Error::State);
        }
        let (mut lo, mut hi, mut x) = (-8.05, 7.95, s);
        for k in 0..60 {
            let c = self.channels(x)?;
            let loss = (c.risk - h) / (1.0 + B);
            let gap = x - s + A * (c.cost + loss - u);
            if gap.abs() < 3e-14 {
                return Ok(State {
                    s: 2.0 * x - s,
                    h: 2.0 * (h + B * loss) - h,
                });
            }
            if gap > 0.0 {
                hi = x;
            } else {
                lo = x;
            }
            let new = x - gap / (1.0 + A * (c.cost_slope + c.risk_slope / (1.0 + B)));
            x = if k < 10 && lo < new && new < hi {
                new
            } else {
                0.5 * (lo + hi)
            };
        }
        Err(Error::State)
    }
}

/// All laws drive the same physical slot. Both observed laws use a one-tick
/// pre-read and derive the slow estimate from consecutive fast readings.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reset {
    Proportional,
    /// 120 controls from successive fast readings.
    Observer,
    /// 67 feedback controls tracking a locally computed trajectory.
    Planned,
}

fn cap(x: f64, level: f64, shoulder: f64) -> f64 {
    if x.abs() <= level - shoulder {
        return x;
    }
    let gap = (level + shoulder - x.abs()).max(0.0);
    (level - gap * gap / (4.0 * shoulder)).copysign(x)
}

impl Slot<'_> {
    fn erase(&self, policy: Reset) -> Result<State, Error> {
        let mut z = self.state;
        if policy == Reset::Proportional {
            for _ in 0..CLEAR_STEPS {
                z = self.table.step(z, -0.94 * z.s)?;
            }
            return Ok(z);
        }
        let mut last = z.s;
        let mut cmd = 0.0;
        z = self.table.step(z, cmd)?;
        if policy == Reset::Planned {
            let initial = self.table.observe(last, z.s, cmd)?;
            let targets = self.table.plan(z.s, initial)?;
            for (i, target) in targets.into_iter().enumerate() {
                let slow = if i == 0 {
                    initial
                } else {
                    self.table.observe(last, z.s, cmd)?
                };
                cmd = self.table.prescribe(z.s, slow, target)?;
                last = z.s;
                z = self.table.step(z, cmd)?;
            }
            return Ok(z);
        }
        let rest = self.table.channels(0.0)?.risk;
        for i in 0..120 {
            let slow = self.table.observe(last, z.s, cmd)?;
            let target = match i {
                0..6 => (1.0 - 1.0 / f64::from(6 - i)) * z.s,
                119 => 0.0,
                _ => cap(20.0 * (slow - rest - 0.01 * z.s), 0.2, 0.02),
            };
            cmd = cap(
                self.table.prescribe(z.s, slow, target)?,
                /*level*/ 0.528,
                /*shoulder*/ 0.008,
            );
            last = z.s;
            z = self.table.step(z, cmd)?;
        }
        Ok(z)
    }

    /// Drive for 700 physical updates, apply one new drive and allow another
    /// 102 updates before returning. Reject undecided writes before advancing.
    /// On failure the previous state is retained.
    pub fn replace(&mut self, drive: f64) -> Result<(), Error> {
        self.replace_with(drive, Reset::Proportional)
    }

    /// Apply the selected reset law to the current physical state.
    pub fn replace_with(&mut self, drive: f64, policy: Reset) -> Result<(), Error> {
        if !(-0.52..=-0.48).contains(&drive) && !(-5e-7..=5e-7).contains(&drive) {
            return Err(Error::Input);
        }
        let mut z = self.erase(policy)?;
        z = self.table.step(z, drive)?;
        for _ in 1..103 {
            z = self.table.step(z, 0.0)?;
        }
        self.state = z;
        Ok(())
    }

    /// Read one normalized quote, wait the chosen number of zero-drive ticks
    /// and read again. A successful read advances by exactly the specified lag.
    pub fn read(&mut self, lag: usize) -> Result<[f64; 2], Error> {
        if !(34..=38).contains(&lag) {
            return Err(Error::Input);
        }
        let mut z = self.state;
        for _ in 0..lag {
            z = self.table.step(z, 0.0)?;
        }
        let pair = [self.state.s.exp_m1(), z.s.exp_m1()];
        self.state = z;
        Ok(pair)
    }
}
