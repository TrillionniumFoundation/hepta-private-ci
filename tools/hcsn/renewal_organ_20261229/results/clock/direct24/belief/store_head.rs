// Fixed 2x26 field. No dependencies. Only this canonical header and exact request are admitted.
use std::{env,fs,io::Write};
const HEADER:&[u8]=br#"{"gate":{"dtype":"F32","shape":[2,26],"data_offsets":[0,208]}}  "#;
fn load(path:&str)->Vec<u8>{
    let b=fs::read(path).unwrap();
    assert_eq!(b.len(),280);
    assert_eq!(&b[..8], &64u64.to_le_bytes());
    assert_eq!(&b[8..72],HEADER);
    assert!(b[72..].chunks_exact(4).all(|v|num(v).is_finite()));
    b
}
fn num(v:&[u8])->f32 {f32::from_le_bytes(v.try_into().unwrap())}
fn write(path:&str,b:&[u8]){
    let mut f=fs::OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    f.write_all(b).unwrap();
    f.sync_all().unwrap();
}
fn main(){
    let a:Vec<String>=env::args().collect();
    assert_eq!(a.len(),5);
    let mut model=load(&a[2]);
    let input=fs::read(&a[3]).unwrap();
    match a[1].as_str(){
        "patch"|"undo"=>{
            assert!(input.len()>0&&input.len()<=52*9&&input.len()%9==0);
            let mut seen=[false;52];
            for q in input.chunks_exact(9) {
                let j=q[0]as usize;
                assert!(j<52&&!seen[j]);
                seen[j]=true;
                let pos=72+4*j;
                let (old,new)=if a[1]=="patch"{(&q[1..5],&q[5..9])}else{(&q[5..9],&q[1..5])};
                assert_eq!(&model[pos..pos+4],old);
                assert!(num(new).is_finite()&&old!=new);
                model[pos..pos+4].copy_from_slice(new);
            }
            write(&a[4],&model);
        },
        "eval"=>{
            assert!(!input.is_empty()&&input.len()%104==0&&input.len()<=104*32768);
            let mut scores=Vec::new();
            for row in input.chunks_exact(104){
                for y in 0..2{
                    let mut sum=0.0f32;
                    for i in 0..26{
                        let w=72+104*y+4*i;
                        sum+=num(&model[w..w+4])*num(&row[4*i..4*i+4]);
                    }
                    assert!(sum.is_finite());
                    scores.extend_from_slice(&sum.to_le_bytes());
                }
            }
            write(&a[4],&scores);
        },
        _=>panic!("mode")
    }
}
