//! Bounded numeric transport only; no model dispatch, policy choice or authority.
//! New research profile. The existing nonlinear C0 remains in its Python module.
use codex_hepta_ndu::AdmittedCovarianceProfileV1;
use codex_hepta_ndu::ConditionalMomentSampleV1;
use codex_hepta_ndu::CovarianceConventionV1;
use codex_hepta_ndu::FiniteConditionalLawAtomV1;
use codex_hepta_ndu::FiniteLawLinearizationV1;
use codex_hepta_ndu::FiniteLawSensitivityBoundsV1;
use codex_hepta_ndu::NduCovarianceProfileV1;
use codex_hepta_ndu::admit_covariance_profile;
use codex_hepta_ndu::linearize_finite_conditional_law_v1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::io::BufRead;
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::str::FromStr;

const SCHEMA: &str = "ndu.native-c0.numeric.v1";
const MAX_LINE: usize = 2048;
const MAX_COMMANDS: usize = 4096;
const MAX_CONTEXTS: usize = 1024;
const DURATION_MICROS: u64 = 1_000_000;

fn word(s: &str) -> Result<f64, String> {
    if s.len() != 16
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("CanonicalF64Word".into());
    }
    let x = f64::from_bits(u64::from_str_radix(s, 16).map_err(|_| "F64Word")?);
    if !x.is_finite() {
        return Err("NonFinite".into());
    }
    Ok(x)
}
fn bits(x: f64) -> String {
    format!("{:016x}", x.to_bits())
}
fn digest(s: &str) -> Result<Digest32, String> {
    if s.len() != 64
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("CanonicalDigest".into());
    }
    let d = Digest32::from_str(s).map_err(|_| "Digest")?;
    if d.is_zero() {
        return Err("EmptyDigest".into());
    }
    Ok(d)
}
fn integer(s: &str) -> Result<u64, String> {
    let n: u64 = s.parse().map_err(|_| "Integer")?;
    if n == 0 || n.to_string() != s {
        return Err("CanonicalPositiveInteger".into());
    }
    Ok(n)
}
fn profile() -> Result<AdmittedCovarianceProfileV1, String> {
    admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: Digest32::of_bytes(
            b"ndu.native-c0.h1-model-reference-second.increment.d1.u1.v1",
        ),
        driver_dimension: 1,
        utility_dimension: 1,
        convention: CovarianceConventionV1::Increment,
        minimum_increment_eigenvalue: 0.5,
        maximum_condition: 2.0,
        maximum_absolute_sample: 4.0,
        maximum_absolute_z: 2.0,
        maximum_relative_residual: 1e-12,
    })
    .map_err(|e| format!("Profile:{e:?}"))
}
struct Context {
    linearization: FiniteLawLinearizationV1,
    request_digest: Digest32,
}
fn command(
    line: &str,
    sequence: u64,
    contexts: &mut BTreeMap<u64, Context>,
    profile: &AdmittedCovarianceProfileV1,
    hello: &mut bool,
) -> Result<(String, bool), String> {
    let f = line.split('\t').collect::<Vec<_>>();
    if f.len() < 2 || integer(f[1])? != sequence {
        return Err("Sequence".into());
    }
    let request = Digest32::of_bytes(line.as_bytes());
    if !*hello {
        if f != ["HELLO", "1", SCHEMA] {
            return Err("FirstHello".into());
        }
        *hello = true;
        return Ok((
            format!(
                "OK\t1\tHELLO\t{request}\t{SCHEMA}\t{}\t{DURATION_MICROS}\t{MAX_CONTEXTS}\t{MAX_COMMANDS}\tDENY_ALL",
                profile.digest()
            ),
            false,
        ));
    }
    match f[0] {
        "LINEARIZE" if f.len() == 9 => {
            if contexts.len() >= MAX_CONTEXTS {
                return Err("ContextCap".into());
            }
            let conditioning = digest(f[2])?;
            let a = f[3..]
                .iter()
                .map(|s| word(s))
                .collect::<Result<Vec<_>, _>>()?;
            let (q, p, xm, xp, ym, yp) = (a[0], a[1], a[2], a[3], a[4], a[5]);
            let valid_law = (1.0 / 16.0..=15.0 / 16.0).contains(&p)
                && q.to_bits() == (1.0 - p).to_bits()
                && xm < 0.0
                && xp > 0.0
                && (-0.35..=1.0).contains(&ym)
                && (-0.35..=1.0).contains(&yp);
            if !valid_law {
                return Err("FixedInteriorLaw".into());
            }
            // Caller supplies and binds standardized increment words. Numeric
            // admission does not certify caller provenance or force C to one.
            let make = |weight, x, y| FiniteConditionalLawAtomV1 {
                weight,
                sample: ConditionalMomentSampleV1 {
                    conditioning_digest: conditioning,
                    duration_micros: DURATION_MICROS,
                    increment: vec![x],
                    utility: vec![y],
                },
            };
            let atoms = [make(q, xm, ym), make(p, xp, yp)];
            let lin = linearize_finite_conditional_law_v1(
                &atoms,
                request,
                profile,
                FiniteLawSensitivityBoundsV1 {
                    maximum_absolute_direction: 1e6,
                    maximum_absolute_output: 1e6,
                },
            )
            .map_err(|e| format!("Linearize:{e:?}"))?;
            let m = lin.moments();
            let l = lin.law_receipt();
            let z = lin.estimate();
            if l.authority.grants_any() || z.authority.grants_any() {
                return Err("Authority".into());
            }
            let vals = [
                m.mean_increment[0],
                m.mean_utility[0],
                m.covariance[0][0],
                m.cross_moment[0][0],
                z.z[0][0],
                l.normalized_weights[0],
                l.normalized_weights[1],
                l.maximum_weight,
                l.scaled_total_weight,
                l.normalization_residual,
                z.condition_estimate,
                z.increment_eigenvalue_lower_estimate,
                z.maximum_relative_residual,
            ];
            let out = format!(
                "OK\t{sequence}\tLINEARIZE\t{request}\t{sequence}\t{}\t{}\t{}\t{}\tDENY_ALL",
                l.law_digest,
                z.evidence_digest,
                l.receipt_digest,
                vals.iter().map(|v| bits(*v)).collect::<Vec<_>>().join("\t")
            );
            contexts.insert(
                sequence,
                Context {
                    linearization: lin,
                    request_digest: request,
                },
            );
            Ok((out, false))
        }
        "VJP" if f.len() == 6 => {
            let handle = integer(f[2])?;
            let context = contexts.get(&handle).ok_or("UnknownContext")?;
            if digest(f[3])? != context.request_digest {
                return Err("ContextInputMismatch".into());
            }
            let mut seed = context.linearization.zero_cotangent();
            seed.mean_utility[0] = word(f[4])?;
            seed.z[0][0] = word(f[5])?;
            let v = context
                .linearization
                .vjp(&seed)
                .map_err(|e| format!("Vjp:{e:?}"))?;
            if v.authority.grants_any() {
                return Err("Authority".into());
            }
            let vals = [
                v.atoms[0].raw_weight,
                v.atoms[0].increment[0],
                v.atoms[0].utility[0],
                v.atoms[1].raw_weight,
                v.atoms[1].increment[0],
                v.atoms[1].utility[0],
                v.duration_seconds,
                v.maximum_relative_linear_residual,
            ];
            Ok((
                format!(
                    "OK\t{sequence}\tVJP\t{request}\t{handle}\t{}\t{}\t{}\t{}\tDENY_ALL",
                    v.primal_law_digest,
                    v.primal_estimate_digest,
                    v.seed_digest,
                    vals.iter().map(|v| bits(*v)).collect::<Vec<_>>().join("\t")
                ),
                false,
            ))
        }
        "QUIT" if f.len() == 2 => Ok((
            format!(
                "OK\t{sequence}\tQUIT\t{request}\t{}\tDENY_ALL",
                contexts.len()
            ),
            true,
        )),
        _ => Err("UnsupportedCommand".into()),
    }
}
fn run(mut input: impl BufRead, mut output: impl Write) -> Result<(), String> {
    let p = profile()?;
    let mut contexts = BTreeMap::new();
    let mut hello = false;
    for sequence in 1..=MAX_COMMANDS as u64 {
        let mut raw = Vec::new();
        let n = input
            .by_ref()
            .take((MAX_LINE + 1) as u64)
            .read_until(b'\n', &mut raw)
            .map_err(|e| format!("Read:{e}"))?;
        if n == 0 {
            return Err("MissingQuit".into());
        }
        if n > MAX_LINE || raw.last() != Some(&b'\n') || raw.contains(&b'\r') || !raw.is_ascii() {
            return Err("BoundedAsciiLine".into());
        }
        let line = std::str::from_utf8(&raw[..raw.len() - 1]).map_err(|_| "Ascii")?;
        match command(line, sequence, &mut contexts, &p, &mut hello) {
            Ok((text, quit)) => {
                writeln!(output, "{text}").map_err(|e| format!("Write:{e}"))?;
                output.flush().map_err(|e| format!("Flush:{e}"))?;
                if quit {
                    return Ok(());
                }
            }
            Err(e) => {
                // A numerical/parser refusal is a complete returned error,
                // then this process stops. No retry or hidden fallback.
                writeln!(
                    output,
                    "ERR\t{sequence}\t{}\t{e}",
                    Digest32::of_bytes(line.as_bytes())
                )
                .map_err(|x| format!("WriteError:{x}"))?;
                output.flush().map_err(|x| format!("FlushError:{x}"))?;
                return Err(e);
            }
        }
    }
    Err("CommandCap".into())
}
fn main() {
    if std::env::args_os().len() != 1 {
        eprintln!("NoArguments");
        std::process::exit(2);
    }
    if let Err(e) = run(io::stdin().lock(), io::stdout().lock()) {
        eprintln!("{SCHEMA}: {e}");
        std::process::exit(1);
    }
}
