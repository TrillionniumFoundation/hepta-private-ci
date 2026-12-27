// Build from a repository root with the original, unmodified hcsn_qvi module.
#![forbid(unsafe_code)]
#[allow(dead_code)]
#[path="codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
use hcsn_qvi::{Model, TraceMode};
use std::fs::{read, OpenOptions};
use std::io::{BufWriter,Write};
fn load_seq(b:&[u8])->Vec<([[f64;5];80],usize)> {
    assert_eq!(&b[..8],b"HCSNI01\0");
    let size=|i:usize|u32::from_be_bytes(b[i..i+4].try_into().unwrap()) as usize;
    let n=size(8);
    assert!(n==5999 || n==1495);
    assert_eq!((size(12),size(16),b.len()),(8,10,20+161*n));
    let mut out=Vec::new();
    for idx in 0..n {
        let label=b[20+160*n+idx] as usize;
        assert!(label<10);
        let steps=std::array::from_fn(|t|std::array::from_fn(|j|{
            let offset=20+160*idx+(t/10*5+j)*4;
            f32::from_le_bytes(b[offset..offset+4].try_into().unwrap()) as f64
        }));
        out.push((steps,label));
    }
    out
}
fn main(){
    let a:Vec<_>=std::env::args().collect();
    assert_eq!(a.len(),4);
    let data=load_seq(&read(&a[1]).unwrap());
    let weights=read(&a[2]).unwrap();
    let model=Model::decode(&weights).unwrap();
    assert_eq!(model.encode(),weights);
    let file=OpenOptions::new().write(true).create_new(true).open(&a[3]).unwrap();
    let mut writer=BufWriter::new(file);
    let mut hits=0;
    let mut max_mass=0f64;
    let mut min_prob=1f64;
    for (steps,y) in &data {
        let out=model.forward(steps, TraceMode::Omit).unwrap();
        assert!(out.trace.is_empty());
        let mut arg=0;
        for i in 1..10 { if out.logits[i]>out.logits[arg] { arg=i; } }
        if arg==*y {hits+=1;}
        max_mass=max_mass.max(out.maximum_mass_error);
        min_prob=min_prob.min(out.minimum_probability);
        for value in out.features.iter().chain(&out.logits).chain(&out.event_count)
                      .chain([&out.maximum_mass_error,&out.minimum_probability]) {
            assert!(value.is_finite());
            writer.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    writer.flush().unwrap();
    assert_eq!(read(&a[2]).unwrap(),weights);
    assert!(max_mass<1e-9 && min_prob>=0.);
    println!("{} {} {:.5e} {:.5e}",data.len(),hits,max_mass,min_prob);
}
