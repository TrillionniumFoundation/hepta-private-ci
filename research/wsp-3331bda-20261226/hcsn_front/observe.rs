use hcsn_qvi::{Model,State,TraceMode,SPACING};
use std::io::{self,Read,Write};
fn read<const N:usize>(b:&mut &[u8])->[u8;N]{
    let (x,rest)=b.split_at(N); *b=rest; x.try_into().unwrap()
}
fn out(w:&mut impl Write,x:&[f64]){
    for &n in x{assert!(n.is_finite());w.write_all(&n.to_le_bytes()).unwrap();}
}
fn moments(s:&State)->[f64;8]{
    std::array::from_fn(|i|s.active[i].iter().enumerate()
        .map(|(j,p)|((j as f64+0.5)*SPACING)*p).sum())
}
fn main(){
    let mode=std::env::args().nth(1).unwrap();
    let mut data=vec![];io::stdin().read_to_end(&mut data).unwrap();
    let mut b=&data[..];
    let raw=read::<1526>(&mut b);
    let model=Model::decode(&raw).unwrap();assert_eq!(model.encode(),raw);
    let mut w=io::BufWriter::new(io::stdout().lock());
    for _ in 0..u32::from_le_bytes(read(&mut b)){
        let n=u32::from_le_bytes(read(&mut b))as usize;
        let x:Vec<[f64;5]>=(0..n).map(|_|std::array::from_fn(|_|f64::from_le_bytes(read(&mut b)))).collect();
        let v=model.forward(&x,TraceMode::Retain).unwrap();
        assert!(v.maximum_mass_error<1e-9&&v.minimum_probability>=0.0);
        match mode.as_str(){
            "moments"=>{
                out(&mut w,&moments(&model.initial_state().unwrap()));
                for s in v.trace{out(&mut w,&moments(&s.state));}
            },
            "summary"=>{
                let u=model.forward(&x,TraceMode::Omit).unwrap();
                assert_eq!(u.logits,v.logits);assert_eq!(u.features,v.features);
                out(&mut w,&v.features);out(&mut w,&v.logits);out(&mut w,&v.event_count);
                out(&mut w,&[v.maximum_mass_error,v.minimum_probability]);
            },
            "states"=>for s in v.trace{
                out(&mut w,&s.state.boundary);out(&mut w,&s.events);
                out(&mut w,&s.drive);out(&mut w,&s.velocity);
                for a in s.observations{out(&mut w,&a);}
                out(&mut w,&s.state.escape);
            },
            _=>panic!("mode"),
        }
    }
    assert!(b.is_empty());assert_eq!(model.encode(),raw);
}
