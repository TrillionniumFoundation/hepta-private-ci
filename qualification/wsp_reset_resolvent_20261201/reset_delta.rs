// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Offline M-matrix certificates for discounted reset component values.
//! Inputs are nominal F64 coefficients; no trading, tensor provenance or NDU authority.
mod band;
mod physical;
use band::Band;
use std::env;
use std::fs;
use std::io::Read;
use std::io::Write;
type Answer<T> = Result<T, String>;
macro_rules! need {
    ($p:expr,$m:expr) => {
        if !$p {
            return Err($m.into());
        }
    };
}
struct Reader<'a> {
    bytes: &'a [u8],
    at: usize,
}
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Answer<[u8; N]> {
        let end = self.at.checked_add(N).ok_or("offset overflow")?;
        need!(end <= self.bytes.len(), "truncated input");
        let out = self.bytes[self.at..end]
            .try_into()
            .map_err(|_| "invalid slice")?;
        self.at = end;
        Ok(out)
    }
    fn word(&mut self) -> Answer<usize> {
        Ok(u32::from_le_bytes(self.take()?) as usize)
    }
    fn number(&mut self) -> Answer<f64> {
        let x = f64::from_le_bytes(self.take()?);
        need!(x.is_finite(), "nonfinite input");
        Ok(x)
    }
    fn vector(&mut self, n: usize) -> Answer<Vec<f64>> {
        (0..n).map(|_| self.number()).collect()
    }
}
struct System {
    n: usize,
    m: Vec<f64>,
    r: Vec<f64>,
    w: Vec<f64>,
    shift: Vec<f64>,
    physical: [f64; 4],
}
struct ValueProof {
    approx: Vec<f64>,
    e: Vec<Band>,
    values: Vec<Band>,
}
fn dot(row: &[f64], v: &[Band]) -> Answer<Band> {
    let mut out = Band::point(0.0);
    for (a, b) in row.iter().zip(v) {
        out = out.add(Band::point(*a).mul(*b)?)?;
    }
    Ok(out)
}
fn solve(s: &System) -> Answer<Vec<f64>> {
    let n = s.n;
    let mut a = s.m.clone();
    let mut b = s.r.clone();
    for k in 0..n {
        let pivot = (k..n)
            .max_by(|i, j| a[i * n + k].abs().total_cmp(&a[j * n + k].abs()))
            .ok_or("empty pivot")?;
        need!(
            a[pivot * n + k].abs() >= f64::MIN_POSITIVE,
            "singular numeric pivot"
        );
        for j in 0..n {
            a.swap(k * n + j, pivot * n + j);
        }
        b.swap(k, pivot);
        for i in k + 1..n {
            let factor = a[i * n + k] / a[k * n + k];
            for j in k + 1..n {
                a[i * n + j] -= factor * a[k * n + j];
            }
            a[i * n + k] = 0.0;
            b[i] -= factor * b[k];
        }
    }
    for i in (0..n).rev() {
        for j in i + 1..n {
            b[i] -= a[i * n + j] * b[j];
        }
        b[i] /= a[i * n + i];
    }
    for (v, shift) in b.iter_mut().zip(&s.shift) {
        *v += shift;
    }
    need!(
        b.iter().all(|x| x.is_finite()),
        "nonfinite numeric solution"
    );
    Ok(b)
}
fn proper(s: &System) -> Answer<Vec<Band>> {
    need!(s.w.iter().all(|x| *x > 0.0), "positive potential required");
    for i in 0..s.n {
        for j in 0..s.n {
            need!(
                if i == j {
                    s.m[i * s.n + j] > 0.0
                } else {
                    s.m[i * s.n + j] <= 0.0
                },
                "M must have positive diagonal and nonpositive off-diagonal"
            );
        }
    }
    let w: Vec<_> = s.w.iter().copied().map(Band::point).collect();
    let e: Vec<_> = (0..s.n)
        .map(|i| dot(&s.m[i * s.n..(i + 1) * s.n], &w))
        .collect::<Answer<_>>()?;
    need!(
        e.iter().all(|x| x.lo > 0.0),
        "positive inverse potential not certified"
    );
    Ok(e)
}
fn enclose(s: &System, e: &[Band], rhs: &[Band], approx: &[f64]) -> Answer<Vec<Band>> {
    let point: Vec<_> = approx.iter().copied().map(Band::point).collect();
    let mut down = 0.0_f64;
    let mut up = 0.0_f64;
    for i in 0..s.n {
        let residual = rhs[i].sub(dot(&s.m[i * s.n..(i + 1) * s.n], &point)?)?;
        if residual.lo < 0.0 {
            down = down.max((-residual.lo / e[i].lo).next_up());
        }
        if residual.hi > 0.0 {
            up = up.max((residual.hi / e[i].lo).next_up());
        }
    }
    (0..s.n)
        .map(|i| {
            let error = Band::checked(-down, up)?.mul(Band::point(s.w[i]))?;
            let mut result = Band::point(approx[i]).add(error)?;
            if (0..s.n).all(|j| i == j || s.m[i * s.n + j] == 0.0) {
                result = result.intersect(rhs[i].positive_div(s.m[i * s.n + i])?)?;
            }
            Ok(result)
        })
        .collect()
}
fn value(s: &System) -> Answer<ValueProof> {
    let e = proper(s)?;
    let approx = solve(s)?;
    let rhs: Vec<_> = s.r.iter().copied().map(Band::point).collect();
    let values = enclose(s, &e, &rhs, &approx)?;
    Ok(ValueProof { approx, e, values })
}
fn system(reader: &mut Reader<'_>, kind: usize, n: usize) -> Answer<System> {
    let (m, r, parameters) = match kind {
        0 => (reader.vector(n * n)?, reader.vector(n)?, [0.0; 4]),
        1 => {
            let p = [
                reader.number()?,
                reader.number()?,
                reader.number()?,
                reader.number()?,
            ];
            let (m, r) = physical::coefficients(p)?;
            (m, r, p)
        }
        2 => {
            let drive = reader.number()? as f32;
            let raw_cost = reader.number()? as f32;
            let absolute = reader.number()?;
            need!(
                drive.is_finite() && raw_cost.is_finite(),
                "invalid source F32 input"
            );
            let mu = (-0.2_f32 + 0.15_f32 * drive.tanh()) as f64;
            let cost = (0.15_f32 + 0.02_f32 * (raw_cost + 0.15_f32 * drive).tanh()) as f64;
            let boundary = physical::qvi(mu, cost, absolute)?;
            let p = [mu, boundary, cost, absolute];
            let (m, r) = physical::coefficients(p)?;
            (m, r, p)
        }
        _ => return Err("unknown component kind".into()),
    };
    Ok(System {
        n,
        m,
        r,
        w: reader.vector(n)?,
        shift: reader.vector(n)?,
        physical: parameters,
    })
}
fn numbers(output: &mut Vec<u8>, xs: &[f64]) {
    for x in xs {
        output.extend_from_slice(&x.to_le_bytes());
    }
}
fn bands(output: &mut Vec<u8>, xs: &[Band]) {
    for b in xs {
        numbers(output, &[b.lo, b.hi]);
    }
}
fn run() -> Answer<()> {
    let args: Vec<_> = env::args().collect();
    need!(args.len() == 3, "usage: reset_delta INPUT OUTPUT");
    need!(
        !std::path::Path::new(&args[2]).exists(),
        "output already exists"
    );
    let tiny = std::hint::black_box(f64::from_bits(1));
    let one = std::hint::black_box(1.0_f64);
    let normal = std::hint::black_box(f64::MIN_POSITIVE);
    let half = std::hint::black_box(0.5_f64);
    need!(
        (tiny * one).to_bits() == 1 && (normal * half).to_bits() == 1_u64 << 51,
        "gradual underflow required"
    );
    let mut input = Vec::new();
    fs::File::open(&args[1])
        .map_err(|e| e.to_string())?
        .take(2 * 1024 * 1024 + 1)
        .read_to_end(&mut input)
        .map_err(|e| e.to_string())?;
    need!(input.len() <= 2 * 1024 * 1024, "input byte budget");
    let mut reader = Reader {
        bytes: &input,
        at: 0,
    };
    need!(&reader.take::<8>()? == b"HRDPv001", "invalid magic");
    let count = reader.word()?;
    need!((1..=256).contains(&count), "case count budget");
    let mut output = b"HRDOv001".to_vec();
    output.extend_from_slice(&(count as u32).to_le_bytes());
    for case in 0..count {
        let kind = reader.word()?;
        let n = reader.word()?;
        need!(
            (1..=12).contains(&n) && (kind == 0 || n == 10),
            "dimension outside profile"
        );
        let old = system(&mut reader, kind, n)?;
        let new = system(&mut reader, kind, n)?;
        need!(
            kind == 0 || old.physical[1] == new.physical[1],
            "physical coordinate-frame changed; transport certificate required"
        );
        let old_proof = value(&old)?;
        let new_proof = value(&new)?;
        let mut a = Vec::with_capacity(n);
        for i in 0..n {
            let mut row = Band::point(new.r[i]).sub(Band::point(old.r[i]))?;
            for j in 0..n {
                let coefficient =
                    Band::point(old.m[i * n + j]).sub(Band::point(new.m[i * n + j]))?;
                row = row.add(coefficient.mul(old_proof.values[j])?)?;
            }
            a.push(row);
        }
        let guess: Vec<_> = new_proof
            .approx
            .iter()
            .zip(&old_proof.approx)
            .map(|(x, y)| x - y)
            .collect();
        let mut coupled = enclose(&new, &new_proof.e, &a, &guess)?;
        let positive_advantage = a.iter().all(|x| x.lo >= 0.0);
        if positive_advantage {
            // Inverse positivity proves this bound independently of numeric residuals.
            for x in &mut coupled {
                x.lo = x.lo.max(0.0);
            }
        }
        let direct: Vec<_> = new_proof
            .values
            .iter()
            .zip(&old_proof.values)
            .map(|(x, y)| x.sub(*y))
            .collect::<Answer<_>>()?;
        let mut joint: Vec<_> = coupled
            .iter()
            .zip(&direct)
            .map(|(x, y)| x.intersect(*y))
            .collect::<Answer<_>>()?;
        if old.m == new.m && old.r == new.r {
            joint.fill(Band::point(0.0));
        }
        let ni = joint.iter().all(|x| x.lo >= 0.0);
        output.extend_from_slice(&(n as u32).to_le_bytes());
        output.extend_from_slice(&[u8::from(ni), u8::from(positive_advantage)]);
        for (s, v) in [(&old, &old_proof), (&new, &new_proof)] {
            numbers(&mut output, &s.physical);
            numbers(&mut output, &s.m);
            numbers(&mut output, &s.r);
            numbers(&mut output, &s.w);
            numbers(&mut output, &v.approx);
            bands(&mut output, &v.e);
            bands(&mut output, &v.values);
        }
        for rows in [&a, &direct, &coupled, &joint] {
            bands(&mut output, rows);
        }
        println!("{{\"case\":{case},\"states\":{n},\"all_state_component_noninferior\":{ni},\"nonnegative_advantage_theorem\":{positive_advantage}}}");
    }
    need!(reader.at == input.len(), "trailing input bytes");
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[2])
        .map_err(|e| e.to_string())?;
    file.write_all(&output).map_err(|e| e.to_string())?;
    file.sync_all().map_err(|e| e.to_string())?;
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("REFUSED: {e}");
        std::process::exit(2);
    }
}
