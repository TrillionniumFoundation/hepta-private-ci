use codex_hepta_neuron::MemoryCellArtifactV1;
use std::{error::Error, hint::black_box, path::Path, time::Instant};
type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn direct(x: &[i16], weights: &[[i32;65];4]) -> (u32, [i64;2]) {
    let mut s = [0_i64;4];
    for (c,w) in weights.iter().enumerate() {
        let mut v = i64::from(w[64]);
        for (a,b) in x.iter().zip(w) { v += if *a > 0 {i64::from(*b)} else {-i64::from(*b)}; }
        s[c] = v;
    }
    let q = [4096*(s[1].max(s[3])-s[0].max(s[2])),4096*(s[2].max(s[3])-s[0].max(s[1]))];
    (u32::from(q[0]>=0) | (u32::from(q[1]>=0)<<1),q)
}

fn main() -> Result<()> {
    let args:Vec<_> = std::env::args().collect();
    if args.len()!=4 { return Err("expected package, arm and repetitions".into()); }
    let dir=Path::new(&args[1]); let mode=args[2].as_str(); let repeats:usize=args[3].parse()?;
    let words=std::fs::read_to_string(dir.join("WORDS.txt"))?;
    let vectors:Vec<Vec<i16>>=words.lines().map(|line| {
        let v=u64::from_str_radix(line,16)?;
        Ok((0..64).rev().map(|i|if v & (1_u64<<i)!=0 {4096} else {-4096}).collect())
    }).collect::<Result<_>>()?;
    let loading=Instant::now();
    let model=match mode {
        "parent"|"child"=>Some(MemoryCellArtifactV1::from_bytes(&std::fs::read(dir.join(format!("{mode}.hmcell")))?)?),
        "ordinary"=>None,
        _=>return Err("unknown arm".into()),
    };
    let mut weights=[[0_i32;65];4];
    if mode=="ordinary" {
        let raw=std::fs::read(dir.join("ORDINARY.i32le"))?;
        if raw.len()!=4*65*4 {return Err("wrong joint coefficient count".into());}
        for (out,chunk) in weights.iter_mut().flatten().zip(raw.chunks_exact(4)) {
            *out=i32::from_le_bytes(chunk.try_into()?);
        }
    }
    let load_ns=loading.elapsed().as_nanos(); let start=Instant::now(); let mut check=0_u64;
    for _ in 0..repeats {
        for x in &vectors {
            let (id,q)=if let Some(a)=&model {
                let r=a.predict_q12(black_box(x))?;(r.value,[r.logits_q24[0],r.logits_q24[1]])
            } else {direct(black_box(x),black_box(&weights))};
            check=check.rotate_left(9)^u64::from(id)^(q[0] as u64).wrapping_mul(31)^(q[1] as u64);
        }
    }
    println!("{} {} {} {} {}",load_ns,start.elapsed().as_nanos(),repeats*vectors.len(),black_box(check),std::process::id());
    Ok(())
}

