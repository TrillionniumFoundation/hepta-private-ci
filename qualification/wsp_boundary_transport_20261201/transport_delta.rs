// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! A one-time boundary-switch value certificate in the old physical grid.
//! This does not certify a time-varying neural controller or market law.
mod band;
mod linear;
mod physical;
mod transport;
use band::Band;
use linear::Answer;
use linear::System;
use std::env;
use std::fs;
use std::io::Read;
use std::io::Write;
macro_rules! need {
    ($p:expr,$m:expr) => {
        if !$p {
            return Err($m.into());
        }
    };
}
struct Reader<'a> {
    b: &'a [u8],
    at: usize,
}
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Answer<[u8; N]> {
        let end = self.at.checked_add(N).ok_or("offset overflow")?;
        need!(end <= self.b.len(), "truncated input");
        let x = self.b[self.at..end]
            .try_into()
            .map_err(|_| "invalid slice")?;
        self.at = end;
        Ok(x)
    }
    fn word(&mut self) -> Answer<usize> {
        Ok(u32::from_le_bytes(self.take()?) as usize)
    }
    fn num(&mut self) -> Answer<f64> {
        let x = f64::from_le_bytes(self.take()?);
        need!(x.is_finite(), "nonfinite input");
        Ok(x)
    }
}
fn component(reader: &mut Reader<'_>, kind: usize) -> Answer<System> {
    let p = match kind {
        1 => [reader.num()?, reader.num()?, reader.num()?, reader.num()?],
        2 => {
            let drive = reader.num()? as f32;
            let raw_cost = reader.num()? as f32;
            let absolute = reader.num()?;
            need!(
                drive.is_finite() && raw_cost.is_finite(),
                "invalid source F32 input"
            );
            let mu = (-0.2_f32 + 0.15_f32 * drive.tanh()) as f64;
            let cost = (0.15_f32 + 0.02_f32 * (raw_cost + 0.15_f32 * drive).tanh()) as f64;
            [mu, physical::qvi(mu, cost, absolute)?, cost, absolute]
        }
        _ => return Err("unknown component kind".into()),
    };
    let (m, r) = physical::coefficients(p)?;
    Ok(System {
        n: 10,
        m,
        r,
        w: vec![1.0; 10],
        shift: vec![0.0; 10],
        physical: p,
    })
}
fn product_difference(a: f64, b: f64, c: f64, d: f64) -> Answer<Band> {
    if (a == c && b == d) || (a == d && b == c) {
        return Ok(Band::point(0.0));
    }
    Band::point(a)
        .mul(Band::point(b))?
        .sub(Band::point(c).mul(Band::point(d))?)
}
fn numbers(out: &mut Vec<u8>, xs: &[f64]) {
    for x in xs {
        out.extend_from_slice(&x.to_le_bytes());
    }
}
fn bands(out: &mut Vec<u8>, xs: &[Band]) {
    for x in xs {
        numbers(out, &[x.lo, x.hi]);
    }
}
fn run() -> Answer<()> {
    let args: Vec<_> = env::args().collect();
    need!(args.len() == 3, "usage: transport_delta INPUT OUTPUT");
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
        .take(65537)
        .read_to_end(&mut input)
        .map_err(|e| e.to_string())?;
    need!(input.len() <= 65536, "input byte budget");
    let mut reader = Reader { b: &input, at: 0 };
    need!(&reader.take::<8>()? == b"HTDPv001", "invalid magic");
    let count = reader.word()?;
    need!((1..=128).contains(&count), "case count budget");
    let mut out = b"HTDOv001".to_vec();
    out.extend_from_slice(&(count as u32).to_le_bytes());
    for case in 0..count {
        let kind = reader.word()?;
        let old = component(&mut reader, kind)?;
        let new = component(&mut reader, kind)?;
        let vb = linear::value(&old)?;
        let vc = linear::value(&new)?;
        let (k, charge) = transport::build(old.physical[1], new.physical[1], new.physical[2])?;
        let reward: Vec<_> = new.r.iter().copied().map(Band::point).collect();
        let charge_band: Vec<_> = charge.iter().copied().map(Band::point).collect();
        let mut a = Vec::with_capacity(10);
        let mut direct = Vec::with_capacity(10);
        let mut guess = Vec::with_capacity(10);
        for i in 0..10 {
            let mut rhs = linear::dot(&k[i * 10..i * 10 + 10], &reward)?
                .sub(Band::point(old.r[i]))?
                .sub(linear::dot(&old.m[i * 10..i * 10 + 10], &charge_band)?)?;
            for j in 0..10 {
                let mut commutator = Band::point(0.0);
                for t in 0..10 {
                    commutator = commutator.add(product_difference(
                        old.m[i * 10 + t],
                        k[t * 10 + j],
                        k[i * 10 + t],
                        new.m[t * 10 + j],
                    )?)?;
                }
                rhs = rhs.add(commutator.mul(vc.values[j])?)?;
            }
            a.push(rhs);
            direct.push(
                linear::dot(&k[i * 10..i * 10 + 10], &vc.values)?
                    .sub(Band::point(charge[i]))?
                    .sub(vb.values[i])?,
            );
            guess.push(
                (0..10).map(|j| k[i * 10 + j] * vc.approx[j]).sum::<f64>()
                    - charge[i]
                    - vb.approx[i],
            );
        }
        let mut coupled = linear::enclose(&old, &vb.e, &a, &guess)?;
        let apos = a.iter().all(|x| x.lo >= 0.0);
        if apos {
            for x in &mut coupled {
                x.lo = x.lo.max(0.0);
            }
        }
        let mut joint: Vec<_> = coupled
            .iter()
            .zip(&direct)
            .map(|(x, y)| x.intersect(*y))
            .collect::<Answer<_>>()?;
        let identity = (0..100).all(|i| k[i] == if i / 10 == i % 10 { 1.0 } else { 0.0 });
        if identity && charge.iter().all(|x| *x == 0.0) && old.m == new.m && old.r == new.r {
            joint.fill(Band::point(0.0));
        }
        let ni = joint.iter().all(|x| x.lo >= 0.0);
        out.extend_from_slice(&[u8::from(ni), u8::from(apos)]);
        for (s, v) in [(&old, &vb), (&new, &vc)] {
            numbers(&mut out, &s.physical);
            numbers(&mut out, &s.m);
            numbers(&mut out, &s.r);
            numbers(&mut out, &v.approx);
            bands(&mut out, &v.e);
            bands(&mut out, &v.values);
        }
        numbers(&mut out, &k);
        numbers(&mut out, &charge);
        numbers(&mut out, &guess);
        for rows in [&a, &direct, &coupled, &joint] {
            bands(&mut out, rows);
        }
        println!("{{\"case\":{case},\"old_frame_switch_noninferior\":{ni},\"physical_frames_differ\":{}}}",old.physical[1]!=new.physical[1]);
    }
    need!(reader.at == input.len(), "trailing input bytes");
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[2])
        .map_err(|e| e.to_string())?;
    file.write_all(&out).map_err(|e| e.to_string())?;
    file.sync_all().map_err(|e| e.to_string())?;
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        println!("{{\"case\":{case},\"old_frame_switch_noninferior\":{ni},\"physical_frames_differ\":{}}}",old.physical[1]!=new.physical[1]);
        std::process::exit(2);
    }
}
