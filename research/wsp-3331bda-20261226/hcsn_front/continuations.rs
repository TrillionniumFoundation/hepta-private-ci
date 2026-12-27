use hcsn_qvi::{Model,SPACING};
use std::io::{self,Read,Write};
fn read<const N:usize>(s:&mut &[u8])->[u8;N]{
    let (v,r)=s.split_at(N);
    *s=r;
    v.try_into().unwrap()
}
fn main(){
    let mut data=vec![];
    io::stdin().read_to_end(&mut data).unwrap();
    let mut input=&data[..];
    let bytes=read::<1526>(&mut input);
    let model=Model::decode(&bytes).unwrap();
    assert_eq!(model.encode(),bytes);
    let c=u32::from_le_bytes(read(&mut input))as usize;
    let len=u32::from_le_bytes(read(&mut input))as usize;
    assert!(c<8&&len>0&&len<=9);
    let x:Vec<[f64;5]>=(0..len).map(|_|std::array::from_fn(|_|f64::from_le_bytes(read(&mut input)))).collect();
    let mut out=io::BufWriter::new(io::stdout().lock());
    let mut ids=if c<4{(5*c..5*c+5).collect::<Vec<_>>()}else{(52+(c-4)*4..56+(c-4)*4).collect()};
    ids.extend([20+c,28+2*c,29+2*c,44+c]);
    let choices:[u64;4]=[0,1<<48,1<<63,(1<<48)|(1<<63)];
    let initial=model.initial_state().unwrap();
    while !input.is_empty(){
        let mut idx=u32::from_le_bytes(read(&mut input))as usize;
        let mut params=*model.parameters();
        for &k in &ids{
            params[k]=f64::from_bits((params[k].to_bits()&!choices[3])|choices[idx%4]);
            idx/=4
        }
        assert_eq!(idx,0);
        let next=Model::from_parameters(params).unwrap();
        let mut state=initial.clone();
        for &frame in &x{
            state=next.step(&state,frame).unwrap().state;
            let m:f64=state.active[c].iter().enumerate().map(|(j,p)|((j as f64+0.5)*SPACING)*p).sum();
            assert!(m.is_finite());
            out.write_all(&m.to_le_bytes()).unwrap();
        }
    }
    assert_eq!(model.encode(),bytes);
}
