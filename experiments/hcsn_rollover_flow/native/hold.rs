//! Reference for autonomous double-contact memory in normalized log boundary units.
//! Stdin is a cubic table followed by initial displacements. No production IO.
#![forbid(unsafe_code)]
use std::io::Read;
use std::io::{self};
const GAIN: f64 = 1.62;
const EPS: f64 = 0.03;
const GRID: usize = 2048;
const L: usize = GRID * 2;
type State = [f64; 2];
struct Cells {
    table: Vec<[f64; 8]>,
    noise: u64,
}
impl Cells {
    fn rhs(&self, y: State, mode: &str) -> State {
        let [s, h] = y;
        assert!(s.abs() < 1.0);
        if matches!(mode, "cubic" | "fast" | "strong") {
            let gain = match mode {
                "fast" => 1.,
                "strong" => 2.,
                _ => 0.28,
            };
            return [
                gain * s * (1.0 - s / 0.09) * (s / 0.03589418407224778 - 1.0),
                0.0,
            ];
        }
        let z = (1.0 + s) * GRID as f64;
        let j = z.floor() as usize;
        let d = z - j as f64;
        let [a, b, c, e, f, g, u, v] = self.table[j];
        let k = if mode == "no_call" {
            1.0
        } else {
            a + d * (b + d * (c + d * e))
        };
        let r = if mode == "no_run" {
            0.0
        } else {
            GAIN * (f + d * (g + d * (u + d * v)))
        };
        let r = if matches!(mode, "quiet" | "guard" | "reinforced") {
            let center = GAIN * self.table[GRID][4];
            let z = h - center;
            let energy = s * s + z * z / EPS;
            let low = 0.014_f64.powi(2);
            let high = 0.020_f64.powi(2);
            let u = ((energy - low) / (high - low)).clamp(0.0, 1.0);
            let factor = match mode {
                "guard" => 1.68 / GAIN,
                "reinforced" => 1.76 / GAIN,
                _ => 1.0,
            };
            center + factor * u * u * (3.0 - 2.0 * u) * (r - center)
        } else {
            r
        };
        let damp = if mode == "reinforced" {
            let center = GAIN * self.table[GRID][4];
            let e = s * s + (h - center).powi(2) / EPS;
            let u =
                ((e - 0.014_f64.powi(2)) / (0.020_f64.powi(2) - 0.014_f64.powi(2))).clamp(0.0, 1.0);
            1.0 - u * u * (3.0 - 2.0 * u)
        } else {
            0.0
        };
        [-(k + damp) * s - r + h, EPS * (r - h)]
    }
    fn draw(&mut self) -> f64 {
        self.noise ^= self.noise << 13;
        self.noise ^= self.noise >> 7;
        self.noise ^= self.noise << 17;
        (((self.noise >> 11) as f64 / 9007199254740992.0) - 0.5) * 12f64.sqrt()
    }
    fn trajectory(&mut self, kick: f64, mode: &str, n: usize, sigma: f64) -> [f64; 6] {
        let dt = 1.0 / n as f64;
        let h0 = if mode == "no_run" {
            0.0
        } else {
            GAIN * self.table[GRID][4]
        };
        let mut state = [kick, h0];
        let mut reads = [0.0; 6];
        let times = [20, 38, 120, 138, 600, 618];
        let mut i = 0;
        for m in 1..=618 * n {
            let add = |x: State, c: f64| [state[0] + dt * c * x[0], state[1] + dt * c * x[1]];
            let a = self.rhs(state, mode);
            let b = self.rhs(add(a, 0.5), mode);
            let c = self.rhs(add(b, 0.5), mode);
            let d = self.rhs(add(c, 1.0), mode);
            for j in 0..2 {
                state[j] += dt * (a[j] + 2.0 * b[j] + 2.0 * c[j] + d[j]) / 6.0;
            }
            if sigma > 0.0 {
                state[0] += sigma * dt.sqrt() * self.draw();
            }
            if m == times[i] * n {
                reads[i] = state[0];
                i += 1;
            }
        }
        reads
    }
}
fn run() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let mode = &args[1];
    assert!(matches!(
        mode.as_str(),
        "hx" | "no_call"
            | "no_run"
            | "cubic"
            | "fast"
            | "strong"
            | "quiet"
            | "guard"
            | "reinforced"
    ));
    let n = args[2].parse::<usize>().unwrap();
    let sigma = args[3].parse::<f64>().unwrap();
    assert!((1..=32).contains(&n) && (0.0..=0.01).contains(&sigma));
    let mut raw = vec![];
    io::stdin().take(4_000_001).read_to_end(&mut raw)?;
    assert!(raw.len() <= 4_000_000 && raw.len() % 8 == 0);
    let mut xs = raw
        .chunks_exact(8)
        .map(|b| f64::from_le_bytes(b.try_into().unwrap()));
    let mut cell = Cells {
        table: (0..L)
            .map(|_| std::array::from_fn(|_| xs.next().unwrap()))
            .collect(),
        noise: args
            .get(4)
            .map(|v| v.parse::<u64>().unwrap())
            .unwrap_or(0x41ead65),
    };
    for x in xs {
        assert!((0.0..=0.091).contains(&x));
        let [a, b, c, d, e, f] = cell.trajectory(x, mode, n, sigma);
        println!("{a} {b} {c} {d} {e} {f}");
    }
    Ok(())
}
fn main() {
    run().unwrap();
}
