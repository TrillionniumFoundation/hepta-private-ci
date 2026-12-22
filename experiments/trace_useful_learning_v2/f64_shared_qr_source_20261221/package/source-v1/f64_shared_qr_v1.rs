//! Frozen 23-column / two-gain least squares, shared orthogonal elimination.
//! Research candidate only. No model, label/target construction, or owner call.
//! This binary never reads exact oracle coefficients or chooses from them.
use std::env;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;
const N: usize = 2560;
const P: usize = 23;
const F: usize = 21;
const FREE: [usize; F] = [0,1,2,3,4,5,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22];
const GAINS: [usize; 2] = [6,7];
const FLOOR: f64 = 1.0e-8;
const RANK_REL: f64 = 64.0 * ((N + P) as f64) * f64::EPSILON;
const SCALE_EXP_LIMIT: i32 = 500;
type Res<T> = Result<T, String>;
#[derive(Clone, Default)]
struct Meter {
    input_values: u64, finite_checks: u64, adds: u64, subtracts: u64,
    products: u64, divides: u64, square_roots: u64, norm_calls: u64,
    norm_values: u64, dot_calls: u64, dot_terms: u64, pivot_columns: u64,
    column_swaps: u64, reflections: u64, qr_started: u64, qr_completed: u64,
    long_rhs_started: u64, long_rhs_completed: u64,
    small_rhs_completed: u64, face_started: u64, face_completed: u64,
    residual_rows: u64, output_coefficients: u64,
}
impl Meter {
    fn json(&self) -> String {
        format!(concat!("{{\"input_values\":{},\"finite_checks\":{},\"adds\":{},",
          "\"subtracts\":{},\"products\":{},\"divides\":{},\"square_roots\":{},",
          "\"norm_calls\":{},\"norm_values\":{},\"dot_calls\":{},\"dot_terms\":{},",
          "\"pivot_columns\":{},\"column_swaps\":{},\"reflections\":{},",
          "\"qr_started\":{},\"qr_completed\":{},\"long_rhs_started\":{},",
          "\"long_rhs_completed\":{},\"small_rhs_completed\":{},",
          "\"face_started\":{},\"face_completed\":{},\"residual_rows\":{},",
          "\"output_coefficients\":{}}}"),
          self.input_values,self.finite_checks,self.adds,self.subtracts,self.products,
          self.divides,self.square_roots,self.norm_calls,self.norm_values,
          self.dot_calls,self.dot_terms,self.pivot_columns,self.column_swaps,
          self.reflections,self.qr_started,self.qr_completed,self.long_rhs_started,
          self.long_rhs_completed,self.small_rhs_completed,self.face_started,
          self.face_completed,self.residual_rows,self.output_coefficients)
    }
}
fn finite(x: f64, label: &str, m: &mut Meter) -> Res<f64> {
    m.finite_checks += 1;
    if x.is_finite() { Ok(x) } else { Err(format!("nonfinite: {label}")) }
}
#[derive(Default)]
struct Sum { sum: f64, correction: f64 }
impl Sum {
    fn add(&mut self, x: f64, m: &mut Meter) {
        let t = self.sum + x; m.adds += 1;
        let q = if self.sum.abs() >= x.abs() {
            m.subtracts += 1; m.adds += 1; (self.sum - t) + x
        } else {
            m.subtracts += 1; m.adds += 1; (x - t) + self.sum
        };
        self.correction += q; m.adds += 1; self.sum = t;
    }
    fn finish(self, m: &mut Meter) -> Res<f64> {
        m.adds += 1; finite(self.sum + self.correction, "compensated sum", m)
    }
}
fn dot<I: Iterator<Item=(f64,f64)>>(pairs: I, m: &mut Meter) -> Res<f64> {
    m.dot_calls += 1;
    let mut s = Sum::default();
    for (a,b) in pairs {
        m.dot_terms += 1; m.products += 1; s.add(a*b, m);
    }
    s.finish(m)
}
fn norm<I>(values: I, m: &mut Meter) -> Res<f64>
where I: Iterator<Item=f64> + Clone {
    m.norm_calls += 1;
    let mut scale = 0.0_f64;
    for x in values.clone() {
        m.norm_values += 1; finite(x, "norm input", m)?; scale = scale.max(x.abs());
    }
    if scale == 0.0 { return Ok(0.0); }
    let mut s = Sum::default();
    for x in values {
        m.norm_values += 1; m.divides += 1; m.products += 1;
        let r = x / scale; s.add(r*r, m);
    }
    let square = s.finish(m)?;
    if square < 0.0 { return Err("negative scaled squared norm".into()); }
    m.square_roots += 1; m.products += 1;
    finite(scale * square.sqrt(), "norm output", m)
}
fn power(e: i32) -> Res<f64> {
    if !(-1000..=1000).contains(&e) { return Err("power exponent bound".into()); }
    Ok(f64::from_bits(((e + 1023) as u64) << 52))
}
fn scale_exponent(maximum: f64, target: bool) -> Res<i32> {
    if !maximum.is_finite() || maximum < 0.0 { return Err("invalid column maximum".into()); }
    if maximum == 0.0 {
        return if target { Ok(0) } else { Err("zero column; rank not qualified".into()) };
    }
    let stored = ((maximum.to_bits() >> 52) & 0x7ff) as i32;
    if stored == 0 { return Err("subnormal maximum outside scaling profile".into()); }
    let e = stored - 1022;
    if e.abs() > SCALE_EXP_LIMIT { return Err("column exponent outside frozen range".into()); }
    Ok(e)
}
fn quote(s: &str) -> String {
    let mut r = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => r.push_str("\\\""), '\\' => r.push_str("\\\\"),
            '\n' => r.push_str("\\n"), '\r' => r.push_str("\\r"), '\t' => r.push_str("\\t"),
            c if c <= '\u{1f}' => r.push_str(&format!("\\u{:04x}", c as u32)),
            c => r.push(c),
        }
    }
    r.push('"'); r
}
fn write_new(path: &Path, bytes: &[u8]) -> Res<()> {
    if bytes.len() > 4 * 1024 * 1024 { return Err("per-file output bound".into()); }
    let mut f = OpenOptions::new().create_new(true).write(true).open(path)
        .map_err(|e| format!("create {}: {e}", path.display()))?;
    f.write_all(bytes).and_then(|_| f.sync_all()).map_err(|e| e.to_string())
}
fn write_json(path: &Path, text: String) -> Res<()> {
    write_new(path, format!("{text}\n").as_bytes())
}
fn vector_bytes(values: &[f64]) -> Vec<u8> {
    let mut raw = Vec::with_capacity(values.len()*8);
    for x in values { raw.extend_from_slice(&x.to_le_bytes()); } raw
}
fn read_rows(path: &Path, m: &mut Meter) -> Res<Vec<[f64; P+1]>> {
    let meta = fs::symlink_metadata(path).map_err(|e| e.to_string())?;
    if !meta.is_file() || meta.len() != (N*(P+1)*8) as u64 {
        return Err("frozen row file type or exact length".into());
    }
    let mut raw = Vec::with_capacity(meta.len() as usize);
    File::open(path).map_err(|e| e.to_string())?.read_to_end(&mut raw).map_err(|e| e.to_string())?;
    if raw.len() != N*(P+1)*8 { return Err("row file changed while reading".into()); }
    let mut rows = Vec::with_capacity(N);
    for row in raw.chunks_exact((P+1)*8) {
        let mut values = [0.0_f64; P+1];
        for (j,b) in row.chunks_exact(8).enumerate() {
            let a: [u8;8] = b.try_into().map_err(|_| "input scalar width")?;
            values[j] = finite(f64::from_le_bytes(a), "input scalar", m)?;
            m.input_values += 1;
        }
        rows.push(values);
    }
    if rows.len() != N { return Err("frozen row count".into()); } Ok(rows)
}

struct Qr {
    matrix: Vec<f64>, rows: usize, cols: usize, factors: usize,
    permutation: Vec<usize>, threshold: f64, diagonal: Vec<f64>,
}
fn factor(mut a: Vec<f64>, rows: usize, cols: usize, factors: usize,
          mut permutation: Vec<usize>, base_norm: f64, m: &mut Meter) -> Res<Qr> {
    m.qr_started += 1;
    if rows < factors || a.len() != rows*cols || factors > cols ||
       permutation.len() != factors || !(base_norm > 0.0 && base_norm.is_finite()) {
        return Err("QR shape or scale".into());
    }
    let threshold = RANK_REL * base_norm; m.products += 1;
    finite(threshold,"rank threshold",m)?;
    let mut diagonal = Vec::with_capacity(factors);
    for k in 0..factors {
        let mut pivot = k; let mut best = -1.0_f64;
        for j in k..factors {
            let value = norm((k..rows).map(|i| a[i*cols+j]),m)?;
            m.pivot_columns += 1;
            if value > best || (value == best && permutation[j] < permutation[pivot]) {
                best = value; pivot = j;
            }
        }
        if best <= threshold {
            return Err(format!("numerical rank guard k={k} norm={best:.17e} threshold={threshold:.17e}"));
        }
        if pivot != k {
            for i in 0..rows { a.swap(i*cols+k, i*cols+pivot); }
            permutation.swap(k,pivot); m.column_swaps += 1;
        }
        let x0 = a[k*cols+k];
        let alpha = if x0 >= 0.0 { -best } else { best };
        m.subtracts += 1;
        let divisor = finite(x0-alpha, "Householder divisor",m)?;
        if divisor == 0.0 { return Err("zero Householder divisor".into()); }
        m.subtracts += 1; m.divides += 1;
        let tau = finite((alpha-x0)/alpha,"Householder tau",m)?;
        for i in k+1..rows {
            m.divides += 1;
            a[i*cols+k] = finite(a[i*cols+k]/divisor,"Householder vector",m)?;
        }
        a[k*cols+k] = alpha;
        for j in k+1..cols {
            let mut sum = Sum::default(); sum.add(a[k*cols+j],m);
            for i in k+1..rows {
                m.products += 1; sum.add(a[i*cols+k]*a[i*cols+j],m);
            }
            m.products += 1;
            let amount = finite(tau*sum.finish(m)?,"Householder projection",m)?;
            m.subtracts += 1;
            a[k*cols+j] = finite(a[k*cols+j]-amount,"Householder top",m)?;
            for i in k+1..rows {
                m.products += 1; m.subtracts += 1;
                a[i*cols+j] = finite(a[i*cols+j]-a[i*cols+k]*amount,"Householder tail",m)?;
            }
        }
        m.reflections += 1; diagonal.push(alpha);
    }
    m.qr_completed += 1;
    Ok(Qr{matrix:a, rows, cols, factors, permutation, threshold, diagonal})
}
fn upper_solve(qr: &Qr, rhs: &[f64], long: bool, m: &mut Meter) -> Res<Vec<f64>> {
    if rhs.len() != qr.factors { return Err("triangular RHS shape".into()); }
    if long { m.long_rhs_started += 1; }
    let mut out = vec![0.0; qr.factors];
    for i in (0..qr.factors).rev() {
        let d = qr.matrix[i*qr.cols+i];
        if d.abs() <= qr.threshold { return Err("triangular rank guard".into()); }
        let sum = dot((i+1..qr.factors).map(|j| (qr.matrix[i*qr.cols+j],out[j])),m)?;
        m.subtracts += 1; m.divides += 1;
        out[i] = finite((rhs[i]-sum)/d,"triangular solution",m)?;
    }
    if long { m.long_rhs_completed += 1; } else { m.small_rhs_completed += 1; }
    Ok(out)
}
struct Shared {
    qr: Qr, exponents: [i32;P+1],
    v: Vec<f64>, r0: Vec<f64>, r1: Vec<f64>,
    tail0: Vec<f64>, tail1: Vec<f64>, target: Vec<f64>,
    floor: [f64;2], gain_base: f64, gain_threshold: f64, gain0_norm: f64, gain1_norm: f64,
}
fn prepare(rows: &[[f64;P+1]], m: &mut Meter) -> Res<Shared> {
    if rows.len() != N { return Err("prepare exact row count".into()); }
    let mut exponents = [0_i32;P+1];
    for j in 0..P+1 {
        let maximum = rows.iter().fold(0.0_f64,|v,r|v.max(r[j].abs()));
        exponents[j] = scale_exponent(maximum,j==P)?;
    }
    let mut scaled = Vec::with_capacity(N);
    let scales: Vec<f64> = exponents.iter().map(|e|power(-e)).collect::<Res<_>>()?;
    for row in rows {
        let mut s = [0.0_f64;P+1];
        for j in 0..P+1 {
            m.products += 1; s[j] = finite(row[j]*scales[j],"column scaling",m)?;
            m.products += 1;
            let restored = finite(s[j]*power(exponents[j])?,"scaling round trip",m)?;
            if restored.to_bits() != row[j].to_bits() {
                return Err("power-of-two scaling changed an input bit".into());
            }
        }
        scaled.push(s);
    }
    let mut a = Vec::with_capacity(N*(F+3));
    for row in &scaled {
        for j in FREE { a.push(row[j]); }
        a.extend_from_slice(&[row[6],row[7],row[P]]);
    }
    let mut base = 0.0_f64;
    for j in FREE { base=base.max(norm(scaled.iter().map(|r|r[j]),m)?); }
    let gain_base = norm(scaled.iter().map(|r|r[6]),m)?
        .max(norm(scaled.iter().map(|r|r[7]),m)?);
    let qr = factor(a,N,F+3,F,FREE.to_vec(),base,m)?;
    let first = |c:usize| (0..F).map(|i|qr.matrix[i*qr.cols+c]).collect::<Vec<_>>();
    let v = upper_solve(&qr,&first(F+2),true,m)?;
    let r0 = upper_solve(&qr,&first(F),true,m)?;
    let r1 = upper_solve(&qr,&first(F+1),true,m)?;
    let tail0 = (F..N).map(|i|qr.matrix[i*qr.cols+F]).collect::<Vec<_>>();
    let tail1 = (F..N).map(|i|qr.matrix[i*qr.cols+F+1]).collect::<Vec<_>>();
    let target = (F..N).map(|i|qr.matrix[i*qr.cols+F+2]).collect::<Vec<_>>();
    let gain0_norm=norm(tail0.iter().copied(),m)?;
    let gain1_norm=norm(tail1.iter().copied(),m)?;
    let mut floor = [0.0;2];
    for (k,j) in GAINS.iter().copied().enumerate() {
        m.products+=1;
        floor[k]=finite(FLOOR*power(exponents[j]-exponents[P])?,"scaled gain floor",m)?;
        if floor[k] <= 0.0 {return Err("scaled gain floor underflow".into());}
        m.products+=1;
        let round_trip=finite(floor[k]*power(exponents[P]-exponents[j])?,
                              "gain floor scaling round trip",m)?;
        if round_trip.to_bits()!=FLOOR.to_bits() {
            return Err("scaled floor changed the physical gain equality".into());
        }
    }
    m.products+=1;
    let gain_threshold=finite(RANK_REL*gain_base,"gain rank threshold",m)?;
    Ok(Shared{qr,exponents,v,r0,r1,tail0,tail1,target,floor,
        gain_base,gain_threshold,gain0_norm,gain1_norm})
}
fn unconstrained_gains(s: &Shared,m:&mut Meter)->Res<[f64;2]> {
    let nr=N-F; let mut a=Vec::with_capacity(nr*3);
    for i in 0..nr { a.extend_from_slice(&[s.tail0[i],s.tail1[i],s.target[i]]); }
    let base=s.gain_base;
    let qr=factor(a,nr,3,2,vec![0,1],base,m)?;
    let rhs=vec![qr.matrix[2],qr.matrix[5]];
    let v=upper_solve(&qr,&rhs,false,m)?;
    let mut result=[0.0;2];
    for j in 0..2 {result[qr.permutation[j]]=v[j];}
    Ok(result)
}
fn scalar_gain(column:&[f64],other:&[f64],target:&[f64],active:f64,
               column_norm:f64,threshold:f64,m:&mut Meter)->Res<f64> {
    if column_norm<=threshold {return Err("scalar gain numerical rank guard".into());}
    let mut shifted=Vec::with_capacity(target.len());
    for i in 0..target.len() {
        m.products+=1;m.subtracts+=1;
        shifted.push(finite(target[i]-other[i]*active,"active gain target",m)?);
    }
    let numerator=dot(column.iter().copied().zip(shifted.iter().copied()),m)?;
    let denominator=dot(column.iter().copied().zip(column.iter().copied()),m)?;
    if denominator<=0.0 {return Err("nonpositive scalar gain denominator".into());}
    m.divides+=1; finite(numerator/denominator,"scalar gain",m)
}
fn face(s:&Shared,mask:usize,unconstrained:&Res<[f64;2]>,m:&mut Meter)->Res<[f64;P]> {
    let g=match mask {
        0=>unconstrained.clone()?,
        1=>[s.floor[0],scalar_gain(&s.tail1,&s.tail0,&s.target,s.floor[0],
                         s.gain1_norm,s.gain_threshold,m)?],
        2=>[scalar_gain(&s.tail0,&s.tail1,&s.target,s.floor[1],
                         s.gain0_norm,s.gain_threshold,m)?,s.floor[1]],
        3=>s.floor,
        _=>return Err("mask outside frozen four".into()),
    };
    let mut u=[0.0_f64;P];
    for j in 0..F {
        m.products+=2;m.subtracts+=2;
        u[s.qr.permutation[j]]=finite(s.v[j]-s.r0[j]*g[0]-s.r1[j]*g[1],
                                      "free reconstruction",m)?;
    }
    u[6]=g[0];u[7]=g[1];
    let mut theta=[0.0_f64;P];
    for j in 0..P {
        m.products+=1;
        theta[j]=finite(u[j]*power(s.exponents[P]-s.exponents[j])?,
                        "physical coefficient",m)?;
    }
    // Enforce only an active equality; never clamp a free gain.
    for (k,j) in GAINS.iter().copied().enumerate() {
        if mask&(1<<k)!=0 {theta[j]=FLOOR;}
    }
    Ok(theta)
}

fn direct_diagnostics(rows:&[[f64;P+1]],s:&Shared,theta:&[f64;P],mask:usize,
                      m:&mut Meter)->Res<String> {
    let mut residuals=Vec::with_capacity(N); let mut sum=Sum::default();
    for row in rows {
        let prediction=dot((0..P).map(|j|(row[j],theta[j])),m)?;
        m.subtracts+=1;
        let r=finite(row[P]-prediction,"physical residual",m)?;
        m.products+=1;sum.add(r*r,m);
        residuals.push(r);m.residual_rows+=1;
    }
    let sse=sum.finish(m)?;
    if sse<0.0 {return Err("negative f64 direct squared loss".into());}
    let mut rho=[0.0_f64;P];
    for j in 0..P {
        rho[j]=dot(rows.iter().zip(&residuals).map(|(row,r)|(row[j],*r)),m)?;
    }
    let finite_gain=theta[6]>=FLOOR && theta[7]>=FLOOR;
    let free_max=(0..P).filter(|j|!((*j==6 && mask&1!=0)||(*j==7&&mask&2!=0)))
        .map(|j|rho[j].abs()).fold(0.0_f64,f64::max);
    Ok(format!(concat!("{{\"mask\":{},\"gain_feasible_f64\":{},\"direct_sse_f64\":{:.17e},",
      "\"max_free_normal_residual_f64\":{:.17e},\"physical_rho\":{:?},",
      "\"coefficient_bits\":{:?},\"scaled_gain_floor\":{:?},",
      "\"qualification\":\"pending independent exact-moment validation\"}}"),
      mask,finite_gain,sse,free_max,rho,
      theta.iter().map(|v|format!("{:016x}",v.to_bits())).collect::<Vec<_>>(),s.floor))
}
fn stage_record(label:&str,started:Instant,before:&Meter,after:&Meter)->String {
    format!("{{\"stage\":{},\"wall_seconds\":{:.17e},\"counts_before\":{},\"counts_after\":{}}}",
        quote(label),started.elapsed().as_secs_f64(),before.json(),after.json())
}
fn write_shared(out:&Path,s:&Shared)->Res<()> {
    let mut r=vec![vec![0.0_f64;F];F];
    for i in 0..F {for j in i..F {r[i][j]=s.qr.matrix[i*s.qr.cols+j];}}
    write_json(&out.join("SHARED_QR.json"),format!(concat!(
       "{{\"schema\":\"hepta.p15.shared-f64-qr.v1\",\"row_count\":{},",
       "\"column_exponents\":{:?},\"non_gain_permutation\":{:?},",
       "\"R_upper\":{:?},\"diagonal\":{:?},\"rank_threshold\":{:.17e},",
       "\"gain_rank_threshold\":{:.17e},\"gain_tail_norms\":{:?},",
       "\"v\":{:?},\"R_gain0\":{:?},\"R_gain1\":{:?},",
       "\"scaled_floors\":{:?},\"inverse_formed\":false}}"),
       s.qr.rows,s.exponents,s.qr.permutation,r,s.qr.diagonal,s.qr.threshold,
       s.gain_threshold,[s.gain0_norm,s.gain1_norm],s.v,s.r0,s.r1,s.floor))?;
    let mut tail=Vec::with_capacity((N-F)*3);
    for i in 0..N-F {tail.extend_from_slice(&[s.tail0[i],s.tail1[i],s.target[i]]);}
    write_new(&out.join("PROJECTED_GAIN_TARGET.f64le"),&vector_bytes(&tail))
}
fn run_cell(input:&Path,out:&Path,cell:usize,m:&mut Meter,stages:&mut Vec<String>)->Res<bool> {
    fs::create_dir(out).map_err(|e|e.to_string())?;
    let before=m.clone();let began=Instant::now();
    let rows=read_rows(&input.join(format!("cell_{cell}.f64le")),m)?;
    stages.push(stage_record(&format!("cell{cell}.read"),began,&before,m));
    let before=m.clone();let began=Instant::now();
    let shared=prepare(&rows,m);
    stages.push(stage_record(&format!("cell{cell}.scaled_shared_qr_three_rhs"),began,&before,m));
    let s=match shared {
        Ok(s)=>s,
        Err(error)=>{
            write_json(&out.join("CELL_STATUS.json"),format!(
                "{{\"status\":\"shared_factor_failed\",\"error\":{}}}",quote(&error)))?;
            for mask in 0..4 {
                m.face_started+=1;
                write_json(&out.join(format!("mask_{mask}.json")),
                    format!("{{\"status\":\"blocked_by_shared_factor\",\"mask\":{mask}}}"))?;
            }
            return Ok(false);
        }
    };
    write_shared(out,&s)?;
    let before=m.clone();let began=Instant::now();
    let unconstrained=unconstrained_gains(&s,m);
    stages.push(stage_record(&format!("cell{cell}.two_gain_qr"),began,&before,m));
    let mut complete=true;
    for mask in 0..4 {
        m.face_started+=1;
        let before=m.clone();let began=Instant::now();
        let candidate=face(&s,mask,&unconstrained,m);
        stages.push(stage_record(&format!("cell{cell}.mask{mask}.solve_reconstruct"),began,&before,m));
        match candidate {
            Err(error)=>{
                complete=false;
                write_json(&out.join(format!("mask_{mask}.json")),
                    format!("{{\"status\":\"face_failed\",\"mask\":{},\"error\":{}}}",mask,quote(&error)))?;
            },
            Ok(theta)=>{
                write_new(&out.join(format!("mask_{mask}.f64le")),&vector_bytes(&theta))?;
                m.output_coefficients+=P as u64;
                let before=m.clone();let began=Instant::now();
                let diagnostic=direct_diagnostics(&rows,&s,&theta,mask,m);
                stages.push(stage_record(&format!("cell{cell}.mask{mask}.f64_diagnostics"),began,&before,m));
                match diagnostic {
                    Ok(record)=>{
                        write_json(&out.join(format!("mask_{mask}.json")),record)?;
                        m.face_completed+=1;
                    },
                    Err(error)=>{
                        complete=false;
                        write_json(&out.join(format!("mask_{mask}.json")),format!(
                            "{{\"status\":\"diagnostic_failed\",\"mask\":{},\"candidate_bytes_preserved\":true,\"error\":{}}}",
                            mask,quote(&error)))?;
                    }
                }
            }
        }
    }
    write_json(&out.join("CELL_STATUS.json"),format!(
       "{{\"status\":{},\"exact_qualification\":false}}",
       quote(if complete {"numerical_output_complete"} else {"incomplete"})))?;
    Ok(complete)
}
fn execute(input:&Path,out:&Path,m:&mut Meter,stages:&mut Vec<String>)->Res<bool> {
    let mut complete=true;
    for cell in 4..8 {
        complete &= run_cell(input,&out.join(format!("cell_{cell}")),cell,m,stages)?;
    }
    if complete && !(m.input_values==4*(N*(P+1)) as u64 &&
          m.qr_completed==8 && m.reflections==4*(F+2) as u64 &&
          m.long_rhs_completed==12 && m.small_rhs_completed==4 &&
          m.face_started==16 && m.face_completed==16 &&
          m.output_coefficients==16*P as u64 && m.residual_rows==16*N as u64) {
        return Err("completed coverage counters disagree".into());
    }
    Ok(complete)
}
fn main() {
    let args=env::args().collect::<Vec<_>>();
    if args.len()!=3 {
        eprintln!("usage: f64_shared_qr_v1 FIXED_ROWS_DIRECTORY NEW_OUTPUT_DIRECTORY");
        std::process::exit(2);
    }
    let input=PathBuf::from(&args[1]);let out=PathBuf::from(&args[2]);
    if let Err(e)=fs::create_dir(&out) {
        eprintln!("create-only output refused: {e}");std::process::exit(2);
    }
    let start=Instant::now();let mut meter=Meter::default();let mut stages=Vec::new();
    let result=execute(&input,&out,&mut meter,&mut stages);
    let (success,error)=match &result {
        Ok(true)=>(true,"null".to_owned()),Ok(false)=>(false,quote("incomplete numerical output")),
        Err(e)=>(false,quote(e)),
    };
    let report=format!(concat!("{{\"schema\":\"hepta.p15.f64-shared-qr.result.v1\",",
        "\"status\":{},\"error\":{},\"wall_seconds\":{:.17e},\"counts\":{},",
        "\"native_model_calls\":0,\"target_calls\":0,\"oracle_solver_calls\":0,",
        "\"exact_qualification\":false,\"stages\":[{}]}}"),
        quote(if success {"NUMERICAL_OUTPUT_COMPLETE"} else {"FAILED"}),
        error,start.elapsed().as_secs_f64(),meter.json(),stages.join(","));
    if let Err(e)=write_json(&out.join("RESULT.json"),report) {
        eprintln!("cannot save terminal report: {e}");std::process::exit(1);
    }
    if !success {std::process::exit(1);}
}
