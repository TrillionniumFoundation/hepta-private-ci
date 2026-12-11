//! Standalone HCSNPD01 and sparse renewal classifier. Research harness only.
#![forbid(unsafe_code)]
use std::io::{Read,Write};
use std::process::{Command,Stdio};
use std::fs;
extern crate self as codex_hepta_types;
#[derive(PartialEq,Eq)]
pub struct Digest32(String);
impl Digest32 {
    fn is_zero(&self)->bool { self.0.chars().all(|c|c=='0') }
    fn of_bytes(data:&[u8])->Self {
        let mut child=Command::new("sha256sum").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(data).unwrap();
        let resp=child.wait_with_output().unwrap();
        assert!(resp.status.success());
        Self(String::from_utf8(resp.stdout[..64].to_vec()).unwrap())
    }
}
mod pen;
// Use the exact main scalar source as pen.rs. The exported layer operates on real scores.
mod edit;
use edit::*;
const TRAIN:usize=1499;
const TOTAL:usize=4997;
fn bytes<const N:usize>(r:&mut &[u8])->[u8;N]{
    let mut b=[0u8;N]; r.read_exact(&mut b).unwrap(); b
}
fn floats(r:&mut &[u8],n:usize)->Vec<f64>{
    (0..n).map(|_|f64::from_le_bytes(bytes(r))).collect()
}
fn auxiliary(point:&[u8],table:&[f64],p:&[f64],index:&[usize],w:&[f64],bias:&[f64])->Score {
    let mut dst:Score=bias.try_into().unwrap();
    for (k,&col) in index.iter().enumerate() {
        let block=1+col/140;
        let top=1usize << block.ilog2();
        let n=8/top;
        let start=(block-top)*n;
        let proto=&p[(col%140)*16..][..16];
        let (mut fires,mut prev_mark,mut mark,mut d)=(0.,0.,0.,0.);
        for a in 0..n {
            for j in 0..2 {
                let z=2*(start+a)+j;
                let delta=point[z] as f64/50. -1. -proto[z];
                d+=delta*delta;
            }
            let pos=d*2048./(a+1) as f64;
            let i=(pos as usize).min(16383);
            let frac=pos-i as f64;
            let val=|j:usize|table[2*i+j]+frac*(table[2*i+j+2]-table[2*i+j]);
            let y=val(0);
            let f=val(1);
            fires=f*(1.-fires);
            mark+=f*(prev_mark-mark)+fires*y;
            prev_mark=fires*y;
        }
        for c in 0..10 {dst[c]+=mark*w[k*10+c];}
    }
    dst.map(|s|s*4.)
}
fn report(out:&mut Vec<u8>,s:&[Score]){
    for v in s {out.push(winner(v) as u8);}
}
fn main(){
    let a:Vec<String>=std::env::args().collect();
    let raw=fs::read(&a[1]).unwrap();
    assert_eq!(Digest32::of_bytes(&raw).0,"94837ca75c613895e1ed5cb44b12a98354ab39920bc779042adf9622a0e389ce");
    let m=pen::HcsnPenPhaseV1::load(&raw[..10664],Digest32("2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74".into())).unwrap();
    let rows=&raw[10664..11164];
    for r in rows[12..].chunks_exact(61) {
        let pred=m.predict(&r[2..18]).unwrap();
        assert_eq!(pred.spike_count,u16::from_le_bytes([r[19],r[20]]));
        let refval=|k:usize| f32::from_le_bytes(r[21+4*k..25+4*k].try_into().unwrap());
        assert_eq!(refval(pred.class() as usize),refval(r[18] as usize));
        for (j,x) in pred.logits.iter().enumerate(){assert!((x-refval(j)).abs()<=0.003);}
    }
    let points=&raw[11164..11164+TOTAL*16];
    let mut rem=&raw[11164+TOTAL*16..];
    let y=bytes::<TRAIN>(&mut rem);
    let mut out=Vec::<u8>::new();
    let s:Vec<Score>=points.chunks_exact(16).map(|p|{
        let v=m.predict(p).unwrap();
        for x in v.logits {out.extend(x.to_le_bytes());}
        v.logits.map(f64::from)
    }).collect();
    let table=floats(&mut rem,2*16385);
    for seed in [123,456,789]{
        let proto=floats(&mut rem,2240);
        let pick:Vec<usize>=(0..140).map(|_|u16::from_le_bytes(bytes(&mut rem)) as usize).collect();
        let w=floats(&mut rem,1400);
        let b=floats(&mut rem,10);
        let t:Vec<Score>=points.chunks_exact(16).map(|x|auxiliary(x,&table,&proto,&pick,&w,&b)).collect();
        report(&mut out,&t);
        let mix=blend(&s[..TRAIN],&t[..TRAIN],&y);
        out.extend(mix.to_le_bytes());
        let fused:Vec<Score>=s.iter().zip(&t).map(|(v,u)|std::array::from_fn(|k|v[k]+mix*(u[k]-v[k]))).collect();
        report(&mut out,&fused);
        for mode in 0..3 {
            let mut v=s.clone();
            let mut worst:f64=0.;
            let mut last=loss(&v[..TRAIN],&y);
            for turn in 0..9 {
                for k in 0..5 {
                    let i=if k==0{9}else{(turn+k)%9};
                    let j=(turn+9-k)%9;
                    let update=fit(&v[..TRAIN],&t[..TRAIN],&y,i,j,mode);
                    out.extend(update.to_le_bytes());
                    for (x,target) in v.iter_mut().zip(&t) {
                        let old=*x;
                        apply(x,target,i,j,mode,update);
                        let err=(mass(old[i],old[j])-mass(x[i],x[j])).abs();
                        worst=worst.max(err);
                        let p=winner(&old);
                        let q=winner(x);
                        if mode<2 && p!=i && p!=j {assert_eq!(p,q);}
                        if mode==0 {assert_eq!(p==i||p==j,q==i||q==j);}
                    }
                    let next=loss(&v[..TRAIN],&y);
                    assert!(next<=last+1e-9);
                    last=next;
                }
                report(&mut out,&v);
            }
            assert!(worst<1e-12);
            println!("seed={seed} blend={mix} mode={mode} train={last} max_logmass={worst}");
        }
    }
    assert!(rem.is_empty());
    println!("artifact={} bytes={}",Digest32::of_bytes(&out).0,out.len());
    fs::OpenOptions::new().write(true).create_new(true).open(&a[2]).unwrap().write_all(&out).unwrap();
}
