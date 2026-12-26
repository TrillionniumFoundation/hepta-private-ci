//! Reconstruct a finite conditional law with the unmodified Hepta shadow Z solver.
#![forbid(unsafe_code)]
mod conditional_moments;
mod covariance;
mod covariance_profile;
use codex_hepta_types::{AuthorityPosture, Digest32};
use conditional_moments::{ConditionalMomentSampleV1, estimate_conditional_moments};
pub use conditional_moments::ConditionalMomentsV1;
use covariance::solve_backward_regression;
pub use covariance_profile::{AdmittedCovarianceProfileV1, CovarianceConventionV1, CovarianceError};
use covariance_profile::{NduCovarianceProfileV1, admit_covariance_profile};
use std::error::Error;
use std::io::{self, BufRead, Read};
type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn solve(line: &str) -> Result<()> {
    let mut fields = line.split_ascii_whitespace();
    let n: usize = fields.next().ok_or("count")?.parse()?;
    let rate: u8 = fields.next().ok_or("convention")?.parse()?;
    let lambda: f64 = fields.next().ok_or("weight")?.parse()?;
    let eps: f64 = fields.next().ok_or("scale")?.parse()?;
    if !(2..=33).contains(&n) || rate > 1 || !(0.0..=1.0).contains(&lambda)
        || !(0.000001..=1.0).contains(&eps) {
        return Err("domain".into());
    }
    let values: Vec<f64> = fields.map(str::parse).collect::<std::result::Result<_,_>>()?;
    if values.len() != 2*n || !values.iter().all(|u| u.is_finite()) {
        return Err("shape".into());
    }
    let (p,y) = values.split_at(n);
    if !p.iter().all(|x| *x > 0.) || (p.iter().sum::<f64>()-1.).abs()>1e-11
        || !y.iter().all(|x| x.abs()<=8.) {
        return Err("probability or value".into());
    }
    let profile = admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: Digest32::of_bytes(b"utility per centered indicator, 250000 us"),
        driver_dimension: n-1, utility_dimension: 1,
        convention: if rate==0 {CovarianceConventionV1::Increment} else {CovarianceConventionV1::RatePerSecond},
        minimum_increment_eigenvalue:1e-9, maximum_condition:1e6,
        maximum_absolute_sample:256.,maximum_absolute_z:32.,maximum_relative_residual:1e-9,
    })?;
    let mean: f64 = p.iter().zip(y).map(|(a,b)| a*b).sum();
    let centers: Vec<Vec<f64>> = (0..n).map(|i| (0..n-1).map(|j| {
        let unit = if i==j {1.} else {0.};
        unit-p[j]
    }).collect()).collect();
    // Paired quadrature preserves population covariance and cross moments
    // for unequal p. This is not a claim of 2n independent observations.
    let mut samples=Vec::with_capacity(2*n);
    for i in 0..n {
        for sign in [-1.,1.] {
            let factor=sign*(p[i]*n as f64).sqrt();
            samples.push(ConditionalMomentSampleV1 {
                conditioning_digest:Digest32::of_bytes(b"one predeclared conditional stratum"),
                duration_micros:250000,
                increment:centers[i].iter().map(|x| x*factor).collect(),
                utility:vec![(y[i]-mean)*factor],
            });
        }
    }
    let moments=estimate_conditional_moments(&samples,Digest32::of_bytes(line.as_bytes()),&profile)?;
    let est=solve_backward_regression(&moments,&profile)?;
    if est.authority!=AuthorityPosture::DENY_ALL || est.covariance_profile_digest!=profile.digest() {
        return Err("authority or profile".into());
    }
    let mut err=0f64;
    let mut downside=0f64;
    for i in 0..n {
        let v:f64=centers[i].iter().zip(&est.z[0]).map(|(a,b)|a*b).sum();
        err=err.max((mean+v-y[i]).abs());
        downside+=p[i]*v.min(0.).powi(2);
    }
    if err>1e-9 {return Err("reconstruction".into());}
    let u=mean-lambda*((eps*eps+downside).sqrt()-eps);
    print!("{u:.17e} {err:.17e} {:.17e} {:.17e} {:.17e}",est.condition_estimate,
            est.increment_eigenvalue_lower_estimate,est.maximum_relative_residual);
    for z in &est.z[0] {print!(" {z:.17e}");}
    println!();
    Ok(())
}

fn main() -> Result<()> {
    let stdin=io::stdin();
    for (i,line) in stdin.lock().take(16_777_217).lines().enumerate() {
        let line=line?;
        if i>=65536 || line.len()>4096 {return Err("size".into());}
        solve(&line)?;
    }
    Ok(())
}
