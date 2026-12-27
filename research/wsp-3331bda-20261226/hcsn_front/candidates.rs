use hcsn_qvi::{Model,State,SPACING};
use std::io::{self,Read,Write};

const SIGN:u64=1<<63;
const FRAC:u64=1<<48;
fn candidate(x:f64,n:usize)->f64{
    let bits=(x.to_bits()&!(SIGN|FRAC))|(if n&1>0{FRAC}else{0})|(if n&2>0{SIGN}else{0});
    f64::from_bits(bits)
}

fn moment(s:&State,c:usize)->f64{
    s.active[c].iter().enumerate().map(|(j,p)|((j as f64+0.5)*SPACING)*p).sum()
}

fn main(){
    let mut input=io::stdin().lock();
    let mut bytes=[0;1526];input.read_exact(&mut bytes).unwrap();
    let source=Model::decode(&bytes).unwrap();assert_eq!(source.encode(),bytes);
    let mut out=io::BufWriter::new(io::stdout().lock());
    let mode=std::env::args().nth(1).unwrap();
    if mode=="init"{
        for c in 0..8{
            for n in 0..4{
                let mut values=*source.parameters();
                values[68+c]=candidate(values[68+c],n);
                let s=Model::from_parameters(values).unwrap().initial_state().unwrap();
                out.write_all(&moment(&s,c).to_le_bytes()).unwrap();
            }
        }
        return
    }
    assert_eq!(mode,"rows");
    let mut x=[0.;5];
    for u in &mut x{
        let mut v=[0;8];input.read_exact(&mut v).unwrap();*u=f64::from_le_bytes(v)
    }
    let initial=source.initial_state().unwrap();
    for c in 0..8{
        let prefix=if c<4 {5*c..5*c+5} else {52+4*(c-4)..56+4*(c-4)};
        let ids:Vec<_>=prefix.chain([20+c,28+2*c,29+2*c,44+c]).collect();
        for word in 0..(1usize<<(2*ids.len())){
            let mut values=*source.parameters();
            for (j,&p)in ids.iter().enumerate(){
                values[p]=candidate(values[p],word>>(2*j))
            }
            let m=Model::from_parameters(values).unwrap();
            let step=m.step(&initial,x).unwrap();
            let z=moment(&step.state,c);
            assert!(z.is_finite());
            out.write_all(&z.to_le_bytes()).unwrap();
        }
    }
    assert_eq!(source.encode(),bytes);
}
